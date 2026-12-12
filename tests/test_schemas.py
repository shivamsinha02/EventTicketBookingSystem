from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import Booking, BookingStatus, Event, EventStatus, User, UserRole
from app.schemas import (
    BookingCreate,
    BookingResponse,
    BookingUpdate,
    EventCreate,
    EventResponse,
    EventUpdate,
    UserCreate,
    UserResponse,
    UserUpdate,
)


def event_payload(**overrides: object) -> dict[str, object]:
    starts_at = datetime(2030, 5, 1, 18, tzinfo=timezone.utc)
    payload: dict[str, object] = {
        "event_code": "SPRING-2030",
        "name": "Spring Concert",
        "description": "Live music",
        "venue_name": "Central Hall",
        "venue_address": None,
        "category": "Music",
        "starts_at": starts_at,
        "ends_at": starts_at + timedelta(hours=2),
        "ticket_price": Decimal("25.50"),
        "total_seats": 100,
    }
    payload.update(overrides)
    return payload


def test_user_create_normalizes_email_and_validates_password() -> None:
    schema = UserCreate(email="  CUSTOMER@EXAMPLE.COM ", password="correct-horse")

    assert schema.email == "customer@example.com"
    assert schema.password.get_secret_value() == "correct-horse"
    assert "correct-horse" not in repr(schema.password)


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("invalid-email", "correct-horse"),
        ("customer@example.com", "short"),
    ],
)
def test_user_create_rejects_invalid_email_or_short_password(
    email: str,
    password: str,
) -> None:
    with pytest.raises(ValidationError):
        UserCreate(email=email, password=password)


def test_user_create_rejects_role_and_password_hash_fields() -> None:
    with pytest.raises(ValidationError):
        UserCreate(
            email="customer@example.com",
            password="correct-horse",
            role=UserRole.ADMIN,
            hashed_password="not-accepted-from-input",
        )


def test_user_update_is_partial_and_rejects_empty_or_null_values() -> None:
    assert UserUpdate(email=" User@Example.com ").email == "user@example.com"
    assert (
        UserUpdate(password="new-password-123").password.get_secret_value()
        == "new-password-123"
    )

    with pytest.raises(ValidationError):
        UserUpdate()
    with pytest.raises(ValidationError):
        UserUpdate(email=None)
    with pytest.raises(ValidationError):
        UserUpdate(role=UserRole.ADMIN)


def test_user_response_serializes_orm_without_password_hash() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    user = User(
        id=uuid4(),
        email="customer@example.com",
        hashed_password="stored-hash",
        role=UserRole.CUSTOMER,
        is_active=True,
        created_at=datetime(2030, 1, 1, tzinfo=offset),
        updated_at=datetime(2030, 1, 1, tzinfo=offset),
    )

    response = UserResponse.model_validate(user)

    assert response.id == user.id
    assert response.email == "customer@example.com"
    assert response.role is UserRole.CUSTOMER
    assert response.created_at == datetime(2029, 12, 31, 18, 30, tzinfo=timezone.utc)
    assert "hashed_password" not in response.model_dump()
    assert "password" not in response.model_dump()


def test_event_create_validates_fields_and_normalizes_aware_times_to_utc() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    schema = EventCreate(
        **event_payload(
            starts_at=datetime(2030, 5, 1, 23, 30, tzinfo=offset),
            ends_at=datetime(2030, 5, 2, 1, 30, tzinfo=offset),
        )
    )

    assert schema.starts_at == datetime(2030, 5, 1, 18, tzinfo=timezone.utc)
    assert schema.ends_at == datetime(2030, 5, 1, 20, tzinfo=timezone.utc)
    assert schema.status is EventStatus.DRAFT
    assert schema.ticket_price == Decimal("25.50")


@pytest.mark.parametrize(
    "overrides",
    [
        {"ticket_price": Decimal("0")},
        {"ticket_price": Decimal("1.234")},
        {"total_seats": 0},
        {"total_seats": 1.5},
        {"venue_name": "   "},
        {"ends_at": datetime(2030, 5, 1, 17, tzinfo=timezone.utc)},
        {"starts_at": datetime(2030, 5, 1, 18)},
    ],
)
def test_event_create_rejects_invalid_values(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        EventCreate(**event_payload(**overrides))


def test_event_update_supports_partial_changes_and_clearable_optional_fields() -> None:
    update = EventUpdate(description=None, total_seats=25)

    assert update.description is None
    assert update.total_seats == 25

    with pytest.raises(ValidationError):
        EventUpdate()
    with pytest.raises(ValidationError):
        EventUpdate(name=None)
    with pytest.raises(ValidationError):
        EventUpdate(total_seats=0)


def test_event_update_checks_time_order_when_both_times_are_present() -> None:
    with pytest.raises(ValidationError):
        EventUpdate(
            starts_at=datetime(2030, 5, 2, tzinfo=timezone.utc),
            ends_at=datetime(2030, 5, 1, tzinfo=timezone.utc),
        )


def test_event_response_serializes_orm_attributes() -> None:
    created_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
    event = Event(
        id=uuid4(),
        created_at=created_at,
        updated_at=created_at,
        **event_payload(status=EventStatus.PUBLISHED),
    )

    response = EventResponse.model_validate(event)

    assert response.id == event.id
    assert response.ticket_price == Decimal("25.50")
    assert response.status is EventStatus.PUBLISHED
    assert response.starts_at.tzinfo == timezone.utc


def test_booking_create_accepts_event_and_positive_integer_ticket_count() -> None:
    schema = BookingCreate(event_id=uuid4(), tickets=2)

    assert schema.tickets == 2
    assert schema.model_fields_set == {"event_id", "tickets"}


@pytest.mark.parametrize("tickets", [0, -1, 1.5, True])
def test_booking_create_rejects_invalid_ticket_counts(tickets: object) -> None:
    with pytest.raises(ValidationError):
        BookingCreate(event_id=uuid4(), tickets=tickets)


def test_booking_create_rejects_client_supplied_owner_and_prices() -> None:
    with pytest.raises(ValidationError):
        BookingCreate(
            event_id=uuid4(),
            tickets=2,
            user_id=uuid4(),
            unit_price=Decimal("1.00"),
            total_price=Decimal("2.00"),
        )


def test_booking_update_only_allows_cancellation() -> None:
    assert BookingUpdate(status=BookingStatus.CANCELLED).status is BookingStatus.CANCELLED

    with pytest.raises(ValidationError):
        BookingUpdate()
    with pytest.raises(ValidationError):
        BookingUpdate(status=BookingStatus.CONFIRMED)
    with pytest.raises(ValidationError):
        BookingUpdate(tickets=3)


def test_booking_response_serializes_orm_price_snapshots() -> None:
    booking = Booking(
        id=uuid4(),
        user_id=uuid4(),
        event_id=uuid4(),
        tickets=2,
        unit_price=Decimal("25.50"),
        total_price=Decimal("51.00"),
        status=BookingStatus.CONFIRMED,
        booked_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
        cancelled_at=None,
    )

    response = BookingResponse.model_validate(booking)

    assert response.id == booking.id
    assert response.tickets == 2
    assert response.unit_price == Decimal("25.50")
    assert response.total_price == Decimal("51.00")
    assert response.status is BookingStatus.CONFIRMED
