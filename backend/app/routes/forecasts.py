from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.auth.dependencies import verify_workspace_access
from app.services.forecast_service import ForecastService

router = APIRouter(prefix="/workspaces/{wid}/forecast", tags=["forecast"])


@router.get("")
async def get_forecast(
    wid: str,
    days: int = Query(30, ge=7, le=90),
    ctx: dict = Depends(verify_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    return await ForecastService.get_or_generate_forecast(db, wid, days)


@router.post("/generate")
async def generate_forecast(
    wid: str,
    days: int = Query(30, ge=7, le=90),
    ctx: dict = Depends(verify_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    return await ForecastService.get_or_generate_forecast(db, wid, days)

