from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://tradeflow:changeme@localhost:5432/tradeflow"

    # Telegram Listener
    TELEGRAM_API_ID: Optional[int] = None
    TELEGRAM_API_HASH: Optional[str] = None
    TELEGRAM_PHONE: Optional[str] = None
    TELEGRAM_CHANNEL_ID: Optional[int] = None
    TELEGRAM_SESSION_NAME: str = "tradeflow"
    TELEGRAM_SESSION_PATH: str = "/app/sessions"

    # Telegram Notification Bot
    NOTIFICATION_BOT_TOKEN: Optional[str] = None
    NOTIFICATION_CHAT_ID: Optional[int] = None
    NOTIFICATIONS_ENABLED: bool = True

    # Bybit
    BYBIT_API_KEY: Optional[str] = None
    BYBIT_API_SECRET: Optional[str] = None
    BYBIT_TESTNET: bool = True
    BYBIT_RECV_WINDOW: int = 5000

    # AI Parser
    ANTHROPIC_API_KEY: Optional[str] = None
    AI_MODEL: str = "claude-haiku-4-5-20251001"
    AI_CONFIDENCE_THRESHOLD: float = 0.7
    AI_MAX_RETRIES: int = 2

    # Security
    ENCRYPTION_KEY: str = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    SECRET_KEY: str = "change-me-in-production-must-be-32-chars-min"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # Dashboard Auth
    DASHBOARD_USERNAME: str = "admin"
    DASHBOARD_PASSWORD: str = "changeme"

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
