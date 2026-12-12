from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models import (
    Booking,
    BookingStatus,
    Event,
    EventStatus,
    User,
    UserRole,
)
from app.schemas import EventCreate
from app.services.event import EventService


@pytest.fixture
def booking_client() -> Iterator[tuple[TestClient, Session]]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    def override_get_db() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, session
    finally:
        app.dependency_overrides.clear()
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def create_identity(
    session: Session, role: UserRole = UserRole.CUSTOMER
) -> tuple[User, dict[str, str]]:
    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-only-hash",
        role=role,
    )
    session.add(user)
    session.flush()
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    return user, headers


def create_event(
    session: Session,
    *,
    status: EventStatus = EventStatus.PUBLISHED,
    total_seats: int = 5,
    starts_at: datetime | None = None,
) -> Event:
    event_start = starts_at or datetime.now(timezone.utc) + timedelta(days=5)
    event_data = EventCreate(
        event_code=f"EVT-{uuid4().hex}",
        name="Booking API event",
        description=None,
        venue_name="Booking venue",
        starts_at=event_start,
        ends_at=event_start + timedelta(hours=2),
        ticket_price=Decimal("12.50"),
        total_seats=total_seats,
        status=status,
    )
    return EventService().create_event(session, event_data)


def test_customer_can_book_and_total_is_snapshotted_from_event_price(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session, total_seats=4)

    response = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 3},
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["event_id"] == str(event.id)
    assert body["tickets"] == 3
    assert body["unit_price"] == "12.50"
    assert body["total_price"] == "37.50"
    assert body["status"] == BookingStatus.CONFIRMED.value
    assert "user_id" in body


def test_assessment_booking_routes_book_list_my_bookings_and_cancel(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session, total_seats=4)

    invalid_booking = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 0},
        headers=headers,
    )
    booking = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 2},
        headers=headers,
    )
    assert booking.status_code == 201
    booking_id = booking.json()["id"]
    stored_event = session.get(Event, event.id)
    assert stored_event is not None
    stored_event.ticket_price = Decimal("20.00")
    session.flush()
    own_bookings = client.get("/api/bookings/me", headers=headers)
    cancellation = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=headers,
    )
    event_after_cancellation = client.get(
        f"/api/events/{event.id}",
        headers=headers,
    )

    assert booking.json()["unit_price"] == "12.50"
    assert booking.json()["total_price"] == "25.00"
    assert invalid_booking.status_code == 422
    assert own_bookings.status_code == 200
    assert [item["id"] for item in own_bookings.json()] == [booking_id]
    assert own_bookings.json()[0]["unit_price"] == "12.50"
    assert own_bookings.json()[0]["total_price"] == "25.00"
    assert cancellation.status_code == 200
    assert cancellation.json()["status"] == BookingStatus.CANCELLED.value
    assert event_after_cancellation.json()["remaining_seats"] == 4


def test_assessment_cancel_route_enforces_owner_and_single_cancellation(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, owner_headers = create_identity(session)
    _, other_headers = create_identity(session)
    _, admin_headers = create_identity(session, UserRole.ADMIN)
    event = create_event(session)
    booking = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 1},
        headers=owner_headers,
    )
    assert booking.status_code == 201
    booking_id = booking.json()["id"]

    other_cancel = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=other_headers,
    )
    admin_cancel = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=admin_headers,
    )
    owner_cancel = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=owner_headers,
    )
    repeated_cancel = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=owner_headers,
    )
    admin_book = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 1},
        headers=admin_headers,
    )

    assert other_cancel.status_code == 403
    assert admin_cancel.status_code == 403
    assert owner_cancel.status_code == 200
    assert repeated_cancel.status_code == 409
    assert admin_book.status_code == 403


def test_assessment_cancel_route_rejects_cancellation_after_event_start(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session)
    booking = client.post(
        f"/api/events/{event.id}/book",
        json={"tickets": 1},
        headers=headers,
    ).json()
    session_event = session.get(Event, event.id)
    assert session_event is not None
    session_event.starts_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.flush()

    response = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=headers,
    )

    assert response.status_code == 409


def test_booking_create_requires_customer_and_authentication(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    event = create_event(session)
    _, admin_headers = create_identity(session, UserRole.ADMIN)

    unauthenticated = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 1},
    )
    admin_attempt = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 1},
        headers=admin_headers,
    )

    assert unauthenticated.status_code == 401
    assert admin_attempt.status_code == 403


@pytest.mark.parametrize(
    "body",
    [
        {"event_id": str(uuid4()), "tickets": 0},
        {"event_id": str(uuid4()), "tickets": -1},
        {"event_id": str(uuid4()), "tickets": 1.5},
        {"event_id": str(uuid4()), "tickets": True},
        {"event_id": str(uuid4()), "tickets": 1, "user_id": str(uuid4())},
    ],
)
def test_booking_create_rejects_invalid_ticket_data(
    booking_client: tuple[TestClient, Session],
    body: dict[str, object],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session)
    body["event_id"] = str(event.id)

    response = client.post("/bookings", json=body, headers=headers)

    assert response.status_code == 422


