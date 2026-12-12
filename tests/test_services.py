from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from pwdlib import PasswordHash
from sqlalchemy import Connection, delete, func, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, engine
from app.models import Booking, BookingStatus, Event, EventStatus, User
from app.schemas import BookingCreate, EventCreate, EventUpdate, UserCreate, UserUpdate
from app.services import (
    BookingService,
    ConflictError,
    EventService,
    NotFoundError,
    PermissionDeniedError,
    UserService,
)


@pytest.fixture
def db_session() -> Iterator[Session]:
    connection: Connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def new_user_input(email: str | None = None) -> UserCreate:
    return UserCreate(
        email=email or f"{uuid4().hex}@example.com",
        password="a-correct-and-long-password",
    )


def new_event_input(
    *,
    event_code: str | None = None,
    seats: int = 5,
    status: EventStatus = EventStatus.PUBLISHED,
    starts_at: datetime | None = None,
) -> EventCreate:
    start = starts_at or datetime.now(timezone.utc) + timedelta(days=2)
    return EventCreate(
        event_code=event_code or f"EVT-{uuid4().hex}",
        name="Service test event",
        description=None,
        venue_name="Service test venue",
        starts_at=start,
        ends_at=start + timedelta(hours=2),
        ticket_price=Decimal("17.25"),
        total_seats=seats,
        status=status,
    )


def test_user_service_creates_hashed_user_and_supports_read_update(
    db_session: Session,
) -> None:
    service = UserService()
    user = service.create_user(db_session, new_user_input("  MEMBER@EXAMPLE.COM "))

    assert user.email == "member@example.com"
    assert user.hashed_password != "a-correct-and-long-password"
    assert PasswordHash.recommended().verify(
        "a-correct-and-long-password", user.hashed_password
    )
    assert service.get_user(db_session, user.id).id == user.id

    updated = service.update_user(
        db_session,
        user.id,
        UserUpdate(email="  UPDATED@EXAMPLE.COM ", password="another-long-password"),
    )
    assert updated.email == "updated@example.com"
    assert PasswordHash.recommended().verify(
        "another-long-password", updated.hashed_password
    )
    assert [item.id for item in service.list_users(db_session)] == [user.id]


def test_user_service_handles_a_session_with_an_active_read_transaction(
    db_session: Session,
) -> None:
    db_session.execute(select(User.id)).all()

    user = UserService().create_user(db_session, new_user_input())

    assert user.id is not None
    assert db_session.get(User, user.id) is not None


def test_user_service_maps_duplicate_email_to_conflict(db_session: Session) -> None:
    service = UserService()
    service.create_user(db_session, new_user_input("duplicate@example.com"))

    with pytest.raises(ConflictError):
        service.create_user(db_session, new_user_input("DUPLICATE@example.com"))


def test_user_service_reports_missing_user(db_session: Session) -> None:
    with pytest.raises(NotFoundError):
        UserService().get_user(db_session, uuid4())


def test_event_service_crud_and_default_start_time_order(db_session: Session) -> None:
    service = EventService()
    later_start = datetime.now(timezone.utc) + timedelta(days=4)
    earlier = service.create_event(
        db_session, new_event_input(event_code="EVT-EARLIER")
    )
    later = service.create_event(
        db_session,
        new_event_input(event_code="EVT-LATER", starts_at=later_start),
    )

    assert service.get_event(db_session, earlier.id).id == earlier.id
    assert [event.id for event in service.list_events(db_session)] == [
        earlier.id,
        later.id,
    ]

    updated = service.update_event(
        db_session,
        earlier.id,
        EventUpdate(name="Updated name", description=None),
    )
    assert updated.name == "Updated name"
    assert service.get_remaining_seats(db_session, earlier.id) == earlier.total_seats

    assert service.delete_event(db_session, earlier.id) is None
    with pytest.raises(NotFoundError):
        service.get_event(db_session, earlier.id)


def test_event_service_rejects_duplicate_event_code(db_session: Session) -> None:
    service = EventService()
    service.create_event(db_session, new_event_input(event_code="EVT-DUPLICATE"))

    with pytest.raises(ConflictError):
        service.create_event(db_session, new_event_input(event_code="EVT-DUPLICATE"))


def test_event_service_prevents_capacity_below_confirmed_tickets(
    db_session: Session,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(seats=3, event_code="EVT-CAPACITY")
    )
    BookingService().create_booking(
        db_session, user_id=user.id, booking_data=BookingCreate(event_id=event.id, tickets=3)
    )

    event_id = event.id
    with pytest.raises(ConflictError):
        EventService().update_event(
            db_session, event_id, EventUpdate(total_seats=2)
        )
    assert EventService().get_event(db_session, event_id).total_seats == 3


