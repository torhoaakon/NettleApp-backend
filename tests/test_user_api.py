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
from nettle_api.deps import CurrentUserContext, get_current_user
from nettle_api.models import Role, User


@contextmanager
def user_api_client(
    claims: dict[str, str],
    user: CurrentUserContext,
) -> Iterator[TestClient]:
    app = FastAPI()
    app.include_router(user_routes.router, prefix="/api/user")

    app.dependency_overrides[verify_jwt] = lambda: claims
    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as client:
        yield client


def build_context(
    user: User,
    *,
    role_names: list[str] | None = None,
    audience_ids: set[str] | None = None,
    audience_names: set[str] | None = None,
    is_admin: bool = False,
) -> CurrentUserContext:
    roles = [
        Role(id=f"role-{idx}", name=name, description=None, is_admin=False)
        for idx, name in enumerate(role_names or [], start=1)
    ]
    return CurrentUserContext(
        user=user,
        roles=roles,
        audience_ids=set(audience_ids or set()),
        audience_names=set(audience_names or set()),
        is_admin=is_admin,
    )


def test_user_me_relays_jwt_claims() -> None:
    claims = {"sub": "auth0|abc123", "email": "me@example.com", "nickname": "me"}

    user = User(
        id="user-1",
        auth_provider="auth0",
        auth_subject="auth0|abc123",
        email="me@example.com",
    )

    context = build_context(user)

    with user_api_client(claims=claims, user=context) as client:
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

    context = build_context(
        user,
        role_names=["Resident"],
        audience_ids={"aud-resident"},
        is_admin=False,
    )

    with user_api_client(claims=claims, user=context) as client:
        resp = client.get("/api/user/profile")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": "user-42",
        "auth_provider": "auth0",
        "auth_subject": "auth0|other",
        "email": "user@example.com",
        "roles": ["Resident"],
        "audiences": ["aud-resident"],
        "is_admin": False,
    }
