from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, Event, EventStatus, User
from app.schemas import BookingCreate
from app.services.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.services.inventory import confirmed_ticket_count
from app.services.pagination import validate_pagination
from app.services.transactions import service_transaction


class BookingService:
    def create_booking(
        self,
        session: Session,
        *,
        user_id: UUID,
        booking_data: BookingCreate,
    ) -> Booking:
        with service_transaction(session):
            event = session.scalar(
                select(Event)
                .where(Event.id == booking_data.event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if event is None:
                raise NotFoundError("Event not found.")
            if event.status is not EventStatus.PUBLISHED:
                raise ConflictError("Only published events can be booked.")
            if event.starts_at <= datetime.now(timezone.utc):
                raise ConflictError("Bookings are closed because the event has started.")
            user = session.get(User, user_id)
            if user is None:
                raise NotFoundError("User not found.")
            if not user.is_active:
                raise PermissionDeniedError("Inactive users cannot book events.")

            confirmed_tickets = confirmed_ticket_count(session, event.id)
            seats_remaining = event.total_seats - confirmed_tickets
            if booking_data.tickets > seats_remaining:
                raise ConflictError("The requested number of tickets is unavailable.")

            booking = Booking(
                user_id=user_id,
                event_id=event.id,
                tickets=booking_data.tickets,
                unit_price=event.ticket_price,
                total_price=event.ticket_price * booking_data.tickets,
                status=BookingStatus.CONFIRMED,
            )
            session.add(booking)
            session.flush()
        return booking

    def get_booking(self, session: Session, booking_id: UUID) -> Booking:
        with service_transaction(session):
            booking = session.get(Booking, booking_id)
            if booking is None:
                raise NotFoundError("Booking not found.")
            return booking

    def get_user_booking(
        self, session: Session, booking_id: UUID, *, user_id: UUID
    ) -> Booking:
        booking = self.get_booking(session, booking_id)
        if booking.user_id != user_id:
            raise PermissionDeniedError("Only the booking owner can view it.")
        return booking

    def list_user_bookings(
        self,
        session: Session,
        user_id: UUID,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[Booking]:
        validate_pagination(offset, limit)
        with service_transaction(session):
            return list(
                session.scalars(
                    select(Booking)
                    .where(Booking.user_id == user_id)
                    .order_by(Booking.booked_at.desc(), Booking.id)
                    .offset(offset)
                    .limit(limit)
                )
            )

    def cancel_booking(
        self, session: Session, booking_id: UUID, *, user_id: UUID
    ) -> Booking:
        with service_transaction(session):
            event_id = session.scalar(
                select(Booking.event_id).where(Booking.id == booking_id)
            )
            if event_id is None:
                raise NotFoundError("Booking not found.")

            event = session.scalar(
                select(Event)
                .where(Event.id == event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if event is None:
                raise NotFoundError("Event not found.")

            booking = session.scalar(
                select(Booking)
                .where(Booking.id == booking_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if booking is None:
                raise NotFoundError("Booking not found.")
            if booking.user_id != user_id:
                raise PermissionDeniedError("Only the booking owner can cancel it.")
            if booking.status is not BookingStatus.CONFIRMED:
                raise ConflictError("Only confirmed bookings can be cancelled.")
            if event.starts_at <= datetime.now(timezone.utc):
                raise ConflictError("Bookings cannot be cancelled after the event starts.")

            booking.status = BookingStatus.CANCELLED
            booking.cancelled_at = datetime.now(timezone.utc)
            session.flush()
        return booking
