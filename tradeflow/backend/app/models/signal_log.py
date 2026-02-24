import uuid
from datetime import datetime
from sqlalchemy import BigInteger, Boolean, Column, DateTime, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from .database import Base


class SignalLog(Base):
    __tablename__ = "signal_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_message_id = Column(BigInteger, nullable=True)
    raw_text = Column(Text, nullable=False)
    parsed_intent = Column(String(20), nullable=True)
    parsed_data = Column(JSONB, nullable=True)
    confidence = Column(Numeric(3, 2), nullable=True)
    is_edit = Column(Boolean, default=False)
    processed = Column(Boolean, default=False)
    error = Column(Text, nullable=True)
    received_at = Column(DateTime, default=datetime.utcnow)
