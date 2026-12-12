from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, inspect
from sqlalchemy.exc import IntegrityError

from app.db.session import engine
from app.models import Booking, BookingStatus, Event, EventStatus, User, UserRole


@pytest.fixture
def postgres_connection() -> Iterator[Connection]:
    connection = engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def insert_user(connection: Connection) -> UUID:
    user_id = uuid4()
    connection.execute(
        User.__table__.insert().values(
            id=user_id,
            email=f"{user_id.hex}@example.test",
            hashed_password="database-test-hash",
            role=UserRole.CUSTOMER.value,
            is_active=True,
        )
    )
    return user_id


def insert_event(
    connection: Connection,
    *,
    event_code: str | None = None,
    ticket_price: Decimal = Decimal("12.50"),
    total_seats: int = 4,
) -> UUID:
    event_id = uuid4()
    starts_at = datetime.now(timezone.utc) + timedelta(days=1)
    connection.execute(
        Event.__table__.insert().values(
            id=event_id,
            event_code=event_code or f"EVT-{event_id.hex}",
            name="Schema constraint event",
            venue_name="Test venue",
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=2),
            ticket_price=ticket_price,
            total_seats=total_seats,
            status=EventStatus.DRAFT.value,
        )
    )
    return event_id


def test_migration_created_tables_indexes_and_constraints() -> None:
    inspector = inspect(engine)

    assert {"users", "events", "bookings", "alembic_version"} <= set(
        inspector.get_table_names()
    )
    assert any(
        index["unique"] and index["column_names"] == ["email"]
        for index in inspector.get_indexes("users")
    )
    assert any(
        index["unique"] and index["column_names"] == ["event_code"]
        for index in inspector.get_indexes("events")
    )

    event_checks = {
        constraint["name"]
        for constraint in inspector.get_check_constraints("events")
    }
    booking_checks = {
        constraint["name"]
        for constraint in inspector.get_check_constraints("bookings")
    }
    assert {
        "ck_events_ticket_price_positive",
        "ck_events_total_seats_positive",
        "ck_events_ends_after_start",
        "ck_events_event_status",
    } <= event_checks
    assert {
        "ck_bookings_tickets_positive",
        "ck_bookings_unit_price_positive",
        "ck_bookings_total_matches_tickets",
        "ck_bookings_cancellation_timestamp_consistent",
        "ck_bookings_booking_status",
    } <= booking_checks
    user_checks = {
        constraint["name"]
        for constraint in inspector.get_check_constraints("users")
    }
    assert {"ck_users_email_normalized", "ck_users_user_role"} <= user_checks

    foreign_keys = inspector.get_foreign_keys("bookings")
    assert {foreign_key["options"].get("ondelete") for foreign_key in foreign_keys} == {
        "RESTRICT"
    }


@pytest.mark.parametrize(
    ("ticket_price", "total_seats"),
    [(Decimal("0.00"), 4), (Decimal("12.50"), 0)],
)
def test_postgresql_rejects_nonpositive_event_price_or_capacity(
    postgres_connection: Connection,
    ticket_price: Decimal,
    total_seats: int,
) -> None:
    with pytest.raises(IntegrityError):
        insert_event(
            postgres_connection,
            ticket_price=ticket_price,
            total_seats=total_seats,
        )


def test_postgresql_rejects_nonpositive_booking_ticket_count(
    postgres_connection: Connection,
) -> None:
    user_id = insert_user(postgres_connection)
    event_id = insert_event(postgres_connection)

    with pytest.raises(IntegrityError):
        postgres_connection.execute(
            Booking.__table__.insert().values(
                id=uuid4(),
                user_id=user_id,
                event_id=event_id,
                tickets=0,
                unit_price=Decimal("12.50"),
                total_price=Decimal("0.00"),
                status=BookingStatus.CONFIRMED.value,
            )
        )


def test_postgresql_rejects_duplicate_event_codes(postgres_connection: Connection) -> None:
    insert_event(postgres_connection, event_code="DUPLICATE-EVENT-CODE")
    starts_at = datetime.now(timezone.utc) + timedelta(days=2)

    with pytest.raises(IntegrityError):
        postgres_connection.execute(
            Event.__table__.insert().values(
                id=uuid4(),
                event_code="DUPLICATE-EVENT-CODE",
                name="Duplicate event code",
                venue_name="Test venue",
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=2),
                ticket_price=Decimal("12.50"),
                total_seats=4,
                status=EventStatus.DRAFT.value,
            )
        )


def test_postgresql_rejects_un_normalized_email(postgres_connection: Connection) -> None:
    with pytest.raises(IntegrityError):
        postgres_connection.execute(
            User.__table__.insert().values(
                id=uuid4(),
                email="NotNormalized@example.test",
                hashed_password="database-test-hash",
                role=UserRole.CUSTOMER.value,
                is_active=True,
            )
        )


@pytest.mark.parametrize("parent_table", ["users", "events"])
def test_postgresql_restricts_deleting_booking_parents(
    postgres_connection: Connection,
    parent_table: str,
) -> None:
    user_id = insert_user(postgres_connection)
    event_id = insert_event(postgres_connection)
    postgres_connection.execute(
        Booking.__table__.insert().values(
            id=uuid4(),
            user_id=user_id,
            event_id=event_id,
            tickets=1,
            unit_price=Decimal("12.50"),
            total_price=Decimal("12.50"),
            status=BookingStatus.CONFIRMED.value,
        )
    )

    table = User.__table__ if parent_table == "users" else Event.__table__
    row_id = user_id if parent_table == "users" else event_id
    with pytest.raises(IntegrityError):
        postgres_connection.execute(table.delete().where(table.c.id == row_id))
