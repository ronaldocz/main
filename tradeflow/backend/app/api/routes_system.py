from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import get_db
from app.utils.auth import get_current_user

router = APIRouter(tags=["system"])

# In-memory engine state (per-process)
_engine_running = False


@router.get("/api/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    # Check DB
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "engine": "running" if _engine_running else "stopped",
    }


@router.post("/api/trading/start")
async def start_trading(_user: str = Depends(get_current_user)) -> Dict[str, Any]:
    global _engine_running
    _engine_running = True
    return {"status": "started"}


@router.post("/api/trading/stop")
async def stop_trading(_user: str = Depends(get_current_user)) -> Dict[str, Any]:
    global _engine_running
    _engine_running = False
    return {"status": "stopped"}


@router.get("/api/trading/status")
async def trading_status(_user: str = Depends(get_current_user)) -> Dict[str, Any]:
    return {"running": _engine_running}


@router.post("/api/auth/login")
async def login(
    username: str,
    password: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    from app.config import settings
    from app.utils.auth import create_access_token

    if username != settings.DASHBOARD_USERNAME or password != settings.DASHBOARD_PASSWORD:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    token = create_access_token({"sub": username})
    return {"access_token": token, "token_type": "bearer"}
