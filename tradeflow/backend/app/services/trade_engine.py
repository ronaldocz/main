import logging
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, SignalLog, Trade, TradeTarget, TradeUpdate, UserSettings
from app.schemas.signal import ParsedSignal
from app.services.bybit_executor import BybitExecutor
from app.services.notifier import Notifier

logger = logging.getLogger(__name__)


class TradeLimitExceeded(Exception):
    pass


class DuplicateTradeError(Exception):
    pass


class DailyLossExceeded(Exception):
    pass


class TradeEngineError(Exception):
    pass


class TradeEngine:
    def __init__(
        self,
        bybit: BybitExecutor,
        db_session_factory,
        notifier: Notifier,
    ):
        self.bybit = bybit
        self.db_session_factory = db_session_factory
        self.notifier = notifier
        self._running = False

    async def _get_settings(self, db: AsyncSession) -> UserSettings:
        result = await db.execute(select(UserSettings).limit(1))
        settings_row = result.scalar_one_or_none()
        if not settings_row:
            # Create default settings
            settings_row = UserSettings()
            db.add(settings_row)
            await db.commit()
            await db.refresh(settings_row)
        return settings_row

    async def process_signal(
        self, signal: ParsedSignal, is_edit: bool = False
    ) -> None:
        async with self.db_session_factory() as db:
            cfg = await self._get_settings(db)

            if not cfg.trading_enabled:
                logger.info("Trading disabled. Ignoring signal: %s", signal.intent)
                return

            try:
                match signal.intent:
                    case "NEW_TRADE":
                        await self._handle_new_trade(signal, cfg, db)
                    case "UPDATE_SL":
                        await self._handle_update_sl(signal, db)
                    case "DCA":
                        await self._handle_dca(signal, cfg, db)
                    case "CLOSE_TRADE":
                        await self._handle_close(signal, db, percentage=100.0)
                    case "PARTIAL_CLOSE":
                        pct = signal.close_percentage or 50.0
                        await self._handle_close(signal, db, percentage=pct)
                    case "UPDATE_TP":
                        await self._handle_update_tp(signal, db)
                    case _:
                        return

                await db.commit()

            except (TradeLimitExceeded, DuplicateTradeError, DailyLossExceeded) as e:
                logger.warning("Trade rejected: %s", e)
                await self.notifier.error(str(e))
            except Exception as e:
                logger.exception("Trade engine error processing %s: %s", signal.intent, e)
                await self.notifier.error(f"Trade engine error: {e}")
                await db.rollback()

    # -------------------------------------------------------------------------
    # NEW TRADE
    # -------------------------------------------------------------------------
    async def _handle_new_trade(
        self, signal: ParsedSignal, cfg: UserSettings, db: AsyncSession
    ) -> None:
        # 1. Validate
        if not all([signal.symbol, signal.direction, signal.stop_loss]):
            raise TradeEngineError("NEW_TRADE missing required fields")
        if not signal.take_profits:
            raise TradeEngineError("NEW_TRADE has no take-profit levels")

        entry_min = signal.entry_min or signal.entry_max
        entry_max = signal.entry_max or signal.entry_min
        if not entry_min:
            raise TradeEngineError("NEW_TRADE missing entry price")

        # 2. Check concurrent trade limit
        result = await db.execute(
            select(func.count(Trade.id)).where(Trade.status == "OPEN")
        )
        active_count = result.scalar() or 0
        if active_count >= cfg.max_concurrent_trades:
            raise TradeLimitExceeded(
                f"Max concurrent trades ({cfg.max_concurrent_trades}) reached"
            )

        # 3. Check duplicate
        result = await db.execute(
            select(Trade).where(
                and_(
                    Trade.symbol == signal.symbol,
                    Trade.direction == signal.direction,
                    Trade.status == "OPEN",
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise DuplicateTradeError(
                f"Active {signal.direction} on {signal.symbol} already exists"
            )

        # 4. Check daily loss limit
        await self._check_daily_loss(cfg, db)

        # 5. Calculate position size
        entry_price = (entry_min + entry_max) / 2
        leverage = signal.leverage or 10

        if cfg.paper_trading:
            balance = 10000.0  # Mock balance for paper trading
        else:
            balance = await self.bybit.get_wallet_balance()

        allocation = balance * float(cfg.max_allocation_pct) / 100.0
        quantity = (allocation * leverage) / entry_price

        # 6. Set leverage
        if not cfg.paper_trading:
            await self.bybit.set_leverage(signal.symbol, leverage)

        # 7. Place entry orders
        entry_order_ids = []
        if not cfg.paper_trading:
            entry_strategy = cfg.entry_strategy or "SINGLE_LIMIT"

            if entry_strategy == "SINGLE_LIMIT":
                mid_price = entry_price
                side = "Buy" if signal.direction == "LONG" else "Sell"
                order_id = await self.bybit.place_limit_order(
                    signal.symbol, side, mid_price, quantity
                )
                entry_order_ids.append(order_id)

            elif entry_strategy == "SPLIT_RANGE":
                side = "Buy" if signal.direction == "LONG" else "Sell"
                prices = [entry_min, entry_price, entry_max]
                split_qty = quantity / 3
                for p in prices:
                    oid = await self.bybit.place_limit_order(
                        signal.symbol, side, p, split_qty
                    )
                    entry_order_ids.append(oid)

            elif entry_strategy == "MARKET_IF_IN_RANGE":
                last_price = await self.bybit.get_last_price(signal.symbol)
                side = "Buy" if signal.direction == "LONG" else "Sell"
                low, high = min(entry_min, entry_max), max(entry_min, entry_max)
                if low <= last_price <= high:
                    order_id = await self.bybit.place_market_order(
                        signal.symbol, side, quantity
                    )
                else:
                    order_id = await self.bybit.place_limit_order(
                        signal.symbol, side, entry_price, quantity
                    )
                entry_order_ids.append(order_id)

        # 8. Place SL
        sl_order_id = None
        if not cfg.paper_trading:
            sl_order_id = await self.bybit.place_stop_loss(
                signal.symbol, signal.direction, signal.stop_loss, quantity
            )

        # 9. Calculate TP distribution
        tp_dist = list(cfg.tp_distribution or [25, 25, 25, 25])
        n_tps = len(signal.take_profits)
        if n_tps < len(tp_dist):
            # Redistribute for fewer TPs
            each = 100 // n_tps
            remainder = 100 - each * n_tps
            tp_dist = [each] * n_tps
            tp_dist[-1] += remainder

        # 10. Place TP orders and create targets
        tp_order_ids = []
        trade_targets = []
        for i, tp in enumerate(signal.take_profits):
            alloc_pct = tp_dist[i] if i < len(tp_dist) else 0
            tp_qty = quantity * (alloc_pct / 100.0)
            tp_order_id = None

            if not cfg.paper_trading:
                tp_order_id = await self.bybit.place_take_profit(
                    signal.symbol, signal.direction, tp.price, tp_qty
                )
                tp_order_ids.append(tp_order_id)

            trade_targets.append(
                TradeTarget(
                    level=tp.level,
                    price=tp.price,
                    allocation_pct=alloc_pct,
                    quantity=tp_qty,
                    bybit_order_id=tp_order_id,
                    status="PENDING",
                )
            )

        # 11. Save trade record
        trade = Trade(
            symbol=signal.symbol,
            direction=signal.direction,
            entry_price_avg=entry_price,
            total_quantity=quantity,
            stop_loss=signal.stop_loss,
            leverage=leverage,
            status="OPEN",
            tag=signal.tag,
            entry_filled=cfg.paper_trading,  # Paper trades are "filled" immediately
            opened_at=datetime.utcnow(),
            raw_message=signal.raw_message,
        )
        db.add(trade)
        await db.flush()  # Get trade.id

        for target in trade_targets:
            target.trade_id = trade.id
            db.add(target)

        # Log orders
        for oid in entry_order_ids:
            side = "Buy" if signal.direction == "LONG" else "Sell"
            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=oid,
                order_type="ENTRY",
                side=side,
                price=entry_price,
                quantity=quantity,
            ))

        if sl_order_id:
            close_side = "Buy" if signal.direction == "SHORT" else "Sell"
            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=sl_order_id,
                order_type="STOP_LOSS",
                side=close_side,
                price=signal.stop_loss,
                quantity=quantity,
            ))

        logger.info(
            "Trade opened: %s %s entry=%.6f qty=%.4f leverage=%dx",
            signal.direction, signal.symbol, entry_price, quantity, leverage,
        )

        await self.notifier.trade_opened(trade)

    # -------------------------------------------------------------------------
    # UPDATE SL
    # -------------------------------------------------------------------------
    async def _handle_update_sl(
        self, signal: ParsedSignal, db: AsyncSession
    ) -> None:
        if not signal.symbol:
            raise TradeEngineError("UPDATE_SL missing symbol")

        trade = await self._find_active_trade(signal.symbol, db)
        if not trade:
            logger.warning("No active trade for %s to update SL", signal.symbol)
            return

        new_sl = signal.new_sl_price
        if new_sl == "entry" or new_sl is None:
            new_sl = float(trade.entry_price_avg)
        else:
            new_sl = float(new_sl)

        old_sl = float(trade.stop_loss or 0)

        # Cancel existing SL order
        cfg = await self._get_settings(db)
        if not cfg.paper_trading:
            # Find SL order
            result = await db.execute(
                select(Order).where(
                    and_(
                        Order.trade_id == trade.id,
                        Order.order_type == "STOP_LOSS",
                        Order.status.in_(["NEW", "PARTIALLY_FILLED"]),
                    )
                )
            )
            sl_orders = result.scalars().all()
            for sl_order in sl_orders:
                if sl_order.bybit_order_id:
                    await self.bybit.cancel_order(signal.symbol, sl_order.bybit_order_id)
                sl_order.status = "CANCELLED"

            # Place new SL
            new_sl_id = await self.bybit.place_stop_loss(
                signal.symbol, trade.direction, new_sl, float(trade.total_quantity)
            )
            close_side = "Buy" if trade.direction == "SHORT" else "Sell"
            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=new_sl_id,
                order_type="STOP_LOSS",
                side=close_side,
                price=new_sl,
                quantity=float(trade.total_quantity),
            ))

        trade.stop_loss = new_sl

        db.add(TradeUpdate(
            trade_id=trade.id,
            update_type="SL_MOVE",
            details={"old_sl": old_sl, "new_sl": new_sl},
            raw_message=signal.raw_message,
        ))

        await self.notifier.sl_updated(trade, old_sl, new_sl)
        logger.info("SL updated for %s: %.6f -> %.6f", signal.symbol, old_sl, new_sl)

    # -------------------------------------------------------------------------
    # DCA
    # -------------------------------------------------------------------------
    async def _handle_dca(
        self, signal: ParsedSignal, cfg: UserSettings, db: AsyncSession
    ) -> None:
        if not signal.symbol or not signal.dca_price:
            raise TradeEngineError("DCA missing symbol or price")

        trade = await self._find_active_trade(signal.symbol, db)
        if not trade:
            logger.warning("No active trade for %s to DCA", signal.symbol)
            return

        dca_price = float(signal.dca_price)
        original_qty = float(trade.total_quantity)
        original_entry = float(trade.entry_price_avg)

        # Calculate DCA quantity (same allocation or half)
        if cfg.paper_trading:
            balance = 10000.0
        else:
            balance = await self.bybit.get_wallet_balance()

        leverage = trade.leverage or 10
        allocation = balance * float(cfg.max_allocation_pct) / 100.0
        dca_qty = (allocation * leverage) / dca_price

        # New average entry
        total_qty = original_qty + dca_qty
        new_avg_entry = (original_entry * original_qty + dca_price * dca_qty) / total_qty

        dca_order_id = None
        if not cfg.paper_trading:
            side = "Buy" if trade.direction == "LONG" else "Sell"
            dca_order_id = await self.bybit.place_limit_order(
                signal.symbol, side, dca_price, dca_qty
            )

        # Update trade
        trade.entry_price_avg = new_avg_entry
        trade.total_quantity = total_qty

        # Update existing TP quantities proportionally
        result = await db.execute(
            select(TradeTarget).where(
                and_(TradeTarget.trade_id == trade.id, TradeTarget.status == "PENDING")
            )
        )
        targets = result.scalars().all()
        for target in targets:
            scale = total_qty / original_qty
            new_tp_qty = float(target.quantity) * scale
            target.quantity = new_tp_qty

            if not cfg.paper_trading and target.bybit_order_id:
                await self.bybit.cancel_order(signal.symbol, target.bybit_order_id)
                new_tp_id = await self.bybit.place_take_profit(
                    signal.symbol, trade.direction, float(target.price), new_tp_qty
                )
                target.bybit_order_id = new_tp_id

        # Update SL order quantity
        if not cfg.paper_trading:
            result = await db.execute(
                select(Order).where(
                    and_(
                        Order.trade_id == trade.id,
                        Order.order_type == "STOP_LOSS",
                        Order.status == "NEW",
                    )
                )
            )
            sl_orders = result.scalars().all()
            for sl_order in sl_orders:
                if sl_order.bybit_order_id:
                    await self.bybit.cancel_order(signal.symbol, sl_order.bybit_order_id)
                sl_order.status = "CANCELLED"

            new_sl_id = await self.bybit.place_stop_loss(
                signal.symbol, trade.direction, float(trade.stop_loss), total_qty
            )
            close_side = "Buy" if trade.direction == "SHORT" else "Sell"
            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=new_sl_id,
                order_type="STOP_LOSS",
                side=close_side,
                price=float(trade.stop_loss),
                quantity=total_qty,
            ))

        if dca_order_id:
            side = "Buy" if trade.direction == "LONG" else "Sell"
            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=dca_order_id,
                order_type="DCA",
                side=side,
                price=dca_price,
                quantity=dca_qty,
            ))

        db.add(TradeUpdate(
            trade_id=trade.id,
            update_type="DCA",
            details={
                "dca_price": dca_price,
                "dca_qty": dca_qty,
                "new_avg_entry": new_avg_entry,
                "new_total_qty": total_qty,
            },
            raw_message=signal.raw_message,
        ))

        await self.notifier.dca_executed(trade, dca_price)
        logger.info("DCA executed for %s at %.6f, new avg entry=%.6f", signal.symbol, dca_price, new_avg_entry)

    # -------------------------------------------------------------------------
    # CLOSE TRADE
    # -------------------------------------------------------------------------
    async def _handle_close(
        self, signal: ParsedSignal, db: AsyncSession, percentage: float = 100.0
    ) -> None:
        if not signal.symbol:
            raise TradeEngineError("CLOSE_TRADE missing symbol")

        trade = await self._find_active_trade(signal.symbol, db)
        if not trade:
            logger.warning("No active trade for %s to close", signal.symbol)
            return

        cfg = await self._get_settings(db)
        qty_to_close = float(trade.total_quantity) * (percentage / 100.0)

        if not cfg.paper_trading:
            # Cancel all open orders
            await self.bybit.cancel_all_orders(signal.symbol)

            # Place market close order
            close_side = "Buy" if trade.direction == "SHORT" else "Sell"
            close_order_id = await self.bybit.place_market_order(
                signal.symbol, close_side, qty_to_close
            )

            db.add(Order(
                trade_id=trade.id,
                bybit_order_id=close_order_id,
                order_type="CLOSE",
                side=close_side,
                price=None,
                quantity=qty_to_close,
            ))

            # Fetch actual PnL from position
            try:
                position = await self.bybit.get_position(signal.symbol)
                realized_pnl = float(position.get("cumRealisedPnl", 0))
            except Exception:
                realized_pnl = 0.0
        else:
            realized_pnl = 0.0

        if percentage >= 100.0:
            trade.status = "CLOSED"
            trade.closed_at = datetime.utcnow()
            trade.pnl = realized_pnl
            entry = float(trade.entry_price_avg or 0)
            if entry > 0:
                trade.pnl_pct = (realized_pnl / (entry * float(trade.total_quantity))) * 100
        else:
            trade.total_quantity = float(trade.total_quantity) - qty_to_close

        db.add(TradeUpdate(
            trade_id=trade.id,
            update_type="CLOSE" if percentage >= 100.0 else "PARTIAL_CLOSE",
            details={
                "percentage": percentage,
                "qty_closed": qty_to_close,
                "realized_pnl": realized_pnl,
            },
            raw_message=signal.raw_message,
        ))

        # Mark pending targets as cancelled
        result = await db.execute(
            select(TradeTarget).where(
                and_(TradeTarget.trade_id == trade.id, TradeTarget.status == "PENDING")
            )
        )
        for target in result.scalars().all():
            target.status = "CANCELLED"

        if percentage >= 100.0:
            await self.notifier.trade_closed(trade)
        logger.info(
            "Trade %s closed %.0f%% for %s",
            trade.id, percentage, signal.symbol,
        )

    # -------------------------------------------------------------------------
    # UPDATE TP
    # -------------------------------------------------------------------------
    async def _handle_update_tp(
        self, signal: ParsedSignal, db: AsyncSession
    ) -> None:
        if not signal.symbol:
            raise TradeEngineError("UPDATE_TP missing symbol")

        trade = await self._find_active_trade(signal.symbol, db)
        if not trade:
            logger.warning("No active trade for %s to update TP", signal.symbol)
            return

        if not signal.take_profits:
            logger.warning("UPDATE_TP has no new TP levels for %s", signal.symbol)
            return

        cfg = await self._get_settings(db)

        # Cancel existing TP orders and update
        result = await db.execute(
            select(TradeTarget).where(
                and_(TradeTarget.trade_id == trade.id, TradeTarget.status == "PENDING")
            )
        )
        existing_targets = {t.level: t for t in result.scalars().all()}

        for tp in signal.take_profits:
            target = existing_targets.get(tp.level)
            if target:
                if not cfg.paper_trading and target.bybit_order_id:
                    await self.bybit.cancel_order(signal.symbol, target.bybit_order_id)
                target.price = tp.price
                if not cfg.paper_trading:
                    new_tp_id = await self.bybit.place_take_profit(
                        signal.symbol, trade.direction, tp.price, float(target.quantity)
                    )
                    target.bybit_order_id = new_tp_id

        db.add(TradeUpdate(
            trade_id=trade.id,
            update_type="TP_ADJUST",
            details={"new_tps": [{"level": tp.level, "price": tp.price} for tp in signal.take_profits]},
            raw_message=signal.raw_message,
        ))
        logger.info("TP updated for %s", signal.symbol)

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    async def _find_active_trade(
        self, symbol: str, db: AsyncSession
    ) -> Optional[Trade]:
        result = await db.execute(
            select(Trade).where(
                and_(Trade.symbol == symbol, Trade.status == "OPEN")
            )
        )
        return result.scalar_one_or_none()

    async def _check_daily_loss(self, cfg: UserSettings, db: AsyncSession) -> None:
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await db.execute(
            select(func.sum(Trade.pnl)).where(
                and_(
                    Trade.status == "CLOSED",
                    Trade.closed_at >= today,
                    Trade.pnl < 0,
                )
            )
        )
        daily_loss = abs(float(result.scalar() or 0))

        if cfg.paper_trading:
            balance = 10000.0
        else:
            balance = await self.bybit.get_wallet_balance()

        max_daily_loss = balance * float(cfg.max_daily_loss_pct) / 100.0
        if daily_loss >= max_daily_loss:
            await self.notifier.daily_loss_limit(daily_loss)
            raise DailyLossExceeded(
                f"Daily loss {daily_loss:.2f} USDT exceeds limit {max_daily_loss:.2f} USDT"
            )

    async def handle_tp_fill(self, symbol: str, tp_level: int, db: AsyncSession) -> None:
        """Called by position monitor when a TP order is filled."""
        trade = await self._find_active_trade(symbol, db)
        if not trade:
            return

        result = await db.execute(
            select(TradeTarget).where(
                and_(
                    TradeTarget.trade_id == trade.id,
                    TradeTarget.level == tp_level,
                )
            )
        )
        target = result.scalar_one_or_none()
        if target:
            target.status = "FILLED"
            target.filled_at = datetime.utcnow()

        cfg = await self._get_settings(db)

        # Auto-breakeven: move SL to entry after TP1
        if tp_level == 1 and cfg.auto_breakeven:
            fake_signal = ParsedSignal(
                intent="UPDATE_SL",
                confidence=1.0,
                symbol=symbol,
                new_sl_price="entry",
                raw_message="[AUTO] TP1 hit - moving SL to breakeven",
            )
            await self._handle_update_sl(fake_signal, db)

        await self.notifier.tp_hit(trade, tp_level, 0.0)

    async def handle_sl_fill(self, symbol: str, db: AsyncSession) -> None:
        """Called by position monitor when SL order is filled."""
        trade = await self._find_active_trade(symbol, db)
        if not trade:
            return

        trade.status = "CLOSED"
        trade.closed_at = datetime.utcnow()
        await self.notifier.sl_hit(trade, float(trade.pnl or 0))
