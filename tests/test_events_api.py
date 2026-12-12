from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.session import engine, get_db
from app.main import app
from app.models import Event, EventStatus, User, UserRole
from app.schemas import BookingCreate, EventCreate
from app.services.booking import BookingService
from app.services.event import EventService


@pytest.fixture
def event_client() -> Iterator[tuple[TestClient, Session]]:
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


def create_identity(session: Session, role: UserRole) -> dict[str, str]:
    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-only-hash",
        role=role,
    )
    session.add(user)
    session.flush()
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def event_data(
    *,
    event_code: str | None = None,
    starts_at: datetime | None = None,
    category: str | None = "Music",
    status: EventStatus = EventStatus.PUBLISHED,
    total_seats: int = 5,
    **overrides: object,
) -> dict[str, object]:
    start = starts_at or datetime.now(timezone.utc) + timedelta(days=5)
    data: dict[str, object] = {
        "event_code": event_code or f"EVT-{uuid4().hex}",
        "name": "API test concert",
        "description": "A test event",
        "venue_name": "Test Hall",
        "venue_address": None,
        "category": category,
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=2)).isoformat(),
        "ticket_price": "19.95",
        "total_seats": total_seats,
        "status": status.value,
    }
    data.update(overrides)
    return data


def create_event_in_service(
    session: Session,
    *,
    starts_at: datetime | None = None,
    category: str | None = "Music",
    status: EventStatus = EventStatus.PUBLISHED,
    name: str = "API test concert",
    total_seats: int = 5,
) -> Event:
    data = EventCreate.model_validate(
        event_data(
            starts_at=starts_at,
            category=category,
            status=status,
            total_seats=total_seats,
            name=name,
        )
    )
    return EventService().create_event(session, data)


def test_admin_can_create_event_and_response_includes_remaining_seats(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    admin_headers = create_identity(session, UserRole.ADMIN)

    response = client.post(
        "/events",
        json=event_data(total_seats=12),
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["event_code"].startswith("EVT-")
    assert body["status"] == EventStatus.PUBLISHED.value
    assert body["remaining_seats"] == 12

    duplicate = client.post(
        "/events",
        json=event_data(event_code=body["event_code"]),
        headers=admin_headers,
    )
    invalid = client.post(
        "/events",
        json=event_data(ticket_price="0.00"),
        headers=admin_headers,
    )
    assert duplicate.status_code == 409
    assert invalid.status_code == 422


def test_assessment_event_paths_cover_create_list_search_update_add_seats_and_delete(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    admin_headers = create_identity(session, UserRole.ADMIN)
    starts_at = datetime.now(timezone.utc) + timedelta(days=8)
    created = client.post(
        "/api/events",
        json=event_data(
            name="Assessment Jazz Night",
            venue_name="Riverside Hall",
            category="Jazz",
            starts_at=starts_at,
            ticket_price="27.50",
            total_seats=5,
            status=EventStatus.PUBLISHED,
        ),
        headers=admin_headers,
    )
    assert created.status_code == 201
    event_id = created.json()["id"]
    past = create_event_in_service(
        session,
        starts_at=datetime.now(timezone.utc) - timedelta(days=1),
        name="Past concert",
    )

    upcoming = client.get("/api/events", headers=admin_headers)
    search = client.get(
        "/api/events/search",
        params={
            "name": "Jazz Night",
            "venue": "Riverside",
            "category": "Jazz",
            "date": starts_at.date().isoformat(),
            "min_price": "25.00",
            "max_price": "30.00",
        },
        headers=admin_headers,
    )
    updated = client.put(
        f"/api/events/{event_id}",
        json={"name": "Assessment Jazz Evening"},
        headers=admin_headers,
    )
    added_seats = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"additional_seats": 4},
        headers=admin_headers,
    )
    deleted = client.delete(f"/api/events/{event_id}", headers=admin_headers)

    assert any(item["id"] == event_id for item in upcoming.json())
    assert all(item["id"] != str(past.id) for item in upcoming.json())
    assert search.status_code == 200
    assert [item["id"] for item in search.json()] == [event_id]
    assert updated.status_code == 200
    assert updated.json()["name"] == "Assessment Jazz Evening"
    assert added_seats.status_code == 200
    assert added_seats.json()["total_seats"] == 9
    assert added_seats.json()["remaining_seats"] == 9
    assert deleted.status_code == 204


def test_assessment_event_search_filters_upcoming_by_price_and_rejects_bad_ranges(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.CUSTOMER)
    starts_at = datetime.now(timezone.utc) + timedelta(days=9)
    matching = create_event_in_service(
        session,
        starts_at=starts_at,
        category="Comedy",
        name="Price Filter Comedy",
    )
    session_event = session.get(Event, matching.id)
    assert session_event is not None
    session_event.venue_name = "Downtown Theatre"
    session_event.ticket_price = Decimal("32.00")
    session.flush()

    valid = client.get(
        "/api/events/search",
        params={
            "name": "Comedy",
            "venue": "Downtown",
            "category": "Comedy",
            "date": starts_at.date().isoformat(),
            "min_price": "30.00",
            "max_price": "35.00",
        },
        headers=headers,
    )
    invalid_price_range = client.get(
        "/api/events/search",
        params={"min_price": "40.00", "max_price": "20.00"},
        headers=headers,
    )

    assert valid.status_code == 200
    assert [item["id"] for item in valid.json()] == [str(matching.id)]
    assert invalid_price_range.status_code == 422


def test_assessment_event_mutations_require_admin_and_added_seats_are_positive(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    customer_headers = create_identity(session, UserRole.CUSTOMER)
    event = create_event_in_service(session)

    forbidden_add = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"additional_seats": 2},
        headers=customer_headers,
    )
    invalid_add = client.post(
        f"/api/events/{event.id}/add-seats",
        json={"additional_seats": 0},
        headers=create_identity(session, UserRole.ADMIN),
    )

    assert forbidden_add.status_code == 403
    assert invalid_add.status_code == 422


