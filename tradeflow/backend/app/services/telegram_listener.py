import asyncio
import logging
import os
from datetime import datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import SignalLog

if TYPE_CHECKING:
    from app.services.ai_parser import AIParser
    from app.services.trade_engine import TradeEngine

logger = logging.getLogger(__name__)

try:
    from telethon import TelegramClient, events
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False
    logger.warning("Telethon not installed. Telegram listener disabled.")


class TelegramListener:
    def __init__(
        self,
        ai_parser: "AIParser",
        trade_engine: "TradeEngine",
        db_session_factory,
    ):
        self.ai_parser = ai_parser
        self.trade_engine = trade_engine
        self.db_session_factory = db_session_factory
        self.client: Optional[object] = None
        self._running = False
        self._channel_id = settings.TELEGRAM_CHANNEL_ID

    async def start(self) -> None:
        if not TELETHON_AVAILABLE:
            logger.error("Telethon not installed. Cannot start Telegram listener.")
            return

        if not all([settings.TELEGRAM_API_ID, settings.TELEGRAM_API_HASH, settings.TELEGRAM_PHONE]):
            logger.warning("Telegram credentials not configured. Listener disabled.")
            return

        session_path = os.path.join(
            settings.TELEGRAM_SESSION_PATH,
            settings.TELEGRAM_SESSION_NAME,
        )

        self.client = TelegramClient(
            session_path,
            settings.TELEGRAM_API_ID,
            settings.TELEGRAM_API_HASH,
        )

        await self._connect_with_retry()

    async def _connect_with_retry(self, max_retries: int = 5) -> None:
        delay = 2
        for attempt in range(max_retries):
            try:
                await self.client.start(phone=settings.TELEGRAM_PHONE)
                self._running = True

                if self._channel_id:
                    self.client.add_event_handler(
                        self.on_message,
                        events.NewMessage(chats=[self._channel_id]),
                    )
                    self.client.add_event_handler(
                        self.on_message_edit,
                        events.MessageEdited(chats=[self._channel_id]),
                    )

                logger.info("Telegram listener started, monitoring channel %s", self._channel_id)
                await self.client.run_until_disconnected()
                return

            except Exception as e:
                logger.error("Telegram connection attempt %d failed: %s", attempt + 1, e)
                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 60)
                else:
                    logger.error("All Telegram connection attempts failed.")
                    raise

    async def stop(self) -> None:
        self._running = False
        if self.client:
            await self.client.disconnect()

    async def on_message(self, event) -> None:
        raw_text = event.message.text
        if not raw_text:
            return
        await self._process_message(raw_text, event.message.id, is_edit=False)

    async def on_message_edit(self, event) -> None:
        raw_text = event.message.text
        if not raw_text:
            return
        await self._process_message(raw_text, event.message.id, is_edit=True)

    async def _process_message(
        self,
        raw_text: str,
        message_id: int,
        is_edit: bool,
    ) -> None:
        log_entry = SignalLog(
            telegram_message_id=message_id,
            raw_text=raw_text,
            is_edit=is_edit,
            received_at=datetime.utcnow(),
        )

        try:
            parsed = await self.ai_parser.parse(raw_text, is_edit=is_edit)

            if parsed:
                log_entry.parsed_intent = parsed.intent
                log_entry.parsed_data = parsed.model_dump()
                log_entry.confidence = float(parsed.confidence)

                if parsed.intent not in ("IRRELEVANT", "LOW_CONFIDENCE"):
                    await self.trade_engine.process_signal(parsed, is_edit=is_edit)
                    log_entry.processed = True

        except Exception as e:
            logger.error("Error processing message %d: %s", message_id, e)
            log_entry.error = str(e)

        finally:
            async with self.db_session_factory() as db:
                db.add(log_entry)
                await db.commit()
