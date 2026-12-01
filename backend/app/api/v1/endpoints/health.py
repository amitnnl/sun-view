"""Health check endpoint verifying database connectivity."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.common import SuccessResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=SuccessResponse[dict])
async def health_check(db: AsyncSession = Depends(get_db)) -> SuccessResponse[dict]:
    await db.execute(text("SELECT 1"))
    return SuccessResponse(data={"status": "healthy", "database": "connected"})
