from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric
import pytest

from app.db.base import Base
from app.models import Booking, BookingStatus, Event, EventStatus, User, UserRole


def test_all_models_are_registered_with_the_declarative_base() -> None:
    assert set(Base.metadata.tables) == {"users", "events", "bookings"}


def test_user_model_has_normalized_unique_email_and_secure_password_field() -> None:
    table = User.__table__

    assert "hashed_password" in table.c
    assert "password" not in table.c
    assert table.c.email.unique is True
    assert table.c.email.index is True
    assert any(
        isinstance(constraint, CheckConstraint)
        and "lower(email)" in str(constraint.sqltext)
        for constraint in table.constraints
    )
    assert {role.value for role in UserRole} == {"CUSTOMER", "ADMIN"}


def test_user_normalizes_email_when_assigned() -> None:
    user = User(email="  CUSTOMER@EXAMPLE.COM ", hashed_password="stored-hash")

    assert user.email == "customer@example.com"


def test_event_model_has_required_fields_types_and_constraints() -> None:
    table = Event.__table__

    assert {
        "event_code",
        "venue_name",
        "venue_address",
        "ticket_price",
        "total_seats",
    } <= set(table.c.keys())
    assert table.c.event_code.unique is True
    assert table.c.event_code.index is True
    assert table.c.description.nullable is True
    assert table.c.venue_name.nullable is False
    assert isinstance(table.c.starts_at.type, DateTime)
    assert table.c.starts_at.type.timezone is True
    assert isinstance(table.c.ends_at.type, DateTime)
    assert table.c.ends_at.type.timezone is True
    assert isinstance(table.c.ticket_price.type, Numeric)
    assert table.c.ticket_price.type.precision == 10
    assert table.c.ticket_price.type.scale == 2
    assert {status.value for status in EventStatus} == {"DRAFT", "PUBLISHED"}
    assert {
        str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    } >= {"ticket_price > 0", "total_seats > 0", "ends_at > starts_at"}


def test_booking_model_has_price_snapshots_and_restrictive_foreign_keys() -> None:
    table = Booking.__table__

    assert isinstance(table.c.unit_price.type, Numeric)
    assert isinstance(table.c.total_price.type, Numeric)
    assert table.c.unit_price.type.precision == 10
    assert table.c.total_price.type.scale == 2
    assert table.c.tickets.type.python_type is int
    assert isinstance(table.c.booked_at.type, DateTime)
    assert table.c.booked_at.type.timezone is True
    assert table.c.cancelled_at.nullable is True
    assert {status.value for status in BookingStatus} == {"CONFIRMED", "CANCELLED"}
    assert {
        (foreign_key.column.table.name, foreign_key.ondelete)
        for foreign_key in table.foreign_keys
    } == {("users", "RESTRICT"), ("events", "RESTRICT")}
    assert {
        str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    } >= {
        "tickets > 0",
        "unit_price > 0",
        "total_price = unit_price * tickets",
    }


def test_relationships_are_bidirectional() -> None:
    assert Booking.user.property.back_populates == "bookings"
    assert Booking.event.property.back_populates == "bookings"
    assert User.bookings.property.back_populates == "user"
    assert Event.bookings.property.back_populates == "event"


def test_price_type_accepts_exact_decimal_values() -> None:
    event_price = Event.__table__.c.ticket_price.type
    booking_price = Booking.__table__.c.unit_price.type

    assert event_price.python_type is Decimal
    assert booking_price.python_type is Decimal
    assert DateTime(timezone=True).timezone is True


def test_event_timestamps_are_normalized_to_utc() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    event = Event(
        starts_at=datetime(2030, 1, 1, 12, tzinfo=offset),
        ends_at=datetime(2030, 1, 1, 14, tzinfo=offset),
    )

    assert event.starts_at == datetime(2030, 1, 1, 6, 30, tzinfo=timezone.utc)
    assert event.ends_at == datetime(2030, 1, 1, 8, 30, tzinfo=timezone.utc)


def test_event_rejects_naive_timestamps() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        Event(starts_at=datetime(2030, 1, 1, 12))
