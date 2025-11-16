from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("AUTH0_DOMAIN", "example.auth0.com")
os.environ.setdefault("AUTH0_AUDIENCE", "https://example.auth0.com/api")

from nettle_api.api.auth import verify_jwt
from nettle_api.api.routes import user as user_routes
from nettle_api.deps import get_current_user
from nettle_api.models import User


@contextmanager
def user_api_client(
    claims: dict[str, str],
    user: User,
) -> Iterator[TestClient]:
    app = FastAPI()
    app.include_router(user_routes.router, prefix="/api/user")

    app.dependency_overrides[verify_jwt] = lambda: claims
    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as client:
        yield client


def test_user_me_relays_jwt_claims() -> None:
    claims = {"sub": "auth0|abc123", "email": "me@example.com", "nickname": "me"}

    user = User(
        id="user-1",
        auth_provider="auth0",
        auth_subject="auth0|abc123",
        email="me@example.com",
    )

    with user_api_client(claims=claims, user=user) as client:
        resp = client.get("/api/user/me")

    assert resp.status_code == 200
    assert resp.json() == claims


def test_user_profile_returns_db_user_fields() -> None:
    claims = {"sub": "auth0|other", "email": "user@example.com"}
    user = User(
        id="user-42",
        auth_provider="auth0",
        auth_subject="auth0|other",
        email="user@example.com",
    )

    with user_api_client(claims=claims, user=user) as client:
        resp = client.get("/api/user/profile")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": "user-42",
        "auth_provider": "auth0",
        "auth_subject": "auth0|other",
        "email": "user@example.com",
    }
