from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SignalLog, get_db
from app.utils.auth import get_current_user

router = APIRouter(prefix="/api/signals", tags=["signals"])


@router.get("")
async def list_signals(
    intent: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    q = select(SignalLog).order_by(SignalLog.received_at.desc())
    if intent:
        q = q.where(SignalLog.parsed_intent == intent.upper())

    total_result = await db.execute(select(SignalLog))
    total = len(total_result.scalars().all())

    q = q.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(item.id),
                "telegram_message_id": item.telegram_message_id,
                "raw_text": item.raw_text[:200],
                "parsed_intent": item.parsed_intent,
                "confidence": float(item.confidence) if item.confidence else None,
                "is_edit": item.is_edit,
                "processed": item.processed,
                "error": item.error,
                "received_at": item.received_at.isoformat() if item.received_at else None,
            }
            for item in items
        ],
    }


@router.get("/flagged")
async def list_flagged_signals(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    result = await db.execute(
        select(SignalLog).where(
            SignalLog.parsed_intent == "LOW_CONFIDENCE"
        ).order_by(SignalLog.received_at.desc())
    )
    items = result.scalars().all()
    return [
        {
            "id": str(item.id),
            "raw_text": item.raw_text,
            "parsed_data": item.parsed_data,
            "confidence": float(item.confidence) if item.confidence else None,
            "received_at": item.received_at.isoformat() if item.received_at else None,
        }
        for item in items
    ]


@router.post("/{signal_id}/execute")
async def execute_signal(
    signal_id: UUID,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await db.execute(
        select(SignalLog).where(SignalLog.id == signal_id)
    )
    log = result.scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Signal not found")

    if not log.parsed_data:
        raise HTTPException(status_code=400, detail="No parsed data to execute")

    from app.schemas.signal import ParsedSignal
    from app.services.ai_parser import AIParser
    from app.services.bybit_executor import BybitExecutor
    from app.services.notifier import Notifier
    from app.services.trade_engine import TradeEngine
    from app.models import AsyncSessionLocal

    parsed = ParsedSignal(**log.parsed_data)
    parsed.intent = parsed.intent.replace("LOW_CONFIDENCE", "NEW_TRADE")

    engine = TradeEngine(BybitExecutor(), AsyncSessionLocal, Notifier())
    await engine.process_signal(parsed)

    log.processed = True
    await db.commit()
    return {"message": "Signal executed"}


@router.post("/{signal_id}/dismiss")
async def dismiss_signal(
    signal_id: UUID,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await db.execute(
        select(SignalLog).where(SignalLog.id == signal_id)
    )
    log = result.scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Signal not found")

    log.parsed_intent = "DISMISSED"
    log.processed = True
    await db.commit()
    return {"message": "Signal dismissed"}
