from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints, field_validator, model_validator

from app.models.event import EventStatus
from app.schemas.base import InputSchema, ResponseSchema, normalize_utc

NonEmptyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
EventCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
VenueAddress = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


class EventCreate(InputSchema):
    event_code: EventCode
    name: NonEmptyName
    description: str | None = None
    venue_name: NonEmptyName
    venue_address: VenueAddress | None = None
    category: Category | None = None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    ticket_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    total_seats: int = Field(gt=0, strict=True)
    status: EventStatus = EventStatus.DRAFT

    @field_validator("starts_at", "ends_at")
    @classmethod
    def timestamps_to_utc(cls, value: datetime) -> datetime:
        return normalize_utc(value)

    @model_validator(mode="after")
    def validate_time_order(self) -> "EventCreate":
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be later than starts_at")
        return self


class EventUpdate(InputSchema):
    event_code: EventCode | None = None
    name: NonEmptyName | None = None
    description: str | None = None
    venue_name: NonEmptyName | None = None
    venue_address: VenueAddress | None = None
    category: Category | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    ticket_price: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    total_seats: int | None = Field(default=None, gt=0, strict=True)
    status: EventStatus | None = None

    @field_validator("starts_at", "ends_at")
    @classmethod
    def timestamps_to_utc(cls, value: datetime | None) -> datetime | None:
        return normalize_utc(value) if value is not None else None

    @model_validator(mode="after")
    def validate_partial_update(self) -> "EventUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        nullable_fields = {"description", "venue_address", "category"}
        for field_name in self.model_fields_set - nullable_fields:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")

        if (
            self.starts_at is not None
            and self.ends_at is not None
            and self.ends_at <= self.starts_at
        ):
            raise ValueError("ends_at must be later than starts_at")
        return self


class AddSeatsRequest(InputSchema):
    additional_seats: int = Field(gt=0, strict=True)


class EventResponse(ResponseSchema):
    id: UUID
    event_code: str
    name: str
    description: str | None
    venue_name: str
    venue_address: str | None
    category: str | None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    ticket_price: Decimal
    total_seats: int
    status: EventStatus
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @field_validator("starts_at", "ends_at", "created_at", "updated_at")
    @classmethod
    def timestamps_to_utc(cls, value: datetime) -> datetime:
        return normalize_utc(value)


class EventPublicResponse(EventResponse):
    remaining_seats: int = Field(ge=0)
