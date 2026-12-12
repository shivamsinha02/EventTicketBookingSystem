from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, Event


def confirmed_ticket_count(session: Session, event_id: UUID) -> int:
    count = session.scalar(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.event_id == event_id,
            Booking.status == BookingStatus.CONFIRMED,
        )
    )
    return int(count or 0)


def remaining_seats(session: Session, event: Event) -> int:
    return event.total_seats - confirmed_ticket_count(session, event.id)
