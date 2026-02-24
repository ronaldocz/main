from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UserSettings, get_db
from app.schemas.settings import UserSettingsSchema, UserSettingsUpdate
from app.utils.auth import get_current_user
from app.utils.encryption import decrypt, encrypt

router = APIRouter(prefix="/api/settings", tags=["settings"])


async def _get_or_create_settings(db: AsyncSession) -> UserSettings:
    result = await db.execute(select(UserSettings).limit(1))
    row = result.scalar_one_or_none()
    if not row:
        row = UserSettings()
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return row


@router.get("", response_model=UserSettingsSchema)
async def get_settings(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    return await _get_or_create_settings(db)


@router.put("", response_model=UserSettingsSchema)
async def update_settings(
    payload: UserSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
):
    row = await _get_or_create_settings(db)
    data = payload.model_dump(exclude_none=True)

    # Encrypt API credentials before storing
    if "bybit_api_key" in data:
        data["bybit_api_key"] = encrypt(data["bybit_api_key"])
    if "bybit_api_secret" in data:
        data["bybit_api_secret"] = encrypt(data["bybit_api_secret"])

    for key, val in data.items():
        setattr(row, key, val)

    await db.commit()
    await db.refresh(row)
    return row


@router.post("/test-bybit")
async def test_bybit_connection(
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    from app.services.bybit_executor import BybitExecutor

    row = await _get_or_create_settings(db)
    api_key = decrypt(row.bybit_api_key) if row.bybit_api_key else None
    api_secret = decrypt(row.bybit_api_secret) if row.bybit_api_secret else None

    if not api_key or not api_secret:
        raise HTTPException(status_code=400, detail="Bybit API credentials not configured")

    executor = BybitExecutor(api_key=api_key, api_secret=api_secret)
    ok = await executor.test_connection()
    return {"success": ok, "testnet": row.bybit_testnet}


@router.post("/test-telegram")
async def test_telegram_connection(
    _user: str = Depends(get_current_user),
) -> Dict[str, Any]:
    from app.config import settings

    configured = bool(
        settings.TELEGRAM_API_ID
        and settings.TELEGRAM_API_HASH
        and settings.TELEGRAM_PHONE
    )
    return {"configured": configured, "channel_id": settings.TELEGRAM_CHANNEL_ID}
