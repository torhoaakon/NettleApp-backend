from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from nettle_api.db import get_session
from nettle_api.api.auth import UserClaims, verify_jwt
from nettle_api.imgur_client import ImgurClient
from nettle_api.models import Role, User
from nettle_api.services.roles import RoleService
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


@dataclass
class CurrentUserContext:
    user: User
    roles: list[Role]
    audience_ids: set[str]
    audience_names: set[str]
    is_admin: bool

    def __getattr__(self, item: str) -> Any:
        return getattr(self.user, item)


def get_current_user(
    service: UserService = Depends(get_user_service),
    claims: UserClaims = Depends(verify_jwt),
) -> CurrentUserContext:
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="JWT missing 'sub' claim")

    user = service.get_by_auth("auth0", sub)
    if user:
        email = claims.get("email")
        name = claims.get("name")
        picture = claims.get("picture")
        if email and user.email != email:
            user.email = email
        if name and user.name != name:
            user.name = name
        if picture and user.picture != picture:
            user.picture = picture
    else:
        user = service.create_user(
            provider="auth0",
            subject=sub,
            email=claims.get("email"),
            name=claims.get("name"),
            picture=claims.get("picture"),
        )

    role_service = RoleService(service.session)
    roles = role_service.get_roles_for_user(user.id)
    audiences = role_service.get_audiences_for_roles(role.id for role in roles)
    audience_ids = {aud.id for aud in audiences}
    audience_names = {aud.name for aud in audiences}
    is_admin = any(role.is_admin for role in roles)

    return CurrentUserContext(
        user=user,
        roles=roles,
        audience_ids=audience_ids,
        audience_names=audience_names,
        is_admin=is_admin,
    )


CurUser = Annotated[CurrentUserContext, Depends(get_current_user)]
