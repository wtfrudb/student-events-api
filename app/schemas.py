from datetime import date as Date
from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class OrganizationRead(OrganizationCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    date: Date
    organization_id: int = Field(gt=0)


class EventRead(EventCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class RegistrationCreate(BaseModel):
    participant_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=200)
    event_id: int = Field(gt=0)


class RegistrationRead(RegistrationCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )
    description: str | None = Field(
        default=None,
        max_length=500
    )


class EventUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    date: Date | None = None


# Полное обновление — PUT
class EventReplace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    date: Date


# API V2 — МЕРОПРИЯТИЯ

class EventCreateV2(EventCreate):
    location: str | None = Field(
        default=None,
        max_length=200
    )


class EventReadV2(EventCreateV2):
    id: int

    model_config = ConfigDict(from_attributes=True)


class EventReplaceV2(EventReplace):
    location: str | None = Field(
        default=None,
        max_length=200
    )


class EventUpdateV2(EventUpdate):
    location: str | None = Field(
        default=None,
        max_length=200
    )
