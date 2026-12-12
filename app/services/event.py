from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import Booking, BookingStatus, Event, EventStatus
from app.schemas import EventCreate, EventUpdate
from app.services.exceptions import ConflictError, NotFoundError, violated_constraint
from app.services.inventory import confirmed_ticket_count, remaining_seats
from app.services.pagination import validate_pagination
from app.services.transactions import service_transaction


class EventService:
    @staticmethod
    def _event_conditions(
        *,
        category: str | None,
        search: str | None,
        name: str | None,
        venue: str | None,
        starts_after: datetime | None,
        starts_before: datetime | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        status: EventStatus | None,
        published_only: bool,
        upcoming_only: bool,
    ) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = []
        if category is not None:
            conditions.append(func.lower(Event.category) == category.strip().lower())
        if search is not None:
            search_term = f"%{search.strip()}%"
            conditions.append(
                or_(
                    Event.name.ilike(search_term),
                    Event.description.ilike(search_term),
                )
            )
        if name is not None:
            conditions.append(Event.name.ilike(f"%{name.strip()}%"))
        if venue is not None:
            venue_term = f"%{venue.strip()}%"
            conditions.append(
                or_(
                    Event.venue_name.ilike(venue_term),
                    Event.venue_address.ilike(venue_term),
                )
            )
        if starts_after is not None:
            conditions.append(Event.starts_at >= starts_after)
        if starts_before is not None:
            conditions.append(Event.starts_at < starts_before)
        if min_price is not None:
            conditions.append(Event.ticket_price >= min_price)
        if max_price is not None:
            conditions.append(Event.ticket_price <= max_price)
        if status is not None:
            conditions.append(Event.status == status)
        elif published_only:
            conditions.append(Event.status == EventStatus.PUBLISHED)
        if upcoming_only:
            conditions.append(Event.starts_at > datetime.now(timezone.utc))
        return conditions

    @staticmethod
    def _inventory_select() -> Select[tuple[Event, int]]:
        confirmed_bookings = (
            select(
                Booking.event_id.label("event_id"),
                func.sum(Booking.tickets).label("tickets"),
            )
            .where(Booking.status == BookingStatus.CONFIRMED)
            .group_by(Booking.event_id)
            .subquery()
        )
        available_seats = (
            Event.total_seats - func.coalesce(confirmed_bookings.c.tickets, 0)
        ).label("remaining_seats")
        return (
            select(Event, available_seats)
            .outerjoin(confirmed_bookings, confirmed_bookings.c.event_id == Event.id)
        )

    def create_event(self, session: Session, event_data: EventCreate) -> Event:
        event = Event(**event_data.model_dump())
        try:
            with service_transaction(session):
                session.add(event)
                session.flush()
        except IntegrityError as error:
            if violated_constraint(error) != "ix_events_event_code":
                raise
            raise ConflictError("An event with this event code already exists.") from None
        return event

    def get_event(self, session: Session, event_id: UUID) -> Event:
        with service_transaction(session):
            event = session.get(Event, event_id)
            if event is None:
                raise NotFoundError("Event not found.")
            return event

    def list_events(
        self,
        session: Session,
        *,
        offset: int = 0,
        limit: int = 20,
        category: str | None = None,
        search: str | None = None,
        name: str | None = None,
        venue: str | None = None,
        starts_after: datetime | None = None,
        starts_before: datetime | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        status: EventStatus | None = None,
        published_only: bool = False,
        upcoming_only: bool = False,
    ) -> list[Event]:
        validate_pagination(offset, limit)
        conditions = self._event_conditions(
            category=category,
            search=search,
            name=name,
            venue=venue,
            starts_after=starts_after,
            starts_before=starts_before,
            min_price=min_price,
            max_price=max_price,
            status=status,
            published_only=published_only,
            upcoming_only=upcoming_only,
        )
        with service_transaction(session):
            statement = (
                select(Event)
                .where(*conditions)
                .order_by(Event.starts_at, Event.id)
                .offset(offset)
                .limit(limit)
            )
            return list(session.scalars(statement))

    def list_events_with_remaining_seats(
        self,
        session: Session,
        *,
        offset: int = 0,
        limit: int = 20,
        category: str | None = None,
        search: str | None = None,
        name: str | None = None,
        venue: str | None = None,
        starts_after: datetime | None = None,
        starts_before: datetime | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        status: EventStatus | None = None,
        published_only: bool = False,
        upcoming_only: bool = False,
    ) -> list[tuple[Event, int]]:
        validate_pagination(offset, limit)
        conditions = self._event_conditions(
            category=category,
            search=search,
            name=name,
            venue=venue,
            starts_after=starts_after,
            starts_before=starts_before,
            min_price=min_price,
            max_price=max_price,
            status=status,
            published_only=published_only,
            upcoming_only=upcoming_only,
        )
        with service_transaction(session):
            statement = (
                self._inventory_select()
                .where(*conditions)
                .order_by(Event.starts_at, Event.id)
                .offset(offset)
                .limit(limit)
            )
            return [
                (event, int(remaining))
                for event, remaining in session.execute(statement)
            ]

    def get_event_with_remaining_seats(
        self,
        session: Session,
        event_id: UUID,
        *,
        published_only: bool = False,
    ) -> tuple[Event, int]:
        conditions = [Event.id == event_id]
        if published_only:
            conditions.append(Event.status == EventStatus.PUBLISHED)
        with service_transaction(session):
            result = session.execute(
                self._inventory_select().where(*conditions)
            ).one_or_none()
            if result is None:
                raise NotFoundError("Event not found.")
            event, remaining = result
            return event, int(remaining)

    def update_event(
        self, session: Session, event_id: UUID, event_data: EventUpdate
    ) -> Event:
        changes = event_data.model_dump(exclude_unset=True)
        try:
            with service_transaction(session):
                event = session.scalar(
                    select(Event)
                    .where(Event.id == event_id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
                if event is None:
                    raise NotFoundError("Event not found.")

                starts_at = changes.get("starts_at", event.starts_at)
                ends_at = changes.get("ends_at", event.ends_at)
                if ends_at <= starts_at:
                    raise ConflictError("Event end time must be later than start time.")

                total_seats = changes.get("total_seats", event.total_seats)
                confirmed_tickets = confirmed_ticket_count(session, event.id)
                if total_seats < confirmed_tickets:
                    raise ConflictError(
                        "Event capacity cannot be less than confirmed tickets."
                    )

                for field_name, value in changes.items():
                    setattr(event, field_name, value)
                session.flush()
        except IntegrityError as error:
            if violated_constraint(error) != "ix_events_event_code":
                raise
            raise ConflictError("An event with this event code already exists.") from None
        return event

    def add_seats(
        self, session: Session, event_id: UUID, *, additional_seats: int
    ) -> Event:
        if additional_seats <= 0:
            raise ConflictError("Additional seats must be positive.")
        with service_transaction(session):
            event = session.scalar(
                select(Event)
                .where(Event.id == event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if event is None:
                raise NotFoundError("Event not found.")
            if additional_seats > 2_147_483_647 - event.total_seats:
                raise ConflictError("Event capacity exceeds the supported range.")
            event.total_seats += additional_seats
            session.flush()
        return event

    def delete_event(self, session: Session, event_id: UUID) -> None:
        with service_transaction(session):
            event = session.scalar(
                select(Event)
                .where(Event.id == event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if event is None:
                raise NotFoundError("Event not found.")

            has_booking_history = session.scalar(
                select(
                    exists().where(Booking.event_id == event.id)
                )
            )
            if has_booking_history:
                raise ConflictError("Events with booking history cannot be deleted.")
            session.delete(event)

    def get_remaining_seats(self, session: Session, event_id: UUID) -> int:
        with service_transaction(session):
            event = session.scalar(
                select(Event)
                .where(Event.id == event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if event is None:
                raise NotFoundError("Event not found.")
            return remaining_seats(session, event)
