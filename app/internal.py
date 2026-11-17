from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Organization, Event, Registration
from .internal_security import verify_internal_key


router = APIRouter(
    prefix="/internal",
    tags=["Internal API"],
    dependencies=[Depends(verify_internal_key)]
)


class InternalStats(BaseModel):
    organizations_count: int
    events_count: int
    registrations_count: int


@router.get(
    "/stats",
    response_model=InternalStats,
    summary="Получить внутреннюю статистику",
    description=(
        "Служебный маршрут для внутренних сервисов. "
        "Требует отдельный ключ X-Internal-Key."
    )
)
def get_internal_stats(
    db: Session = Depends(get_db)
):
    organizations_count = db.scalar(
        select(func.count()).select_from(Organization)
    ) or 0

    events_count = db.scalar(
        select(func.count()).select_from(Event)
    ) or 0

    registrations_count = db.scalar(
        select(func.count()).select_from(Registration)
    ) or 0

    return InternalStats(
        organizations_count=organizations_count,
        events_count=events_count,
        registrations_count=registrations_count
    )
