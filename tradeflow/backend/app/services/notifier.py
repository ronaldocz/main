import logging
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False


class Notifier:
    def __init__(self):
        self.bot_token = settings.NOTIFICATION_BOT_TOKEN
        self.chat_id = settings.NOTIFICATION_CHAT_ID
        self.enabled = settings.NOTIFICATIONS_ENABLED
        self._base_url = f"https://api.telegram.org/bot{self.bot_token}"

    async def send(self, message: str) -> None:
        if not self.enabled or not self.bot_token or not self.chat_id:
            logger.debug("Notifications disabled or not configured. Skipping: %s", message[:50])
            return

        if not HTTPX_AVAILABLE:
            logger.warning("httpx not available. Cannot send notification.")
            return

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._base_url}/sendMessage",
                    json={
                        "chat_id": self.chat_id,
                        "text": message,
                        "parse_mode": "HTML",
                    },
                    timeout=10,
                )
                if resp.status_code != 200:
                    logger.error("Telegram notification failed: %s", resp.text)
        except Exception as e:
            logger.error("Failed to send notification: %s", e)

    async def trade_opened(self, trade) -> None:
        msg = (
            f"✅ <b>Trade Opened</b>\n"
            f"Symbol: {trade.symbol} {trade.direction}\n"
            f"Entry: {trade.entry_price_avg}\n"
            f"SL: {trade.stop_loss}\n"
            f"Leverage: {trade.leverage}x\n"
            f"Tag: {trade.tag or '-'}"
        )
        await self.send(msg)

    async def tp_hit(self, trade, level: int, pnl: float) -> None:
        msg = (
            f"🎯 <b>TP{level} Hit</b>\n"
            f"Symbol: {trade.symbol} {trade.direction}\n"
            f"Partial PnL: {pnl:+.2f} USDT"
        )
        await self.send(msg)

    async def sl_hit(self, trade, loss: float) -> None:
        msg = (
            f"❌ <b>Stop Loss Hit</b>\n"
            f"Symbol: {trade.symbol} {trade.direction}\n"
            f"Loss: {loss:+.2f} USDT ({trade.pnl_pct:+.2f}%)"
        )
        await self.send(msg)

    async def trade_closed(self, trade) -> None:
        emoji = "✅" if (trade.pnl or 0) >= 0 else "❌"
        msg = (
            f"{emoji} <b>Trade Closed</b>\n"
            f"Symbol: {trade.symbol} {trade.direction}\n"
            f"PnL: {trade.pnl:+.2f} USDT ({trade.pnl_pct:+.2f}%)"
        )
        await self.send(msg)

    async def sl_updated(self, trade, old_sl: float, new_sl: float) -> None:
        msg = (
            f"⚠️ <b>SL Updated</b>\n"
            f"Symbol: {trade.symbol}\n"
            f"SL: {old_sl} → {new_sl}"
        )
        await self.send(msg)

    async def dca_executed(self, trade, dca_price: float) -> None:
        msg = (
            f"📥 <b>DCA Executed</b>\n"
            f"Symbol: {trade.symbol}\n"
            f"DCA Price: {dca_price}\n"
            f"New Avg Entry: {trade.entry_price_avg}"
        )
        await self.send(msg)

    async def error(self, description: str) -> None:
        await self.send(f"🚨 <b>Error</b>\n{description}")

    async def daily_loss_limit(self, daily_loss: float) -> None:
        msg = (
            f"🛑 <b>Daily Loss Limit Reached</b>\n"
            f"Daily Loss: {daily_loss:.2f} USDT\n"
            f"Trading paused."
        )
        await self.send(msg)

    async def low_confidence_signal(self, raw_message: str) -> None:
        msg = (
            f"⚠️ <b>Low Confidence Signal</b>\n"
            f"Review needed:\n<code>{raw_message[:200]}</code>"
        )
        await self.send(msg)
