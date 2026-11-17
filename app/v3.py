from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Event, Organization, Registration
from .schemas import (
    EventReadV2,
    OrganizationRead,
    RegistrationRead,
)
from .security import verify_api_key


router = APIRouter(
    prefix="/api/v3",
    tags=["Events V3"]
)


class EventPage(BaseModel):
    items: list[EventReadV2]
    total: int
    page: int
    page_size: int
    pages: int


class OrganizationPage(BaseModel):
    items: list[OrganizationRead]
    total: int
    page: int
    page_size: int
    pages: int


class RegistrationPage(BaseModel):
    items: list[RegistrationRead]
    total: int
    page: int
    page_size: int
    pages: int

def apply_include(
    page_data: BaseModel,
    include: str | None,
    item_schema: type[BaseModel]
):
    # Если include не указан, возвращаем полный ответ
    if include is None:
        return page_data

    # Преобразуем строку в набор названий полей
    requested_fields = {
        field.strip()
        for field in include.split(",")
        if field.strip()
    }

    # Получаем список допустимых полей из Pydantic-схемы
    allowed_fields = set(item_schema.model_fields.keys())

    # Проверяем, что клиент указал существующие поля
    invalid_fields = requested_fields - allowed_fields

    if not requested_fields or invalid_fields:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Некорректный параметр include",
                "invalid_fields": sorted(invalid_fields),
                "allowed_fields": sorted(allowed_fields)
            }
        )

    # Преобразуем ответ в обычный словарь
    result = page_data.model_dump(mode="json")

    # Оставляем у каждого объекта только выбранные поля
    result["items"] = [
        {
            key: value
            for key, value in item.items()
            if key in requested_fields
        }
        for item in result["items"]
    ]

    return JSONResponse(content=result)

@router.get(
    "/events",
    response_model=EventPage,
    summary="List events with pagination"
)
def list_events_v3(
    page: int = Query(
        default=1,
        ge=1,
        description="Номер страницы, начиная с 1"
    ),
    page_size: int = Query(
        default=10,
        ge=1,
        le=100,
        description="Количество мероприятий на странице"
    ),
        include: str | None = Query(
        default=None,
        description="Поля через запятую, например: id,title,date"
    ),
    db: Session = Depends(get_db)
):
    total = db.scalar(
        select(func.count()).select_from(Event)
    ) or 0

    offset = (page - 1) * page_size

    events = db.scalars(
        select(Event)
        .order_by(Event.id)
        .offset(offset)
        .limit(page_size)
    ).all()

    result = EventPage(
        items=events,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size)
    )

    return apply_include(result, include, EventReadV2)


@router.get(
    "/organizations",
    response_model=OrganizationPage,
    summary="List organizations with pagination"
)
def list_organizations_v3(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    include: str | None = Query(
        default=None,
        description="Поля через запятую, например: id,name"
    ),
    db: Session = Depends(get_db)
):
    total = db.scalar(
        select(func.count()).select_from(Organization)
    ) or 0

    offset = (page - 1) * page_size

    organizations = db.scalars(
        select(Organization)
        .order_by(Organization.id)
        .offset(offset)
        .limit(page_size)
    ).all()

    result = OrganizationPage(
        items=organizations,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size)
    )

    return apply_include(result, include, OrganizationRead)


@router.get(
    "/registrations",
    response_model=RegistrationPage,
    summary="List registrations with pagination",
    dependencies=[Depends(verify_api_key)]
)
def list_registrations_v3(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    include: str | None = Query(
        default=None,
        description="Поля регистрации через запятую"
    ),
    db: Session = Depends(get_db)
):
    total = db.scalar(
        select(func.count()).select_from(Registration)
    ) or 0

    offset = (page - 1) * page_size

    registrations = db.scalars(
        select(Registration)
        .order_by(Registration.id)
        .offset(offset)
        .limit(page_size)
    ).all()

    result = RegistrationPage(
        items=registrations,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size)
    )

    return apply_include(result, include, RegistrationRead)
