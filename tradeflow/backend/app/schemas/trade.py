from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel


class TradeTargetSchema(BaseModel):
    id: UUID
    level: int
    price: float
    allocation_pct: float
    quantity: Optional[float] = None
    bybit_order_id: Optional[str] = None
    status: str
    filled_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TradeUpdateSchema(BaseModel):
    id: UUID
    update_type: str
    details: Optional[dict] = None
    raw_message: Optional[str] = None
    processed_at: datetime

    class Config:
        from_attributes = True


class TradeListItem(BaseModel):
    id: UUID
    symbol: str
    direction: str
    entry_price_avg: Optional[float] = None
    total_quantity: Optional[float] = None
    stop_loss: Optional[float] = None
    leverage: Optional[int] = None
    status: str
    tag: Optional[str] = None
    pnl: Optional[float] = None
    pnl_pct: Optional[float] = None
    entry_filled: bool
    opened_at: datetime
    closed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TradeDetail(TradeListItem):
    targets: List[TradeTargetSchema] = []
    updates: List[TradeUpdateSchema] = []
    raw_message: Optional[str] = None


class TradeCreate(BaseModel):
    symbol: str
    direction: str
    leverage: Optional[int] = None
    entry_price_avg: Optional[float] = None
    stop_loss: Optional[float] = None
    tag: Optional[str] = None
    raw_message: Optional[str] = None


class TradeSchema(TradeListItem):
    pass


class UpdateSLRequest(BaseModel):
    new_sl_price: float


class CloseTradeRequest(BaseModel):
    percentage: Optional[float] = 100.0
