from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import User
from app.services.user import UserService


class AuthService:
    def __init__(self, user_service: UserService | None = None) -> None:
        self._user_service = user_service or UserService()

    def authenticate(
        self, session: Session, *, email: str, password: str
    ) -> User | None:
        user = self._user_service.get_user_by_email(session, email)
        if user is None or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
