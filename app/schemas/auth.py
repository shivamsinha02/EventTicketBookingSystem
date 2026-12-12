from pydantic import EmailStr, SecretStr, field_validator

from app.schemas.base import InputSchema, ResponseSchema


class LoginRequest(InputSchema):
    email: EmailStr
    password: SecretStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class TokenResponse(ResponseSchema):
    access_token: str
    token_type: str
