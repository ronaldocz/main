from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Trade, TradeTarget, TradeUpdate, get_db
from app.schemas.trade import CloseTradeRequest, TradeDetail, TradeListItem, UpdateSLRequest
from app.utils.auth import get_current_user

router = APIRouter(prefix="/api/trades", tags=["trades"])


@router.get("", response_model=List[TradeListItem])
async def list_trades(
    status: Optional[str] = None,
    symbol: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    q = select(Trade).order_by(Trade.opened_at.desc())
    if status:
        q = q.where(Trade.status == status.upper())
    if symbol:
        q = q.where(Trade.symbol == symbol.upper())
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/active", response_model=List[TradeListItem])
async def list_active_trades(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    result = await db.execute(
        select(Trade).where(Trade.status == "OPEN").order_by(Trade.opened_at.desc())
    )
    return result.scalars().all()


@router.get("/{trade_id}", response_model=TradeDetail)
async def get_trade(
    trade_id: UUID,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    result = await db.execute(
        select(Trade)
        .options(selectinload(Trade.targets), selectinload(Trade.updates))
        .where(Trade.id == trade_id)
    )
    trade = result.scalar_one_or_none()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")
    return trade


@router.post("/{trade_id}/close")
async def close_trade(
    trade_id: UUID,
    payload: CloseTradeRequest = CloseTradeRequest(),
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    from app.services.bybit_executor import BybitExecutor
    from app.services.notifier import Notifier
    from app.services.trade_engine import TradeEngine
    from app.models import AsyncSessionLocal

    result = await db.execute(select(Trade).where(Trade.id == trade_id))
    trade = result.scalar_one_or_none()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")
    if trade.status != "OPEN":
        raise HTTPException(status_code=400, detail="Trade is not open")

    from app.schemas.signal import ParsedSignal

    signal = ParsedSignal(
        intent="CLOSE_TRADE",
        confidence=1.0,
        symbol=trade.symbol,
        close_percentage=payload.percentage,
        raw_message="[MANUAL] Dashboard close",
    )

    engine = TradeEngine(BybitExecutor(), AsyncSessionLocal, Notifier())
    await engine.process_signal(signal)
    return {"message": "Close order submitted"}


@router.put("/{trade_id}/sl")
async def update_trade_sl(
    trade_id: UUID,
    payload: UpdateSLRequest,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    from app.services.bybit_executor import BybitExecutor
    from app.services.notifier import Notifier
    from app.services.trade_engine import TradeEngine
    from app.models import AsyncSessionLocal
    from app.schemas.signal import ParsedSignal

    result = await db.execute(select(Trade).where(Trade.id == trade_id))
    trade = result.scalar_one_or_none()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")

    signal = ParsedSignal(
        intent="UPDATE_SL",
        confidence=1.0,
        symbol=trade.symbol,
        new_sl_price=payload.new_sl_price,
        raw_message="[MANUAL] Dashboard SL update",
    )

    engine = TradeEngine(BybitExecutor(), AsyncSessionLocal, Notifier())
    await engine.process_signal(signal)
    return {"message": "SL update submitted"}


@router.delete("/{trade_id}")
async def cancel_trade(
    trade_id: UUID,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    result = await db.execute(select(Trade).where(Trade.id == trade_id))
    trade = result.scalar_one_or_none()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")
    if trade.status != "OPEN" or trade.entry_filled:
        raise HTTPException(status_code=400, detail="Cannot cancel a filled trade")

    trade.status = "CANCELLED"
    await db.commit()
    return {"message": "Trade cancelled"}
