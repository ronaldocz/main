import uuid
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, Numeric, String, Text, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB
from .database import Base


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bybit_api_key = Column(Text, nullable=True)       # AES-256-GCM encrypted
    bybit_api_secret = Column(Text, nullable=True)    # AES-256-GCM encrypted
    bybit_testnet = Column(Boolean, default=True)
    telegram_channel_id = Column(BigInteger, nullable=True)
    max_allocation_pct = Column(Numeric(5, 2), default=10.00)
    max_concurrent_trades = Column(Integer, default=5)
    max_daily_loss_pct = Column(Numeric(5, 2), default=20.00)
    auto_breakeven = Column(Boolean, default=False)
    tp_distribution = Column(JSONB, default=lambda: [25, 25, 25, 25])
    entry_strategy = Column(String(20), default="SINGLE_LIMIT")
    trading_enabled = Column(Boolean, default=False)
    paper_trading = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
