import uuid
from datetime import datetime
from sqlalchemy import Column, DateTime, String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from .database import Base


class TradeUpdate(Base):
    __tablename__ = "trade_updates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id = Column(UUID(as_uuid=True), ForeignKey("trades.id"), nullable=False)
    update_type = Column(String(20), nullable=False)  # SL_MOVE, DCA, TP_ADJUST, PARTIAL_CLOSE, CLOSE
    details = Column(JSONB, nullable=True)
    raw_message = Column(Text, nullable=True)
    processed_at = Column(DateTime, default=datetime.utcnow)

    trade = relationship("Trade", back_populates="updates")
