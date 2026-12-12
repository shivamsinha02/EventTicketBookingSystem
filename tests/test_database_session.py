from collections.abc import Iterator
from unittest.mock import Mock

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.db.session import engine, get_db
import app.db.session as session_module


def test_engine_is_postgresql_and_uses_pool_pre_ping() -> None:
    assert isinstance(engine, Engine)
    assert engine.dialect.name == "postgresql"
    assert engine.pool._pre_ping is True


def test_database_session_dependency_closes_session(monkeypatch) -> None:
    session = Mock(spec=Session)
    monkeypatch.setattr(session_module, "SessionLocal", lambda: session)
    db_generator: Iterator[Session] = get_db()
    yielded_session = next(db_generator)

    assert yielded_session is session

    try:
        next(db_generator)
    except StopIteration:
        pass

    session.close.assert_called_once_with()
