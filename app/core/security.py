from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings


_password_hasher = PasswordHash.recommended()


class InvalidAccessTokenError(Exception):
    """Raised when an access token is malformed, expired, or invalid."""


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _password_hasher.verify(password, hashed_password)


def create_access_token(
    subject: UUID, *, expires_delta: timedelta | None = None
) -> str:
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_access_token_minutes)
    )
    claims = {"sub": str(subject), "iat": issued_at, "exp": expires_at}
    return jwt.encode(
        claims,
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(token: str) -> UUID:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        subject = claims.get("sub")
        if not isinstance(subject, str):
            raise ValueError("Invalid token subject")
        return UUID(subject)
    except (jwt.InvalidTokenError, TypeError, ValueError) as error:
        raise InvalidAccessTokenError from error
