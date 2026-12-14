"""Dashboard statistics endpoint."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.schemas import DashboardStatsResponse, UserPublic
from app.services.dashboard_service import get_dashboard_stats

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
async def dashboard_stats(
    current_user: UserPublic = Depends(get_current_user),
) -> DashboardStatsResponse:
    return await get_dashboard_stats(current_user.id)
