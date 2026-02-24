from datetime import datetime, timedelta
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Trade, get_db
from app.utils.auth import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
async def get_summary(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    # Total PnL
    result = await db.execute(
        select(func.sum(Trade.pnl), func.count(Trade.id)).where(
            Trade.status == "CLOSED"
        )
    )
    row = result.one()
    total_pnl = float(row[0] or 0)
    total_closed = int(row[1] or 0)

    # Wins / Losses
    result_wins = await db.execute(
        select(func.count(Trade.id)).where(
            and_(Trade.status == "CLOSED", Trade.pnl >= 0)
        )
    )
    wins = int(result_wins.scalar() or 0)
    losses = total_closed - wins

    # Active trades
    result_active = await db.execute(
        select(func.count(Trade.id)).where(Trade.status == "OPEN")
    )
    active_count = int(result_active.scalar() or 0)

    win_rate = (wins / total_closed * 100) if total_closed > 0 else 0.0

    return {
        "total_pnl": total_pnl,
        "win_rate": round(win_rate, 2),
        "wins": wins,
        "losses": losses,
        "total_closed": total_closed,
        "active_trades": active_count,
    }


@router.get("/pnl-chart")
async def get_pnl_chart(
    range: str = "30D",
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    range_days = {"7D": 7, "30D": 30, "90D": 90, "ALL": 3650}.get(range, 30)
    since = datetime.utcnow() - timedelta(days=range_days)

    result = await db.execute(
        select(
            func.date_trunc("day", Trade.closed_at).label("day"),
            func.sum(Trade.pnl).label("daily_pnl"),
            func.count(Trade.id).label("trade_count"),
        )
        .where(and_(Trade.status == "CLOSED", Trade.closed_at >= since))
        .group_by("day")
        .order_by("day")
    )

    rows = result.all()
    data = []
    cumulative = 0.0
    for row in rows:
        cumulative += float(row.daily_pnl or 0)
        data.append(
            {
                "date": row.day.strftime("%Y-%m-%d") if row.day else None,
                "daily_pnl": float(row.daily_pnl or 0),
                "cumulative_pnl": cumulative,
                "trade_count": int(row.trade_count or 0),
            }
        )
    return data


@router.get("/monthly")
async def get_monthly(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    result = await db.execute(
        select(
            func.date_trunc("month", Trade.closed_at).label("month"),
            func.sum(Trade.pnl).label("pnl"),
            func.count(Trade.id).label("total"),
            func.sum(
                func.cast(Trade.pnl >= 0, type_=func.count(Trade.id).type)
            ).label("wins"),
        )
        .where(Trade.status == "CLOSED")
        .group_by("month")
        .order_by("month")
    )

    rows = result.all()
    return [
        {
            "month": row.month.strftime("%Y-%m") if row.month else None,
            "pnl": float(row.pnl or 0),
            "total_trades": int(row.total or 0),
            "wins": int(row.wins or 0),
            "losses": int(row.total or 0) - int(row.wins or 0),
        }
        for row in rows
    ]


@router.get("/by-tag")
async def get_by_tag(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    result = await db.execute(
        select(
            Trade.tag,
            func.sum(Trade.pnl).label("total_pnl"),
            func.count(Trade.id).label("total"),
            func.avg(Trade.pnl_pct).label("avg_pnl_pct"),
        )
        .where(and_(Trade.status == "CLOSED", Trade.tag.isnot(None)))
        .group_by(Trade.tag)
        .order_by(func.sum(Trade.pnl).desc())
    )

    return [
        {
            "tag": row.tag,
            "total_pnl": float(row.total_pnl or 0),
            "total_trades": int(row.total or 0),
            "avg_pnl_pct": float(row.avg_pnl_pct or 0),
        }
        for row in result.all()
    ]
