from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking, Event
from app.schemas import EventCreate, EventUpdate
from app.services.exceptions import ConflictError, NotFoundError, violated_constraint
from app.services.inventory import confirmed_ticket_count, remaining_seats
from app.services.pagination import validate_pagination
from app.services.transactions import service_transaction


class EventService:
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
        self, session: Session, *, offset: int = 0, limit: int = 20
    ) -> list[Event]:
        validate_pagination(offset, limit)
        with service_transaction(session):
            return list(
                session.scalars(
                    select(Event)
                    .order_by(Event.starts_at, Event.id)
                    .offset(offset)
                    .limit(limit)
                )
            )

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
