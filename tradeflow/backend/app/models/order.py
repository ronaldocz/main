import uuid
from datetime import datetime
from sqlalchemy import Column, DateTime, Numeric, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .database import Base


class Order(Base):
    __tablename__ = "orders_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id = Column(UUID(as_uuid=True), ForeignKey("trades.id"), nullable=False)
    bybit_order_id = Column(String(50), nullable=True)
    order_type = Column(String(20), nullable=False)   # ENTRY, STOP_LOSS, TAKE_PROFIT, DCA, CLOSE
    side = Column(String(4), nullable=False)          # Buy or Sell
    price = Column(Numeric(20, 8), nullable=True)
    quantity = Column(Numeric(20, 8), nullable=False)
    status = Column(String(20), default="NEW")        # NEW, FILLED, PARTIALLY_FILLED, CANCELLED, REJECTED
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    trade = relationship("Trade", back_populates="orders")
