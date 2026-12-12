from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, EmailStr, Field, SecretStr, field_validator, model_validator

from app.models.user import UserRole
from app.schemas.base import InputSchema, ResponseSchema, normalize_utc


class UserCreate(InputSchema):
    email: EmailStr
    password: SecretStr = Field(min_length=8)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class UserUpdate(InputSchema):
    email: EmailStr | None = None
    password: SecretStr | None = Field(default=None, min_length=8)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_partial_update(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class UserResponse(ResponseSchema):
    id: UUID
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def timestamps_to_utc(cls, value: datetime) -> datetime:
        return normalize_utc(value)
