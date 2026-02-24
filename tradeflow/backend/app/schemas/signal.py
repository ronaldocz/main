from typing import List, Literal, Optional, Union
from pydantic import BaseModel


class TakeProfit(BaseModel):
    level: int
    price: Optional[float] = None  # None means remove this TP level


class ParsedSignal(BaseModel):
    intent: Literal[
        "NEW_TRADE",
        "UPDATE_SL",
        "UPDATE_TP",
        "DCA",
        "CLOSE_TRADE",
        "PARTIAL_CLOSE",
        "IRRELEVANT",
        "LOW_CONFIDENCE",
    ]
    confidence: float
    symbol: Optional[str] = None
    direction: Optional[Literal["LONG", "SHORT"]] = None
    entry_min: Optional[float] = None
    entry_max: Optional[float] = None
    stop_loss: Optional[float] = None
    leverage: Optional[int] = None
    take_profits: Optional[List[TakeProfit]] = None
    dca_price: Optional[float] = None
    new_sl_price: Optional[Union[float, str]] = None  # float or "entry"
    close_percentage: Optional[float] = None
    tag: Optional[str] = None
    raw_message: str = ""
