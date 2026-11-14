from datetime import date

from sqlalchemy import JSON, UniqueConstraint

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    events: Mapped[list["Event"]] = relationship(
        back_populates="organization"
    )


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    date: Mapped[date] = mapped_column(Date)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id")
    )

    location: Mapped[str | None] = mapped_column(
    String(200),
    nullable=True
    )

    organization: Mapped["Organization"] = relationship(
        back_populates="events"
    )

    registrations: Mapped[list["Registration"]] = relationship(
        back_populates="event"
    )


class Registration(Base):
    __tablename__ = "registrations"

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200))
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id")
    )

    event: Mapped["Event"] = relationship(
        back_populates="registrations"
    )


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    __table_args__ = (
        UniqueConstraint(
            "method",
            "path",
            "key",
            name="uq_idempotency_request"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(200))
    key: Mapped[str] = mapped_column(String(200))

    request_hash: Mapped[str] = mapped_column(String(64))
    response_body: Mapped[dict] = mapped_column(JSON)
    status_code: Mapped[int] = mapped_column()
