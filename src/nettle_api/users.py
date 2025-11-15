from typing import Annotated

from fastapi import Depends, HTTPException
from pydantic import BaseModel

from nettle_api.api.auth import UserClaims, verify_jwt
from nettle_api.deps import DBClient
from nettle_api.models import User
from nettle_api.services.users import UserService


class UserProfile(BaseModel):
    id: str
    auth_provider: str
    auth_subject: str
    email: str | None = None


def _to_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        auth_provider=user.auth_provider,
        auth_subject=user.auth_subject,
        email=user.email,
    )


def user_by_id(user_id: str, db: DBClient) -> UserProfile | None:
    user = UserService(db).get_by_id(user_id)
    if not user:
        return None
    return _to_profile(user)


def get_or_create_user(
    db: DBClient,
    claims: UserClaims = Depends(verify_jwt),
) -> UserProfile:
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="JWT missing 'sub' claim")

    service = UserService(db)
    user = service.get_by_auth("auth0", sub)
    if user:
        email = claims.get("email")
        if email and user.email != email:
            user.email = email
        return _to_profile(user)

    new_user = service.create_user(
        provider="auth0",
        subject=sub,
        email=claims.get("email"),
    )
    return _to_profile(new_user)


CurUser = Annotated[UserProfile, Depends(get_or_create_user)]
