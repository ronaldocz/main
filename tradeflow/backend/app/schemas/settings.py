from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, field_validator


class UserSettingsSchema(BaseModel):
    id: UUID
    bybit_testnet: bool
    telegram_channel_id: Optional[int] = None
    max_allocation_pct: float
    max_concurrent_trades: int
    max_daily_loss_pct: float
    auto_breakeven: bool
    tp_distribution: List[int]
    entry_strategy: str
    trading_enabled: bool
    paper_trading: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserSettingsUpdate(BaseModel):
    bybit_api_key: Optional[str] = None
    bybit_api_secret: Optional[str] = None
    bybit_testnet: Optional[bool] = None
    telegram_channel_id: Optional[int] = None
    max_allocation_pct: Optional[float] = None
    max_concurrent_trades: Optional[int] = None
    max_daily_loss_pct: Optional[float] = None
    auto_breakeven: Optional[bool] = None
    tp_distribution: Optional[List[int]] = None
    entry_strategy: Optional[str] = None
    trading_enabled: Optional[bool] = None
    paper_trading: Optional[bool] = None

    @field_validator("tp_distribution")
    @classmethod
    def validate_tp_distribution(cls, v):
        if v is not None:
            if len(v) != 4:
                raise ValueError("tp_distribution must have exactly 4 values")
            if sum(v) != 100:
                raise ValueError("tp_distribution values must sum to 100")
        return v

    @field_validator("max_allocation_pct")
    @classmethod
    def validate_allocation(cls, v):
        if v is not None and not (1 <= v <= 25):
            raise ValueError("max_allocation_pct must be between 1 and 25")
        return v

    @field_validator("max_concurrent_trades")
    @classmethod
    def validate_concurrent(cls, v):
        if v is not None and not (1 <= v <= 20):
            raise ValueError("max_concurrent_trades must be between 1 and 20")
        return v
