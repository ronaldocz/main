import uuid
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, Numeric, String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .database import Base


class Trade(Base):
    __tablename__ = "trades"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("user_settings.id"), nullable=True)
    symbol = Column(String(20), nullable=False)
    direction = Column(String(5), nullable=False)     # LONG or SHORT
    entry_price_avg = Column(Numeric(20, 8), nullable=True)
    total_quantity = Column(Numeric(20, 8), nullable=True)
    stop_loss = Column(Numeric(20, 8), nullable=True)
    leverage = Column(Integer, nullable=True)
    status = Column(String(20), default="OPEN")       # OPEN, CLOSED, CANCELLED
    tag = Column(String(50), nullable=True)
    pnl = Column(Numeric(20, 8), nullable=True)
    pnl_pct = Column(Numeric(10, 4), nullable=True)
    entry_filled = Column(Boolean, default=False)
    opened_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)
    raw_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    targets = relationship("TradeTarget", back_populates="trade", cascade="all, delete-orphan")
    updates = relationship("TradeUpdate", back_populates="trade", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="trade", cascade="all, delete-orphan")
