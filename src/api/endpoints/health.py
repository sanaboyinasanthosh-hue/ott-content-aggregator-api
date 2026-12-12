from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.schemas.common import DatabaseHealthResponse, HealthResponse

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get("/", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        message="OTT API is working",
    )


@router.get("/database", response_model=DatabaseHealthResponse)
async def database_check(
    db: AsyncSession = Depends(get_db),
) -> DatabaseHealthResponse:
    try:
        await db.execute(text("SELECT 1"))
        return DatabaseHealthResponse(
            status="connected",
            database="PostgreSQL",
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        ) from error
