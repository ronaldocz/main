import uuid
from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, Numeric, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .database import Base


class TradeTarget(Base):
    __tablename__ = "trade_targets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id = Column(UUID(as_uuid=True), ForeignKey("trades.id"), nullable=False)
    level = Column(Integer, nullable=False)           # 1, 2, 3, 4
    price = Column(Numeric(20, 8), nullable=False)
    allocation_pct = Column(Numeric(5, 2), nullable=False)
    quantity = Column(Numeric(20, 8), nullable=True)
    bybit_order_id = Column(String(50), nullable=True)
    status = Column(String(20), default="PENDING")    # PENDING, FILLED, CANCELLED
    filled_at = Column(DateTime, nullable=True)

    trade = relationship("Trade", back_populates="targets")
