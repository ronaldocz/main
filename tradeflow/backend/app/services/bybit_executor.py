import asyncio
import logging
import math
from typing import Any, Dict, Optional
from functools import wraps

from app.config import settings

logger = logging.getLogger(__name__)

try:
    from pybit.unified_trading import HTTP, WebSocket
    PYBIT_AVAILABLE = True
except ImportError:
    PYBIT_AVAILABLE = False
    logger.warning("pybit not installed. Bybit executor will use mock mode.")


def _side_for_close(direction: str) -> str:
    """Return the order side needed to close a position."""
    return "Buy" if direction == "SHORT" else "Sell"


def _side_for_open(direction: str) -> str:
    return "Buy" if direction == "LONG" else "Sell"


class BybitExecutor:
    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None):
        self.api_key = api_key or settings.BYBIT_API_KEY
        self.api_secret = api_secret or settings.BYBIT_API_SECRET
        self.testnet = settings.BYBIT_TESTNET
        self._session = None
        self._rate_limiter = asyncio.Semaphore(10)  # 10 req/sec

    def _get_session(self):
        if not PYBIT_AVAILABLE:
            return None
        if self._session is None:
            self._session = HTTP(
                testnet=self.testnet,
                api_key=self.api_key,
                api_secret=self.api_secret,
                recv_window=settings.BYBIT_RECV_WINDOW,
            )
        return self._session

    async def _call(self, method_name: str, **kwargs) -> Dict[str, Any]:
        """Execute a pybit API call with rate limiting."""
        async with self._rate_limiter:
            session = self._get_session()
            if session is None:
                logger.warning("pybit not available. Mock response for %s", method_name)
                return {"retCode": 0, "result": {}}

            loop = asyncio.get_event_loop()
            method = getattr(session, method_name)
            result = await loop.run_in_executor(None, lambda: method(**kwargs))

            if result.get("retCode") != 0:
                raise Exception(
                    f"Bybit API error {result.get('retCode')}: {result.get('retMsg')}"
                )
            return result

    async def get_wallet_balance(self) -> float:
        result = await self._call(
            "get_wallet_balance",
            accountType="UNIFIED",
            coin="USDT",
        )
        coins = result.get("result", {}).get("list", [{}])[0].get("coin", [])
        for coin_data in coins:
            if coin_data.get("coin") == "USDT":
                return float(coin_data.get("availableToWithdraw", 0))
        return 0.0

    async def set_leverage(self, symbol: str, leverage: int) -> None:
        try:
            await self._call(
                "set_leverage",
                category="linear",
                symbol=symbol,
                buyLeverage=str(leverage),
                sellLeverage=str(leverage),
            )
            logger.info("Leverage set to %dx for %s", leverage, symbol)
        except Exception as e:
            if "leverage not modified" in str(e).lower() or "110043" in str(e):
                logger.info("Leverage already set to %dx for %s", leverage, symbol)
            else:
                raise

    async def get_instrument_info(self, symbol: str) -> Dict[str, Any]:
        result = await self._call(
            "get_instruments_info",
            category="linear",
            symbol=symbol,
        )
        items = result.get("result", {}).get("list", [])
        if not items:
            raise Exception(f"No instrument info for {symbol}")
        return items[0]

    def _round_qty(self, qty: float, qty_step: float) -> float:
        if qty_step <= 0:
            return qty
        precision = max(0, -int(math.floor(math.log10(qty_step))))
        rounded = round(math.floor(qty / qty_step) * qty_step, precision)
        return rounded

    def _round_price(self, price: float, tick_size: float) -> float:
        if tick_size <= 0:
            return price
        precision = max(0, -int(math.floor(math.log10(tick_size))))
        return round(round(price / tick_size) * tick_size, precision)

    async def _get_lot_params(self, symbol: str):
        info = await self.get_instrument_info(symbol)
        lot_size_filter = info.get("lotSizeFilter", {})
        price_filter = info.get("priceFilter", {})
        qty_step = float(lot_size_filter.get("qtyStep", "0.001"))
        min_qty = float(lot_size_filter.get("minOrderQty", "0.001"))
        tick_size = float(price_filter.get("tickSize", "0.0001"))
        return qty_step, min_qty, tick_size

    async def place_limit_order(
        self, symbol: str, side: str, price: float, qty: float
    ) -> str:
        qty_step, min_qty, tick_size = await self._get_lot_params(symbol)
        qty = self._round_qty(qty, qty_step)
        price = self._round_price(price, tick_size)

        if qty < min_qty:
            raise Exception(
                f"Order qty {qty} below minimum {min_qty} for {symbol}"
            )

        result = await self._call(
            "place_order",
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Limit",
            qty=str(qty),
            price=str(price),
            timeInForce="GTC",
        )
        order_id = result.get("result", {}).get("orderId", "")
        logger.info("Placed limit order %s: %s %s @ %s qty=%s", order_id, side, symbol, price, qty)
        return order_id

    async def place_market_order(self, symbol: str, side: str, qty: float) -> str:
        qty_step, min_qty, _ = await self._get_lot_params(symbol)
        qty = self._round_qty(qty, qty_step)

        if qty < min_qty:
            raise Exception(f"Order qty {qty} below minimum {min_qty}")

        result = await self._call(
            "place_order",
            category="linear",
            symbol=symbol,
            side=side,
            orderType="Market",
            qty=str(qty),
            timeInForce="IOC",
        )
        order_id = result.get("result", {}).get("orderId", "")
        logger.info("Placed market order %s: %s %s qty=%s", order_id, side, symbol, qty)
        return order_id

    async def place_stop_loss(
        self, symbol: str, direction: str, sl_price: float, qty: float
    ) -> str:
        qty_step, min_qty, tick_size = await self._get_lot_params(symbol)
        qty = self._round_qty(qty, qty_step)
        sl_price = self._round_price(sl_price, tick_size)
        close_side = _side_for_close(direction)

        result = await self._call(
            "place_order",
            category="linear",
            symbol=symbol,
            side=close_side,
            orderType="Market",
            qty=str(qty),
            stopLoss=str(sl_price),
            slTriggerBy="LastPrice",
            reduceOnly=True,
            timeInForce="GTC",
        )
        order_id = result.get("result", {}).get("orderId", "")
        logger.info("Placed SL order %s for %s at %s", order_id, symbol, sl_price)
        return order_id

    async def place_take_profit(
        self, symbol: str, direction: str, tp_price: float, qty: float
    ) -> str:
        qty_step, min_qty, tick_size = await self._get_lot_params(symbol)
        qty = self._round_qty(qty, qty_step)
        tp_price = self._round_price(tp_price, tick_size)
        close_side = _side_for_close(direction)

        result = await self._call(
            "place_order",
            category="linear",
            symbol=symbol,
            side=close_side,
            orderType="Limit",
            qty=str(qty),
            price=str(tp_price),
            reduceOnly=True,
            timeInForce="GTC",
        )
        order_id = result.get("result", {}).get("orderId", "")
        logger.info("Placed TP order %s for %s at %s qty=%s", order_id, symbol, tp_price, qty)
        return order_id

    async def cancel_order(self, symbol: str, order_id: str) -> None:
        try:
            await self._call(
                "cancel_order",
                category="linear",
                symbol=symbol,
                orderId=order_id,
            )
            logger.info("Cancelled order %s for %s", order_id, symbol)
        except Exception as e:
            logger.warning("Could not cancel order %s: %s", order_id, e)

    async def cancel_all_orders(self, symbol: str) -> None:
        try:
            await self._call(
                "cancel_all_orders",
                category="linear",
                symbol=symbol,
            )
            logger.info("Cancelled all orders for %s", symbol)
        except Exception as e:
            logger.warning("Could not cancel all orders for %s: %s", symbol, e)

    async def get_position(self, symbol: str) -> Dict[str, Any]:
        result = await self._call(
            "get_positions",
            category="linear",
            symbol=symbol,
        )
        positions = result.get("result", {}).get("list", [])
        if positions:
            return positions[0]
        return {}

    async def close_position(self, symbol: str) -> None:
        position = await self.get_position(symbol)
        size = float(position.get("size", 0))
        if size <= 0:
            logger.info("No open position for %s", symbol)
            return

        side = position.get("side", "Buy")
        close_side = "Sell" if side == "Buy" else "Buy"

        await self.place_market_order(symbol, close_side, size)
        logger.info("Closed position for %s size=%s", symbol, size)

    async def get_last_price(self, symbol: str) -> float:
        result = await self._call(
            "get_tickers",
            category="linear",
            symbol=symbol,
        )
        tickers = result.get("result", {}).get("list", [])
        if tickers:
            return float(tickers[0].get("lastPrice", 0))
        return 0.0

    async def get_open_orders(self, symbol: str) -> list:
        result = await self._call(
            "get_open_orders",
            category="linear",
            symbol=symbol,
        )
        return result.get("result", {}).get("list", [])

    async def test_connection(self) -> bool:
        try:
            await self.get_wallet_balance()
            return True
        except Exception as e:
            logger.error("Bybit connection test failed: %s", e)
            return False
