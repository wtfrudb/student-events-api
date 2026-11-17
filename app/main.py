from contextlib import asynccontextmanager

from fastapi import Header
from .idempotency import create_idempotent

from .security import verify_api_key

from .rate_limit import rate_limit_middleware

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import select, event as sqlalchemy_event
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from . import models, schemas

from .internal import router as internal_router
from .internal_security import validate_internal_key_configuration


# Включаем проверку внешних ключей SQLite
@sqlalchemy_event.listens_for(engine, "connect")
def enable_foreign_keys(connection, record):
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_internal_key_configuration()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Student Events API",
    description="REST API для управления студенческими мероприятиями",
    version="1.0.0",
    lifespan=lifespan,
)

app.middleware("http")(rate_limit_middleware)

app.include_router(internal_router)

from .v3 import router as v3_router
app.include_router(v3_router)

@app.get("/")
def home():
    return {"message": "API работает!"}


# Вспомогательные функции

def get_object(db, model, object_id):
    obj = db.get(model, object_id)
    if obj is None:
        raise HTTPException(
            status_code=404,
            detail="Объект не найден"
        )
    return obj


def create_object(db, model, data):
    obj = model(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_object(db, obj, data):
    for key, value in data.model_dump().items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


def delete_object(db, obj):
    db.delete(obj)
    db.commit()


def check_exists(db, model, object_id):
    if db.get(model, object_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Связанный объект не найден"
        )


# ORGANIZATIONS


@app.post(
    "/api/v1/organizations",
    response_model=schemas.OrganizationRead,
    status_code=201,
    tags=["Organizations"],
    dependencies=[Depends(verify_api_key)]
)
def create_organization(
    data: schemas.OrganizationCreate,
    idempotency_key: str = Header(
        min_length=1,
        max_length=200
    ),
    db: Session = Depends(get_db)
):
    return create_idempotent(
        db=db,
        model=models.Organization,
        data=data,
        key=idempotency_key,
        path="/api/v1/organizations"
    )


@app.get(
    "/api/v1/organizations",
    response_model=list[schemas.OrganizationRead],
    tags=["Organizations"]
)
def list_organizations(db: Session = Depends(get_db)):
    return db.scalars(
        select(models.Organization)
    ).all()


@app.get(
    "/api/v1/organizations/{organization_id}",
    response_model=schemas.OrganizationRead,
    tags=["Organizations"]
)
def read_organization(
    organization_id: int,
    db: Session = Depends(get_db)
):
    return get_object(db, models.Organization, organization_id)


@app.put(
    "/api/v1/organizations/{organization_id}",
    response_model=schemas.OrganizationRead,
    tags=["Organizations"],
    dependencies=[Depends(verify_api_key)]
)
def update_organization(
    organization_id: int,
    data: schemas.OrganizationCreate,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Organization, organization_id)
    return update_object(db, obj, data)


@app.patch(
    "/api/v1/organizations/{organization_id}",
    response_model=schemas.OrganizationRead,
    tags=["Organizations"],
    dependencies=[Depends(verify_api_key)]
)
def patch_organization(
    organization_id: int,
    data: schemas.OrganizationUpdate,
    db: Session = Depends(get_db)
):
    obj = get_object(
        db,
        models.Organization,
        organization_id
    )

    changes = data.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Название не может быть null"
        )

    for key, value in changes.items():
        setattr(obj, key, value)

    db.commit()
    db.refresh(obj)

    return obj


@app.delete(
    "/api/v1/organizations/{organization_id}",
    status_code=204,
    tags=["Organizations"],
    dependencies=[Depends(verify_api_key)]
)
def delete_organization(
    organization_id: int,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Organization, organization_id)

    has_events = db.scalar(
        select(models.Event.id)
        .where(models.Event.organization_id == organization_id)
        .limit(1)
    )

    if has_events is not None:
        raise HTTPException(
            status_code=409,
            detail="Сначала удалите мероприятия объединения"
        )

    delete_object(db, obj)


# EVENTS


@app.post(
    "/api/v1/events",
    response_model=schemas.EventRead,
    status_code=201,
    tags=["Events"],
    dependencies=[Depends(verify_api_key)]
)
def create_event(
    data: schemas.EventCreate,
    idempotency_key: str = Header(
        min_length=1,
        max_length=200
    ),
    db: Session = Depends(get_db)
):
    check_exists(
        db,
        models.Organization,
        data.organization_id
    )

    return create_idempotent(
        db=db,
        model=models.Event,
        data=data,
        key=idempotency_key,
        path="/api/v1/events"
    )


@app.get(
    "/api/v1/events",
    response_model=list[schemas.EventRead],
    tags=["Events"]
)
def list_events(db: Session = Depends(get_db)):
    return db.scalars(select(models.Event)).all()


@app.get(
    "/api/v1/events/{event_id}",
    response_model=schemas.EventRead,
    tags=["Events"]
)
def read_event(
    event_id: int,
    db: Session = Depends(get_db)
):
    return get_object(db, models.Event, event_id)


@app.put(
    "/api/v1/events/{event_id}",
    response_model=schemas.EventRead,
    tags=["Events"],
    dependencies=[Depends(verify_api_key)]
)
def update_event(
    event_id: int,
    data: schemas.EventReplace,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Event, event_id)
    return update_object(db, obj, data)



@app.patch(
    "/api/v1/events/{event_id}",
    response_model=schemas.EventRead,
    tags=["Events"],
    dependencies=[Depends(verify_api_key)]
)
def patch_event(
    event_id: int,
    data: schemas.EventUpdate,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Event, event_id)

    changes = data.model_dump(exclude_unset=True)

    required_fields = ["title", "date"]

    for field in required_fields:
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле {field} не может быть null"
            )

    for key, value in changes.items():
        setattr(obj, key, value)

    db.commit()
    db.refresh(obj)

    return obj


