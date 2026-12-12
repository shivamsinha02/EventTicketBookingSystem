from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.db.session import engine


def test_postgresql_test_database_executes_select_one() -> None:
    assert settings.app_env == "test"
    assert settings.test_database_url is not None
    assert engine.url.database == "event_ticket_booking_test"
    assert engine.url.database == make_url(settings.test_database_url).database
    assert engine.url.database != make_url(settings.database_url).database

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
            database_name = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()
    except SQLAlchemyError:
        raise AssertionError(
            "Could not connect to the configured PostgreSQL test database."
        ) from None

    assert result == 1
    assert database_name == "event_ticket_booking_test"
