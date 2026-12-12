from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator

from app.models.booking import BookingStatus
from app.schemas.base import InputSchema, ResponseSchema, normalize_utc


class BookingCreate(InputSchema):
    event_id: UUID
    tickets: int = Field(gt=0, strict=True)


class EventBookingCreate(InputSchema):
    tickets: int = Field(gt=0, strict=True)


class BookingUpdate(InputSchema):
    status: BookingStatus

    @field_validator("status")
    @classmethod
    def only_cancellation_is_supported(cls, value: BookingStatus) -> BookingStatus:
        if value is not BookingStatus.CANCELLED:
            raise ValueError("Booking updates may only cancel a booking")
        return value


class BookingResponse(ResponseSchema):
    id: UUID
    user_id: UUID
    event_id: UUID
    tickets: int
    unit_price: Decimal
    total_price: Decimal
    status: BookingStatus
    booked_at: AwareDatetime
    cancelled_at: AwareDatetime | None

    @field_validator("booked_at", "cancelled_at")
    @classmethod
    def timestamps_to_utc(cls, value: datetime | None) -> datetime | None:
        return normalize_utc(value) if value is not None else None
