from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.models import Event, EventStatus, User, UserRole
from app.schemas import (
    AddSeatsRequest,
    EventCreate,
    EventPublicResponse,
    EventResponse,
    EventUpdate,
)
from app.services import ConflictError, EventService, NotFoundError


router = APIRouter(prefix="/events", tags=["events"])


def raise_event_error(error: ConflictError | NotFoundError) -> NoReturn:
    if isinstance(error, ConflictError):
        status_code = status.HTTP_409_CONFLICT
    else:
        status_code = status.HTTP_404_NOT_FOUND
    raise HTTPException(status_code=status_code, detail=str(error)) from error


def event_response(event: Event, remaining_seats: int) -> EventPublicResponse:
    return EventPublicResponse(
        **EventResponse.model_validate(event).model_dump(),
        remaining_seats=remaining_seats,
    )


def list_event_responses(
    session: Session,
    current_user: User,
    *,
    offset: int,
    limit: int,
    category: str | None = None,
    search: str | None = None,
    name: str | None = None,
    venue: str | None = None,
    starts_after: datetime | None = None,
    starts_before: datetime | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    event_status: EventStatus | None = None,
    upcoming_only: bool,
) -> list[EventPublicResponse]:
    if (
        starts_after is not None
        and starts_before is not None
        and starts_before <= starts_after
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="starts_before must be later than starts_after.",
        )
    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_price cannot exceed max_price.",
        )

    is_admin = current_user.role is UserRole.ADMIN
    if not is_admin and event_status not in (None, EventStatus.PUBLISHED):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can filter by unpublished status.",
        )

    events = EventService().list_events_with_remaining_seats(
        session,
        offset=offset,
        limit=limit,
        category=category,
        search=search,
        name=name,
        venue=venue,
        starts_after=starts_after,
        starts_before=starts_before,
        min_price=min_price,
        max_price=max_price,
        status=event_status,
        published_only=not is_admin,
        upcoming_only=upcoming_only,
    )
    return [event_response(event, remaining) for event, remaining in events]


@router.post(
    "",
    response_model=EventPublicResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
def create_event(
    event_data: EventCreate,
    session: Annotated[Session, Depends(get_db)],
) -> EventPublicResponse:
    service = EventService()
    try:
        event = service.create_event(session, event_data)
        event, remaining = service.get_event_with_remaining_seats(session, event.id)
    except ConflictError as error:
        raise_event_error(error)
    return event_response(event, remaining)


@router.get("", response_model=list[EventPublicResponse])
def list_events(
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    category: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    search: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    name: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    venue: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    starts_after: AwareDatetime | None = None,
    starts_before: AwareDatetime | None = None,
    min_price: Annotated[Decimal | None, Query(gt=0)] = None,
    max_price: Annotated[Decimal | None, Query(gt=0)] = None,
    event_status: Annotated[EventStatus | None, Query(alias="status")] = None,
) -> list[EventPublicResponse]:
    return list_event_responses(
        session,
        current_user,
        offset=offset,
        limit=limit,
        category=category,
        search=search,
        name=name,
        venue=venue,
        starts_after=starts_after,
        starts_before=starts_before,
        min_price=min_price,
        max_price=max_price,
        event_status=event_status,
        upcoming_only=True,
    )


@router.get("/search", response_model=list[EventPublicResponse])
def search_events(
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    name: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    venue: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    category: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    event_date: Annotated[date | None, Query(alias="date")] = None,
    min_price: Annotated[Decimal | None, Query(gt=0)] = None,
    max_price: Annotated[Decimal | None, Query(gt=0)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[EventPublicResponse]:
    starts_after = (
        datetime.combine(event_date, time.min, tzinfo=timezone.utc)
        if event_date is not None
        else None
    )
    starts_before = (
        starts_after + timedelta(days=1) if starts_after is not None else None
    )
    return list_event_responses(
        session,
        current_user,
        offset=offset,
        limit=limit,
        name=name,
        venue=venue,
        category=category,
        starts_after=starts_after,
        starts_before=starts_before,
        min_price=min_price,
        max_price=max_price,
        upcoming_only=True,
    )


@router.get("/{event_id}", response_model=EventPublicResponse)
def get_event(
    event_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> EventPublicResponse:
    try:
        event, remaining = EventService().get_event_with_remaining_seats(
            session,
            event_id,
            published_only=current_user.role is not UserRole.ADMIN,
        )
    except NotFoundError as error:
        raise_event_error(error)
    return event_response(event, remaining)


@router.patch(
    "/{event_id}",
    response_model=EventPublicResponse,
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
@router.put(
    "/{event_id}",
    response_model=EventPublicResponse,
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
def update_event(
    event_id: UUID,
    event_data: EventUpdate,
    session: Annotated[Session, Depends(get_db)],
) -> EventPublicResponse:
    service = EventService()
    try:
        service.update_event(session, event_id, event_data)
        event, remaining = service.get_event_with_remaining_seats(session, event_id)
    except (ConflictError, NotFoundError) as error:
        raise_event_error(error)
    return event_response(event, remaining)


@router.post(
    "/{event_id}/add-seats",
    response_model=EventPublicResponse,
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
def add_seats(
    event_id: UUID,
    request: AddSeatsRequest,
    session: Annotated[Session, Depends(get_db)],
) -> EventPublicResponse:
    service = EventService()
    try:
        service.add_seats(
            session,
            event_id,
            additional_seats=request.additional_seats,
        )
        event, remaining = service.get_event_with_remaining_seats(session, event_id)
    except (ConflictError, NotFoundError) as error:
        raise_event_error(error)
    return event_response(event, remaining)


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
def delete_event(
    event_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        EventService().delete_event(session, event_id)
    except (ConflictError, NotFoundError) as error:
        raise_event_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
