import asyncio
import logging
from typing import TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from app.services.trade_engine import TradeEngine

logger = logging.getLogger(__name__)

try:
    from pybit.unified_trading import WebSocket
    PYBIT_AVAILABLE = True
except ImportError:
    PYBIT_AVAILABLE = False


class PositionMonitor:
    """Subscribes to Bybit private WebSocket streams to track order fills
    and position changes in real-time."""

    def __init__(self, trade_engine: "TradeEngine", db_session_factory):
        self.trade_engine = trade_engine
        self.db_session_factory = db_session_factory
        self._ws = None
        self._running = False

    async def start(self) -> None:
        if not PYBIT_AVAILABLE:
            logger.warning("pybit not available. Position monitor disabled.")
            return

        if not all([settings.BYBIT_API_KEY, settings.BYBIT_API_SECRET]):
            logger.warning("Bybit credentials not configured. Position monitor disabled.")
            return

        self._running = True
        loop = asyncio.get_event_loop()
        loop.run_in_executor(None, self._start_ws)

    def _start_ws(self) -> None:
        try:
            self._ws = WebSocket(
                testnet=settings.BYBIT_TESTNET,
                channel_type="private",
                api_key=settings.BYBIT_API_KEY,
                api_secret=settings.BYBIT_API_SECRET,
            )
            self._ws.order_stream(callback=self._on_order_update)
            self._ws.position_stream(callback=self._on_position_update)
            logger.info("Position monitor WebSocket connected")
        except Exception as e:
            logger.error("Failed to start position monitor WebSocket: %s", e)

    def _on_order_update(self, data: dict) -> None:
        """Triggered when an order status changes."""
        try:
            orders = data.get("data", [])
            for order in orders:
                order_status = order.get("orderStatus")
                order_type = order.get("orderType")
                symbol = order.get("symbol")
                stop_order_type = order.get("stopOrderType", "")

                if order_status != "Filled":
                    continue

                # Detect TP fill
                if order_type == "Limit" and order.get("reduceOnly"):
                    # Try to match TP level from price
                    asyncio.create_task(
                        self._handle_tp_fill_async(symbol, order)
                    )

                # Detect SL fill
                elif stop_order_type in ("StopLoss", "Stop") and order.get("reduceOnly"):
                    asyncio.create_task(
                        self._handle_sl_fill_async(symbol)
                    )

        except Exception as e:
            logger.error("Error handling order update: %s", e)

    def _on_position_update(self, data: dict) -> None:
        """Track position size changes."""
        try:
            positions = data.get("data", [])
            for pos in positions:
                symbol = pos.get("symbol")
                size = float(pos.get("size", 0))
                logger.debug("Position update: %s size=%.4f", symbol, size)
        except Exception as e:
            logger.error("Error handling position update: %s", e)

    async def _handle_tp_fill_async(self, symbol: str, order: dict) -> None:
        try:
            async with self.db_session_factory() as db:
                from sqlalchemy import and_, select
                from app.models import Trade, TradeTarget

                result = await db.execute(
                    select(Trade).where(
                        and_(Trade.symbol == symbol, Trade.status == "OPEN")
                    )
                )
                trade = result.scalar_one_or_none()
                if not trade:
                    return

                # Find which TP level this was
                order_id = order.get("orderId")
                result = await db.execute(
                    select(TradeTarget).where(
                        TradeTarget.bybit_order_id == order_id
                    )
                )
                target = result.scalar_one_or_none()
                if target:
                    await self.trade_engine.handle_tp_fill(symbol, target.level, db)
                    await db.commit()
        except Exception as e:
            logger.error("Error handling TP fill for %s: %s", symbol, e)

    async def _handle_sl_fill_async(self, symbol: str) -> None:
        try:
            async with self.db_session_factory() as db:
                await self.trade_engine.handle_sl_fill(symbol, db)
                await db.commit()
        except Exception as e:
            logger.error("Error handling SL fill for %s: %s", symbol, e)

    async def stop(self) -> None:
        self._running = False
        if self._ws:
            try:
                self._ws.exit()
            except Exception:
                pass