def test_event_service_cannot_delete_event_with_booking_history(
    db_session: Session,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(event_code="EVT-HISTORY")
    )
    booking = BookingService().create_booking(
        db_session, user_id=user.id, booking_data=BookingCreate(event_id=event.id, tickets=1)
    )
    BookingService().cancel_booking(db_session, booking.id, user_id=user.id)

    with pytest.raises(ConflictError):
        EventService().delete_event(db_session, event.id)


def test_booking_service_snapshots_price_and_rejects_overbooking(
    db_session: Session,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(seats=2, event_code="EVT-BOOK")
    )
    service = BookingService()

    booking = service.create_booking(
        db_session,
        user_id=user.id,
        booking_data=BookingCreate(event_id=event.id, tickets=2),
    )
    assert booking.status is BookingStatus.CONFIRMED
    assert booking.unit_price == Decimal("17.25")
    assert booking.total_price == Decimal("34.50")
    assert EventService().get_remaining_seats(db_session, event.id) == 0

    with pytest.raises(ConflictError):
        service.create_booking(
            db_session,
            user_id=user.id,
            booking_data=BookingCreate(event_id=event.id, tickets=1),
        )


@pytest.mark.parametrize(
    "event_status",
    [EventStatus.DRAFT],
)
def test_booking_service_rejects_unpublished_events(
    db_session: Session,
    event_status: EventStatus,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(status=event_status, event_code="EVT-DRAFT")
    )

    with pytest.raises(ConflictError):
        BookingService().create_booking(
            db_session,
            user_id=user.id,
            booking_data=BookingCreate(event_id=event.id, tickets=1),
        )


def test_booking_service_rejects_past_events(db_session: Session) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session,
        new_event_input(
            event_code="EVT-PAST",
            starts_at=datetime.now(timezone.utc) - timedelta(days=1),
        ),
    )

    with pytest.raises(ConflictError):
        BookingService().create_booking(
            db_session,
            user_id=user.id,
            booking_data=BookingCreate(event_id=event.id, tickets=1),
        )


def test_booking_cancellation_is_owner_only_and_restores_seats_once(
    db_session: Session,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    other_user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(seats=4, event_code="EVT-CANCEL")
    )
    service = BookingService()
    booking = service.create_booking(
        db_session,
        user_id=user.id,
        booking_data=BookingCreate(event_id=event.id, tickets=2),
    )
    booking_id = booking.id
    event_id = event.id

    with pytest.raises(PermissionDeniedError):
        service.cancel_booking(db_session, booking_id, user_id=other_user.id)
    assert EventService().get_remaining_seats(db_session, event_id) == 2

    cancelled = service.cancel_booking(db_session, booking_id, user_id=user.id)
    assert cancelled.status is BookingStatus.CANCELLED
    assert cancelled.cancelled_at is not None
    assert EventService().get_remaining_seats(db_session, event_id) == 4

    with pytest.raises(ConflictError):
        service.cancel_booking(db_session, booking_id, user_id=user.id)
    assert EventService().get_remaining_seats(db_session, event_id) == 4


def test_booking_cancellation_is_rejected_after_event_start(
    db_session: Session,
) -> None:
    user = UserService().create_user(db_session, new_user_input())
    event = EventService().create_event(
        db_session, new_event_input(event_code="EVT-CANCEL-PAST")
    )
    booking = BookingService().create_booking(
        db_session,
        user_id=user.id,
        booking_data=BookingCreate(event_id=event.id, tickets=1),
    )
    booking_id = booking.id
    db_session.execute(
        Event.__table__.update()
        .where(Event.id == event.id)
        .values(starts_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    )
    db_session.commit()

    with pytest.raises(ConflictError):
        BookingService().cancel_booking(db_session, booking_id, user_id=user.id)


def test_booking_service_reports_missing_booking(db_session: Session) -> None:
    with pytest.raises(NotFoundError):
        BookingService().cancel_booking(db_session, uuid4(), user_id=uuid4())


def test_concurrent_bookings_cannot_oversell_postgresql() -> None:
    user_id = uuid4()
    event_id = uuid4()
    email = f"{uuid4().hex}@example.test"
    event_code = f"EVT-RACE-{uuid4().hex}"
    starts_at = datetime.now(timezone.utc) + timedelta(days=3)

    with SessionLocal.begin() as session:
        session.add(
            User(
                id=user_id,
                email=email,
                hashed_password="database-test-hash",
            )
        )
        session.add(
            Event(
                id=event_id,
                event_code=event_code,
                name="Concurrent booking event",
                venue_name="Concurrency venue",
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=2),
                ticket_price=Decimal("10.00"),
                total_seats=1,
                status=EventStatus.PUBLISHED,
            )
        )

    barrier = Barrier(2)

    def book_one_seat() -> str:
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                BookingService().create_booking(
                    session,
                    user_id=user_id,
                    booking_data=BookingCreate(event_id=event_id, tickets=1),
                )
            except ConflictError:
                return "sold_out"
            return "booked"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _: book_one_seat(), range(2)))

        assert sorted(outcomes) == ["booked", "sold_out"]
        with SessionLocal() as session:
            confirmed_tickets = session.scalar(
                select(func.sum(Booking.tickets)).where(
                    Booking.event_id == event_id,
                    Booking.status == BookingStatus.CONFIRMED,
                )
            )
        assert confirmed_tickets == 1
    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(Booking).where(Booking.event_id == event_id))
            session.execute(delete(Event).where(Event.id == event_id))
            session.execute(delete(User).where(User.id == user_id))


