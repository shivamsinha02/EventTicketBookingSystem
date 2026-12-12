from pydantic import ValidationError
import pytest

from app.core.config import Settings


def test_settings_load_database_urls_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://localhost:5432/event_ticket_booking",
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://localhost:5432/event_ticket_booking_test",
    )

    settings = Settings(_env_file=None)

    assert settings.app_env == "test"
    assert settings.database_url.endswith("/event_ticket_booking")
    assert settings.test_database_url.endswith("/event_ticket_booking_test")


def test_test_environment_requires_a_separate_test_database() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            database_url="postgresql+psycopg://app:password@localhost:5432/event_ticket_booking",
            test_database_url=None,
        )


def test_test_database_must_be_different_from_development_database() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            database_url="postgresql+psycopg://localhost:5432/event_ticket_booking",
            test_database_url="postgresql+psycopg://localhost:5432/event_ticket_booking",
        )


def test_test_database_name_must_end_with_test() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            database_url="postgresql+psycopg://localhost:5432/event_ticket_booking",
            test_database_url="postgresql+psycopg://localhost:5432/another_database",
        )


def test_development_database_url_is_not_replaced_by_test_url() -> None:
    database_url = (
        "postgresql+psycopg://localhost:5432/event_ticket_booking"
    )
    test_database_url = (
        "postgresql+psycopg://localhost:5432/event_ticket_booking_test"
    )
    settings = Settings(
        _env_file=None,
        app_env="development",
        database_url=database_url,
        test_database_url=test_database_url,
    )

    from app.db.session import select_database_url

    assert select_database_url(settings) == database_url


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite:///database.db",
        "sqlite:///:memory:",
        "mysql+pymysql://app:password@localhost/event_ticket_booking",
        "postgresql://localhost:5432/event_ticket_booking",
        "postgresql+psycopg://user:pass@tail@localhost:5432/event_ticket_booking",
    ],
)
def test_database_urls_must_use_postgresql(database_url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="development",
            database_url=database_url,
            test_database_url=None,
        )