@app.delete(
    "/api/v1/events/{event_id}",
    status_code=204,
    tags=["Events"],
    dependencies=[Depends(verify_api_key)]
)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Event, event_id)

    has_registrations = db.scalar(
        select(models.Registration.id)
        .where(models.Registration.event_id == event_id)
        .limit(1)
    )

    if has_registrations is not None:
        raise HTTPException(
            status_code=409,
            detail="Сначала удалите регистрации мероприятия"
        )

    delete_object(db, obj)


# REGISTRATIONS


@app.post(
    "/api/v1/registrations",
    response_model=schemas.RegistrationRead,
    status_code=201,
    tags=["Registrations"],
    dependencies=[Depends(verify_api_key)]
)
def create_registration(
    data: schemas.RegistrationCreate,
    idempotency_key: str = Header(
        min_length=1,
        max_length=200
    ),
    db: Session = Depends(get_db)
):
    check_exists(
        db,
        models.Event,
        data.event_id
    )

    return create_idempotent(
        db=db,
        model=models.Registration,
        data=data,
        key=idempotency_key,
        path="/api/v1/registrations"
    )


@app.get(
    "/api/v1/registrations/{registration_id}",
    response_model=schemas.RegistrationRead,
    tags=["Registrations"]
)
def read_registration(
    registration_id: int,
    db: Session = Depends(get_db)
):
    return get_object(db, models.Registration, registration_id)


@app.get(
    "/api/v1/registrations",
    response_model=list[schemas.RegistrationRead],
    tags=["Registrations"],
    summary="Получить список всех регистраций",
    dependencies=[Depends(verify_api_key)]
)
def list_registrations(
    db: Session = Depends(get_db)
):
    return db.scalars(
        select(models.Registration)
        .order_by(models.Registration.id)
    ).all()


@app.put(
    "/api/v1/registrations/{registration_id}",
    response_model=schemas.RegistrationRead,
    tags=["Registrations"],
    dependencies=[Depends(verify_api_key)]
)
def update_registration(
    registration_id: int,
    data: schemas.RegistrationCreate,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Registration, registration_id)
    check_exists(db, models.Event, data.event_id)
    return update_object(db, obj, data)


@app.delete(
    "/api/v1/registrations/{registration_id}",
    status_code=204,
    tags=["Registrations"],
    dependencies=[Depends(verify_api_key)]
)
def delete_registration(
    registration_id: int,
    db: Session = Depends(get_db)
):
    obj = get_object(db, models.Registration, registration_id)
    delete_object(db, obj)


@app.post(
    "/api/v2/events",
    response_model=schemas.EventReadV2,
    status_code=201,
    tags=["Events V2"],
    dependencies=[Depends(verify_api_key)]
)
def create_event_v2(
    data: schemas.EventCreateV2,
    idempotency_key: str = Header(
        min_length=1,
        max_length=200
    ),
    db: Session = Depends(get_db)
):
    check_exists(
        db,
        models.Organization,
        data.organization_id
    )

    return create_idempotent(
        db=db,
        model=models.Event,
        data=data,
        key=idempotency_key,
        path="/api/v2/events"
    )


@app.get(
    "/api/v2/events",
    response_model=list[schemas.EventReadV2],
    tags=["Events V2"]
)
def list_events_v2(
    db: Session = Depends(get_db)
):
    return db.scalars(
        select(models.Event)
    ).all()


@app.get(
    "/api/v2/events/{event_id}",
    response_model=schemas.EventReadV2,
    tags=["Events V2"]
)
def get_event_v2(
    event_id: int,
    db: Session = Depends(get_db)
):
    return get_object(
        db,
        models.Event,
        event_id
    )


@app.put(
    "/api/v2/events/{event_id}",
    response_model=schemas.EventReadV2,
    tags=["Events V2"],
    dependencies=[Depends(verify_api_key)]
)
def update_event_v2(
    event_id: int,
    data: schemas.EventReplaceV2,
    db: Session = Depends(get_db)
):
    obj = get_object(
        db,
        models.Event,
        event_id
    )

    return update_object(
        db,
        obj,
        data
    )


@app.patch(
    "/api/v2/events/{event_id}",
    response_model=schemas.EventReadV2,
    tags=["Events V2"],
    dependencies=[Depends(verify_api_key)]
)
def patch_event_v2(
    event_id: int,
    data: schemas.EventUpdateV2,
    db: Session = Depends(get_db)
):
    obj = get_object(
        db,
        models.Event,
        event_id
    )

    changes = data.model_dump(exclude_unset=True)

    required_fields = ["title", "date"]

    for field in required_fields:
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле {field} не может быть null"
            )

    for key, value in changes.items():
        setattr(obj, key, value)

    db.commit()
    db.refresh(obj)

    return obj


@app.delete(
    "/api/v2/events/{event_id}",
    status_code=204,
    tags=["Events V2"],
    dependencies=[Depends(verify_api_key)]
)
def delete_event_v2(
    event_id: int,
    db: Session = Depends(get_db)
):
    obj = get_object(
        db,
        models.Event,
        event_id
    )

    registration = db.scalar(
        select(models.Registration).where(
            models.Registration.event_id == event_id
        )
    )

    if registration is not None:
        raise HTTPException(
            status_code=409,
            detail="Сначала удалите регистрации мероприятия"
        )

    delete_object(db, obj)