def test_concurrent_cancellations_restore_seats_only_once_postgresql() -> None:
    user_id = uuid4()
    event_id = uuid4()
    starts_at = datetime.now(timezone.utc) + timedelta(days=3)

    with SessionLocal.begin() as session:
        session.add(
            User(
                id=user_id,
                email=f"{uuid4().hex}@example.test",
                hashed_password="database-test-hash",
            )
        )
        session.add(
            Event(
                id=event_id,
                event_code=f"EVT-CANCEL-RACE-{uuid4().hex}",
                name="Concurrent cancellation event",
                venue_name="Concurrency venue",
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=2),
                ticket_price=Decimal("10.00"),
                total_seats=2,
                status=EventStatus.PUBLISHED,
            )
        )
    with SessionLocal() as session:
        booking = BookingService().create_booking(
            session,
            user_id=user_id,
            booking_data=BookingCreate(event_id=event_id, tickets=2),
        )
        booking_id = booking.id

    barrier = Barrier(2)

    def cancel_booking() -> str:
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                BookingService().cancel_booking(
                    session, booking_id, user_id=user_id
                )
            except ConflictError:
                return "already_cancelled"
            return "cancelled"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _: cancel_booking(), range(2)))

        assert sorted(outcomes) == ["already_cancelled", "cancelled"]
        with SessionLocal() as session:
            booking = session.get(Booking, booking_id)
            confirmed_tickets = session.scalar(
                select(func.sum(Booking.tickets)).where(
                    Booking.event_id == event_id,
                    Booking.status == BookingStatus.CONFIRMED,
                )
            )
            remaining_seats = EventService().get_remaining_seats(session, event_id)
        assert booking is not None
        assert booking.status is BookingStatus.CANCELLED
        assert confirmed_tickets is None
        assert remaining_seats == 2
    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(Booking).where(Booking.event_id == event_id))
            session.execute(delete(Event).where(Event.id == event_id))
            session.execute(delete(User).where(User.id == user_id))


def test_concurrent_capacity_update_and_booking_preserve_capacity_postgresql() -> None:
    user_id = uuid4()
    event_id = uuid4()
    starts_at = datetime.now(timezone.utc) + timedelta(days=3)

    with SessionLocal.begin() as session:
        session.add(
            User(
                id=user_id,
                email=f"{uuid4().hex}@example.test",
                hashed_password="database-test-hash",
            )
        )
        session.add(
            Event(
                id=event_id,
                event_code=f"EVT-CAPACITY-RACE-{uuid4().hex}",
                name="Concurrent capacity event",
                venue_name="Concurrency venue",
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=2),
                ticket_price=Decimal("10.00"),
                total_seats=2,
                status=EventStatus.PUBLISHED,
            )
        )

    barrier = Barrier(2)

    def book_two_tickets() -> str:
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                BookingService().create_booking(
                    session,
                    user_id=user_id,
                    booking_data=BookingCreate(event_id=event_id, tickets=2),
                )
            except ConflictError:
                return "booking_rejected"
            return "booked"

    def reduce_capacity() -> str:
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                EventService().update_event(
                    session, event_id, EventUpdate(total_seats=1)
                )
            except ConflictError:
                return "capacity_rejected"
            return "capacity_reduced"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            booking_future = executor.submit(book_two_tickets)
            capacity_future = executor.submit(reduce_capacity)
            outcomes = sorted([booking_future.result(), capacity_future.result()])

        assert outcomes in (
            ["booked", "capacity_rejected"],
            ["booking_rejected", "capacity_reduced"],
        )
        with SessionLocal() as session:
            event = session.get(Event, event_id)
            confirmed_tickets = session.scalar(
                select(func.coalesce(func.sum(Booking.tickets), 0)).where(
                    Booking.event_id == event_id,
                    Booking.status == BookingStatus.CONFIRMED,
                )
            )
        assert event is not None
        assert confirmed_tickets <= event.total_seats
    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(Booking).where(Booking.event_id == event_id))
            session.execute(delete(Event).where(Event.id == event_id))
            session.execute(delete(User).where(User.id == user_id))
