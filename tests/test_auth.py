from collections.abc import Iterator
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import engine, get_db
from app.main import app
from app.models import User, UserRole
from app.api.dependencies import require_role


@pytest.fixture
def auth_client() -> Iterator[tuple[TestClient, Session]]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    def override_get_db() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, session
    finally:
        app.dependency_overrides.clear()
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def auth_client_with_fresh_sessions() -> Iterator[TestClient]:
    connection = engine.connect()
    transaction = connection.begin()

    def override_get_db() -> Iterator[Session]:
        with Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        ) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def register_user(
    client: TestClient,
    *,
    email: str | None = None,
    password: str = "correct-horse-battery",
) -> dict[str, object]:
    response = client.post(
        "/auth/register",
        json={"email": email or f"{uuid4().hex}@example.com", "password": password},
    )
    assert response.status_code == 201
    return response.json()


def login(client: TestClient, email: str, password: str):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_password_hashing_uses_argon2_and_verifies_credentials() -> None:
    hashed_password = hash_password("correct-horse-battery")

    assert hashed_password.startswith("$argon2id$")
    assert verify_password("correct-horse-battery", hashed_password)
    assert not verify_password("incorrect-password", hashed_password)


def test_registration_returns_safe_user_response_and_normalizes_email(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, session = auth_client
    email = f"  MEMBER-{uuid4().hex}@Example.COM "
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "correct-horse-battery"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == email.strip().lower()
    assert body["role"] == UserRole.CUSTOMER.value
    assert "password" not in body
    assert "hashed_password" not in body

    user = session.get(User, body["id"])
    assert user is not None
    assert user.hashed_password != "correct-horse-battery"
    assert verify_password("correct-horse-battery", user.hashed_password)
    assert login(client, email, "correct-horse-battery").status_code == 200


def test_assessment_auth_routes_support_api_prefix(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, _ = auth_client
    email = f"{uuid4().hex}@example.com"

    registration = client.post(
        "/api/auth/register",
        json={"email": email, "password": "correct-horse-battery"},
    )
    login_response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "correct-horse-battery"},
    )

    assert registration.status_code == 201
    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "bearer"


def test_registration_rejects_short_password_and_duplicate_email(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, _ = auth_client
    response = client.post(
        "/auth/register",
        json={"email": f"{uuid4().hex}@example.com", "password": "short"},
    )
    assert response.status_code == 422

    email = f"{uuid4().hex}@example.com"
    register_user(client, email=email)
    duplicate = client.post(
        "/auth/register",
        json={"email": email.upper(), "password": "correct-horse-battery"},
    )
    assert duplicate.status_code == 409


def test_registration_does_not_allow_role_escalation(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, _ = auth_client

    response = client.post(
        "/auth/register",
        json={
            "email": f"{uuid4().hex}@example.com",
            "password": "correct-horse-battery",
            "role": UserRole.ADMIN.value,
        },
    )

    assert response.status_code == 422


def test_registration_and_login_work_across_fresh_database_sessions(
    auth_client_with_fresh_sessions: TestClient,
) -> None:
    client = auth_client_with_fresh_sessions
    user = register_user(client)

    response = login(client, str(user["email"]), "correct-horse-battery")

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"
    current_user = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert current_user.status_code == 200
    assert current_user.json()["id"] == user["id"]
    assert "hashed_password" not in current_user.json()


def test_admin_can_log_in_and_receive_admin_identity(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, session = auth_client
    email = f"admin-{uuid4().hex}@example.com"
    session.add(
        User(
            email=email,
            hashed_password=hash_password("correct-horse-battery"),
            role=UserRole.ADMIN,
        )
    )
    session.flush()

    response = login(client, email, "correct-horse-battery")

    assert response.status_code == 200
    current_user = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {response.json()['access_token']}"},
    )
    assert current_user.status_code == 200
    assert current_user.json()["role"] == UserRole.ADMIN.value


def test_login_rejects_wrong_credentials_without_registration_length_validation(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, _ = auth_client
    user = register_user(client)

    wrong_password = login(client, str(user["email"]), "short")
    unknown_email = login(client, f"missing-{uuid4().hex}@example.com", "short")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_login_rejects_inactive_account(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, session = auth_client
    user = register_user(client)
    account = session.get(User, user["id"])
    assert account is not None
    account.is_active = False
    session.flush()

    response = login(client, str(user["email"]), "correct-horse-battery")

    assert response.status_code == 401


@pytest.mark.parametrize("authorization", [None, "Bearer invalid.token.value"])
def test_current_user_rejects_missing_or_invalid_token(
    auth_client: tuple[TestClient, Session],
    authorization: str | None,
) -> None:
    client, _ = auth_client
    headers = {} if authorization is None else {"Authorization": authorization}

    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_rejects_expired_token(
    auth_client: tuple[TestClient, Session],
) -> None:
    client, _ = auth_client
    token = create_access_token(uuid4(), expires_delta=timedelta(seconds=-5))

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_role_dependency_allows_only_configured_roles(
    auth_client: tuple[TestClient, Session],
) -> None:
    _, session = auth_client
    customer = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password=hash_password("correct-horse-battery"),
        role=UserRole.CUSTOMER,
    )
    admin = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password=hash_password("correct-horse-battery"),
        role=UserRole.ADMIN,
    )
    session.add_all([customer, admin])
    session.flush()
    admin_dependency = require_role(UserRole.ADMIN)

    assert admin_dependency(current_user=admin) is admin
    with pytest.raises(HTTPException) as error:
        admin_dependency(current_user=customer)
    assert error.value.status_code == 403


def test_jwt_secret_must_be_at_least_32_characters() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://localhost:5432/event_ticket_booking",
            jwt_secret="too-short",
        )
