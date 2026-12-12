from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def service_transaction(session: Session) -> Iterator[None]:
    if session.in_transaction():
        with session.begin_nested():
            yield
        session.commit()
        return

    with session.begin():
        yield
