import asyncio
import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_dashboard import router as dashboard_router
from app.api.routes_settings import router as settings_router
from app.api.routes_signals import router as signals_router
from app.api.routes_system import router as system_router
from app.api.routes_trades import router as trades_router
from app.models.database import create_tables, AsyncSessionLocal
from app.config import settings

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TradeFlow API",
    description="Telegram-to-Bybit Trade Copier",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://frontend:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(system_router)
app.include_router(settings_router)
app.include_router(trades_router)
app.include_router(dashboard_router)
app.include_router(signals_router)

# Background task handles
_bg_tasks: list = []


@app.on_event("startup")
async def startup_event():
    logger.info("TradeFlow backend starting...")

    # Create DB tables
    await create_tables()
    logger.info("Database tables created/verified")

    # Start background services
    await _start_background_services()


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("TradeFlow backend shutting down...")
    for task in _bg_tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def _start_background_services():
    from app.services.ai_parser import AIParser
    from app.services.bybit_executor import BybitExecutor
    from app.services.notifier import Notifier
    from app.services.position_monitor import PositionMonitor
    from app.services.telegram_listener import TelegramListener
    from app.services.trade_engine import TradeEngine

    notifier = Notifier()
    bybit = BybitExecutor()
    trade_engine = TradeEngine(bybit, AsyncSessionLocal, notifier)
    ai_parser = AIParser()

    # Start position monitor
    monitor = PositionMonitor(trade_engine, AsyncSessionLocal)
    monitor_task = asyncio.create_task(_run_with_restart(monitor.start, "PositionMonitor"))
    _bg_tasks.append(monitor_task)

    # Start Telegram listener (only if credentials configured)
    if settings.TELEGRAM_API_ID and settings.TELEGRAM_API_HASH:
        listener = TelegramListener(ai_parser, trade_engine, AsyncSessionLocal)
        listener_task = asyncio.create_task(
            _run_with_restart(listener.start, "TelegramListener")
        )
        _bg_tasks.append(listener_task)
        logger.info("Telegram listener scheduled")
    else:
        logger.warning("Telegram credentials not set. Listener not started.")


async def _run_with_restart(coro_func, name: str, max_retries: int = 10):
    """Run a coroutine, restarting it on failure with exponential backoff."""
    delay = 5
    for attempt in range(max_retries):
        try:
            await coro_func()
            return  # Clean exit
        except asyncio.CancelledError:
            logger.info("%s cancelled", name)
            return
        except Exception as e:
            logger.error("%s crashed (attempt %d): %s", name, attempt + 1, e)
            if attempt < max_retries - 1:
                await asyncio.sleep(delay)
                delay = min(delay * 2, 120)
    logger.error("%s failed after %d attempts", name, max_retries)
