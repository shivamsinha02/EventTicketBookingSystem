from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str
    test_database_url: str | None = None
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_access_token_minutes: int = Field(default=30, gt=0)

    @field_validator("database_url", "test_database_url")
    @classmethod
    def validate_postgresql_url(cls, value: str | None) -> str | None:
        if value is None:
            return None

        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("Database URL must use PostgreSQL with psycopg 3")

        parsed_url = make_url(value)
        if parsed_url.host is not None and "@" in parsed_url.host:
            raise ValueError("Database URL credentials must be URL-encoded")
        if parsed_url.database is None:
            raise ValueError("Database URL must include a database name")

        return value

    @model_validator(mode="after")
    def validate_test_database(self) -> "Settings":
        if self.app_env == "test":
            if not self.test_database_url:
                raise ValueError("TEST_DATABASE_URL is required when APP_ENV=test")
            configured_database = make_url(self.database_url).database
            test_database = make_url(self.test_database_url).database
            if test_database == configured_database:
                raise ValueError(
                    "TEST_DATABASE_URL must be different from DATABASE_URL"
                )
            if test_database is None or not test_database.endswith("_test"):
                raise ValueError(
                    "The test database name must end with '_test'"
                )

        return self


settings = Settings()