def test_only_admin_can_create_update_or_delete_events(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    customer_headers = create_identity(session, UserRole.CUSTOMER)
    event = create_event_in_service(session)

    create_response = client.post(
        "/events",
        json=event_data(),
        headers=customer_headers,
    )
    update_response = client.patch(
        f"/events/{event.id}",
        json={"name": "Customer edit"},
        headers=customer_headers,
    )
    delete_response = client.delete(
        f"/events/{event.id}",
        headers=customer_headers,
    )

    assert create_response.status_code == 403
    assert update_response.status_code == 403
    assert delete_response.status_code == 403


def test_event_routes_require_authentication(
    event_client: tuple[TestClient, Session],
) -> None:
    client, _ = event_client

    assert client.get("/events").status_code == 401
    assert client.post("/events", json=event_data()).status_code == 401


def test_customers_see_only_published_events_and_admins_can_see_drafts(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    customer_headers = create_identity(session, UserRole.CUSTOMER)
    admin_headers = create_identity(session, UserRole.ADMIN)
    published = create_event_in_service(session, name="Published concert")
    draft = create_event_in_service(
        session, name="Unpublished concert", status=EventStatus.DRAFT
    )

    customer_list = client.get("/events", headers=customer_headers)
    customer_draft = client.get(f"/events/{draft.id}", headers=customer_headers)
    customer_draft_filter = client.get(
        "/events",
        params={"status": EventStatus.DRAFT.value},
        headers=customer_headers,
    )
    admin_list = client.get("/events", headers=admin_headers)
    admin_draft = client.get(f"/events/{draft.id}", headers=admin_headers)

    assert customer_list.status_code == 200
    assert [item["id"] for item in customer_list.json()] == [str(published.id)]
    assert customer_draft.status_code == 404
    assert customer_draft_filter.status_code == 403
    assert {item["id"] for item in admin_list.json()} == {
        str(published.id),
        str(draft.id),
    }
    assert admin_draft.status_code == 200
    assert admin_draft.json()["status"] == EventStatus.DRAFT.value


def test_event_filtering_and_pagination_use_start_time_order(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.CUSTOMER)
    start = datetime.now(timezone.utc) + timedelta(days=10)
    first = create_event_in_service(
        session, starts_at=start, category="Music", name="First concert"
    )
    second = create_event_in_service(
        session,
        starts_at=start + timedelta(days=1),
        category="Music",
        name="Second concert",
    )
    create_event_in_service(
        session, starts_at=start, category="Theatre", name="Theatre performance"
    )
    create_event_in_service(
        session,
        starts_at=start - timedelta(days=1),
        category="Music",
        name="Draft concert",
        status=EventStatus.DRAFT,
    )

    filters = {
        "category": "Music",
        "starts_after": (start - timedelta(seconds=1)).isoformat(),
        "starts_before": (start + timedelta(days=2)).isoformat(),
        "search": "concert",
        "limit": 1,
    }
    first_page = client.get("/events", params=filters, headers=headers)
    second_page = client.get(
        "/events",
        params={**filters, "offset": 1},
        headers=headers,
    )

    assert first_page.status_code == 200
    assert [item["id"] for item in first_page.json()] == [str(first.id)]
    assert [item["id"] for item in second_page.json()] == [str(second.id)]


def test_admin_can_filter_events_by_status(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.ADMIN)
    create_event_in_service(session, status=EventStatus.DRAFT)
    published = create_event_in_service(session, status=EventStatus.PUBLISHED)

    response = client.get(
        "/events",
        params={"status": EventStatus.PUBLISHED.value},
        headers=headers,
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(published.id)]


def test_event_filters_and_pagination_validate_query_parameters(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.CUSTOMER)
    start = datetime.now(timezone.utc) + timedelta(days=5)

    invalid_range = client.get(
        "/events",
        params={
            "starts_after": start.isoformat(),
            "starts_before": (start - timedelta(days=1)).isoformat(),
        },
        headers=headers,
    )
    oversized_page = client.get(
        "/events",
        params={"limit": 101},
        headers=headers,
    )
    naive_timestamp = client.get(
        "/events",
        params={"starts_after": "2030-01-01T10:00:00"},
        headers=headers,
    )

    assert invalid_range.status_code == 422
    assert oversized_page.status_code == 422
    assert naive_timestamp.status_code == 422


def test_event_update_maps_validation_not_found_and_capacity_conflicts(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.ADMIN)

    event = create_event_in_service(session, total_seats=2)
    booking_user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-only-hash",
    )
    session.add(booking_user)
    session.flush()
    BookingService().create_booking(
        session,
        user_id=booking_user.id,
        booking_data=BookingCreate(event_id=event.id, tickets=2),
    )

    successful_update = client.patch(
        f"/events/{event.id}",
        json={"name": "Updated by admin"},
        headers=headers,
    )
    invalid_update = client.patch(
        f"/events/{event.id}",
        json={"total_seats": 0},
        headers=headers,
    )
    capacity_conflict = client.patch(
        f"/events/{event.id}",
        json={"total_seats": 1},
        headers=headers,
    )
    missing_event = client.patch(
        f"/events/{uuid4()}",
        json={"name": "Missing"},
        headers=headers,
    )

    assert successful_update.status_code == 200
    assert successful_update.json()["name"] == "Updated by admin"
    assert successful_update.json()["remaining_seats"] == 0
    assert invalid_update.status_code == 422
    assert capacity_conflict.status_code == 409
    assert missing_event.status_code == 404


def test_event_detail_reports_derived_remaining_seats(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.CUSTOMER)
    event = create_event_in_service(session, total_seats=3)
    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-only-hash",
    )
    session.add(user)
    session.flush()
    BookingService().create_booking(
        session,
        user_id=user.id,
        booking_data=BookingCreate(event_id=event.id, tickets=2),
    )

    response = client.get(f"/events/{event.id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["remaining_seats"] == 1


def test_admin_delete_obeys_booking_history_constraint(
    event_client: tuple[TestClient, Session],
) -> None:
    client, session = event_client
    headers = create_identity(session, UserRole.ADMIN)
    deletable = create_event_in_service(session)
    protected = create_event_in_service(session)
    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-only-hash",
    )
    session.add(user)
    session.flush()
    booking = BookingService().create_booking(
        session,
        user_id=user.id,
        booking_data=BookingCreate(event_id=protected.id, tickets=1),
    )
    BookingService().cancel_booking(session, booking.id, user_id=user.id)

    successful_delete = client.delete(f"/events/{deletable.id}", headers=headers)
    history_conflict = client.delete(f"/events/{protected.id}", headers=headers)
    missing_event = client.delete(f"/events/{uuid4()}", headers=headers)

    assert successful_delete.status_code == 204
    assert successful_delete.content == b""
    assert history_conflict.status_code == 409
    assert missing_event.status_code == 404