def test_booking_rejects_missing_unpublished_and_started_events(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    draft = create_event(session, status=EventStatus.DRAFT)
    started = create_event(
        session,
        starts_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )

    missing = client.post(
        "/bookings",
        json={"event_id": str(uuid4()), "tickets": 1},
        headers=headers,
    )
    unpublished = client.post(
        "/bookings",
        json={"event_id": str(draft.id), "tickets": 1},
        headers=headers,
    )
    started_event = client.post(
        "/bookings",
        json={"event_id": str(started.id), "tickets": 1},
        headers=headers,
    )

    assert missing.status_code == 404
    assert unpublished.status_code == 409
    assert started_event.status_code == 409


def test_booking_rejects_quantity_above_remaining_seats(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session, total_seats=2)

    response = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 3},
        headers=headers,
    )

    assert response.status_code == 409


def test_customer_can_list_and_retrieve_only_their_own_bookings(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    first_user, first_headers = create_identity(session)
    _, other_headers = create_identity(session)
    first_event = create_event(session)
    other_event = create_event(session)
    first_booking = client.post(
        "/bookings",
        json={"event_id": str(first_event.id), "tickets": 1},
        headers=first_headers,
    ).json()
    client.post(
        "/bookings",
        json={"event_id": str(other_event.id), "tickets": 1},
        headers=other_headers,
    )

    own_list = client.get("/bookings", headers=first_headers)
    own_booking = client.get(
        f"/bookings/{first_booking['id']}",
        headers=first_headers,
    )
    other_booking = client.get(
        f"/bookings/{first_booking['id']}",
        headers=other_headers,
    )

    assert own_list.status_code == 200
    assert len(own_list.json()) == 1
    assert own_list.json()[0]["user_id"] == str(first_user.id)
    assert own_booking.status_code == 200
    assert other_booking.status_code == 403


def test_booking_list_pagination_and_missing_booking(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    events = [create_event(session) for _ in range(2)]
    for event in events:
        client.post(
            "/bookings",
            json={"event_id": str(event.id), "tickets": 1},
            headers=headers,
        )

    first_page = client.get("/bookings?limit=1&offset=0", headers=headers)
    second_page = client.get("/bookings?limit=1&offset=1", headers=headers)
    invalid_page = client.get("/bookings?limit=101", headers=headers)
    missing = client.get(f"/bookings/{uuid4()}", headers=headers)

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert len(first_page.json()) == 1
    assert len(second_page.json()) == 1
    assert first_page.json()[0]["id"] != second_page.json()[0]["id"]
    assert invalid_page.status_code == 422
    assert missing.status_code == 404


def test_customer_cancellation_restores_seats_and_is_one_time_only(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)
    event = create_event(session, total_seats=3)
    booking = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 2},
        headers=headers,
    ).json()

    cancelled = client.patch(
        f"/bookings/{booking['id']}",
        json={"status": BookingStatus.CANCELLED.value},
        headers=headers,
    )
    seats_after_cancel = client.get(f"/events/{event.id}", headers=headers)
    repeated_cancel = client.patch(
        f"/bookings/{booking['id']}",
        json={"status": BookingStatus.CANCELLED.value},
        headers=headers,
    )

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == BookingStatus.CANCELLED.value
    assert cancelled.json()["cancelled_at"] is not None
    assert seats_after_cancel.json()["remaining_seats"] == 3
    assert repeated_cancel.status_code == 409


def test_admin_cannot_bypass_booking_ownership_for_read_or_cancellation(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, owner_headers = create_identity(session)
    _, admin_headers = create_identity(session, UserRole.ADMIN)
    event = create_event(session)
    booking = client.post(
        "/bookings",
        json={"event_id": str(event.id), "tickets": 1},
        headers=owner_headers,
    ).json()

    read_response = client.get(
        f"/bookings/{booking['id']}",
        headers=admin_headers,
    )
    cancel_response = client.patch(
        f"/bookings/{booking['id']}",
        json={"status": BookingStatus.CANCELLED.value},
        headers=admin_headers,
    )

    assert read_response.status_code == 403
    assert cancel_response.status_code == 403


def test_booking_update_only_accepts_cancellation(
    booking_client: tuple[TestClient, Session],
) -> None:
    client, session = booking_client
    _, headers = create_identity(session)

    confirmed = client.patch(
        f"/bookings/{uuid4()}",
        json={"status": BookingStatus.CONFIRMED.value},
        headers=headers,
    )
    malformed = client.patch(
        f"/bookings/{uuid4()}",
        json={"tickets": 1},
        headers=headers,
    )

    assert confirmed.status_code == 422
    assert malformed.status_code == 422


def test_concurrent_booking_requests_cannot_oversell_postgresql() -> None:
    user_id = uuid4()
    event_id = uuid4()
    event_code = f"EVT-RACE-{uuid4().hex}"
    starts_at = datetime.now(timezone.utc) + timedelta(days=3)
    with SessionLocal.begin() as session:
        session.add(
            User(
                id=user_id,
                email=f"{uuid4().hex}@example.com",
                hashed_password="test-only-hash",
            )
        )
        session.add(
            Event(
                id=event_id,
                event_code=event_code,
                name="Concurrent API booking event",
                venue_name="Race venue",
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=2),
                ticket_price=Decimal("10.00"),
                total_seats=1,
                status=EventStatus.PUBLISHED,
            )
        )
    headers = {"Authorization": f"Bearer {create_access_token(user_id)}"}
    barrier = Barrier(2)

    def request_booking() -> int:
        with TestClient(app) as client:
            barrier.wait(timeout=10)
            response = client.post(
                f"/api/events/{event_id}/book",
                json={"tickets": 1},
                headers=headers,
            )
            return response.status_code

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _: request_booking(), range(2)))

        assert sorted(outcomes) == [201, 409]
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
