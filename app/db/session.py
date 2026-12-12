from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, settings


def select_database_url(app_settings: Settings) -> str:
    if app_settings.app_env == "test":
        if app_settings.test_database_url is None:
            raise ValueError("TEST_DATABASE_URL is required when APP_ENV=test")
        return app_settings.test_database_url

    return app_settings.database_url


database_url = select_database_url(settings)

engine: Engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
