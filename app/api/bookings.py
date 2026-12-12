from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.models import Booking, User, UserRole
from app.schemas import BookingCreate, BookingResponse, BookingUpdate
from app.services import (
    BookingService,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)


router = APIRouter(prefix="/bookings", tags=["bookings"])


def raise_booking_error(
    error: ConflictError | NotFoundError | PermissionDeniedError,
) -> NoReturn:
    if isinstance(error, ConflictError):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(error, PermissionDeniedError):
        status_code = status.HTTP_403_FORBIDDEN
    else:
        status_code = status.HTTP_404_NOT_FOUND
    raise HTTPException(status_code=status_code, detail=str(error)) from error


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_booking(
    booking_data: BookingCreate,
    session: Annotated[Session, Depends(get_db)],
    customer: Annotated[User, Depends(require_role(UserRole.CUSTOMER))],
) -> Booking:
    try:
        return BookingService().create_booking(
            session,
            user_id=customer.id,
            booking_data=booking_data,
        )
    except (ConflictError, NotFoundError, PermissionDeniedError) as error:
        raise_booking_error(error)


@router.get("", response_model=list[BookingResponse])
def list_bookings(
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[Booking]:
    return BookingService().list_user_bookings(
        session,
        current_user.id,
        offset=offset,
        limit=limit,
    )


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(
    booking_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Booking:
    try:
        return BookingService().get_user_booking(
            session,
            booking_id,
            user_id=current_user.id,
        )
    except (NotFoundError, PermissionDeniedError) as error:
        raise_booking_error(error)


@router.patch("/{booking_id}", response_model=BookingResponse)
def cancel_booking(
    booking_id: UUID,
    booking_data: BookingUpdate,
    session: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Booking:
    try:
        return BookingService().cancel_booking(
            session,
            booking_id,
            user_id=current_user.id,
        )
    except (ConflictError, NotFoundError, PermissionDeniedError) as error:
        raise_booking_error(error)
