from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from nettle_api.db import get_session
from nettle_api.imgur_client import ImgurClient
from nettle_api.api.auth import UserClaims, verify_jwt
from nettle_api.models import User
from nettle_api.services.users import UserService

from .settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[attr-defined]


def get_sql_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_imgur(request: Request) -> ImgurClient:
    return request.app.state.imgur


DBClient = Annotated[Session, Depends(get_sql_db)]


def get_user_service(db: DBClient) -> UserService:
    return UserService(db)


def get_current_user(
    service: UserService = Depends(get_user_service),
    claims: UserClaims = Depends(verify_jwt),
) -> User:
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="JWT missing 'sub' claim")

    user = service.get_by_auth("auth0", sub)
    if user:
        email = claims.get("email")
        if email and user.email != email:
            user.email = email
        return user

    return service.create_user(
        provider="auth0",
        subject=sub,
        email=claims.get("email"),
    )


CurUser = Annotated[User, Depends(get_current_user)]
