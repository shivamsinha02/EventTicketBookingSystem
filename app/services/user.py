from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User
from app.schemas import UserCreate, UserUpdate
from app.services.exceptions import ConflictError, NotFoundError, violated_constraint
from app.services.pagination import validate_pagination
from app.services.transactions import service_transaction


class UserService:
    def create_user(self, session: Session, user_data: UserCreate) -> User:
        user = User(
            email=str(user_data.email),
            hashed_password=hash_password(user_data.password.get_secret_value()),
        )
        try:
            with service_transaction(session):
                session.add(user)
                session.flush()
        except IntegrityError as error:
            if violated_constraint(error) != "ix_users_email":
                raise
            raise ConflictError("A user with this email already exists.") from None
        return user

    def get_user_by_email(self, session: Session, email: str) -> User | None:
        normalized_email = email.strip().lower()
        with service_transaction(session):
            return session.scalar(select(User).where(User.email == normalized_email))

    def get_user(self, session: Session, user_id: UUID) -> User:
        with service_transaction(session):
            user = session.get(User, user_id)
            if user is None:
                raise NotFoundError("User not found.")
            return user

    def list_users(
        self, session: Session, *, offset: int = 0, limit: int = 20
    ) -> list[User]:
        validate_pagination(offset, limit)
        with service_transaction(session):
            return list(
                session.scalars(
                    select(User).order_by(User.created_at, User.id).offset(offset).limit(limit)
                )
            )

    def update_user(
        self, session: Session, user_id: UUID, user_data: UserUpdate
    ) -> User:
        changes = user_data.model_dump(exclude_unset=True)
        password = changes.pop("password", None)
        if password is not None:
            hashed_password = hash_password(password.get_secret_value())

        try:
            with service_transaction(session):
                user = session.scalar(
                    select(User).where(User.id == user_id).with_for_update()
                )
                if user is None:
                    raise NotFoundError("User not found.")
                for field_name, value in changes.items():
                    setattr(user, field_name, value)
                if password is not None:
                    user.hashed_password = hashed_password
                session.flush()
        except IntegrityError as error:
            if violated_constraint(error) != "ix_users_email":
                raise
            raise ConflictError("A user with this email already exists.") from None
        return user
