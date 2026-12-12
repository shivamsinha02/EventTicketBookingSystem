from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.models import Event, EventStatus, User, UserRole
from app.schemas import EventCreate, EventPublicResponse, EventResponse, EventUpdate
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
    starts_after: AwareDatetime | None = None,
    starts_before: AwareDatetime | None = None,
    event_status: Annotated[EventStatus | None, Query(alias="status")] = None,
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
        starts_after=starts_after,
        starts_before=starts_before,
        status=event_status,
        published_only=not is_admin,
    )
    return [event_response(event, remaining) for event, remaining in events]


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
