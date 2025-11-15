from typing import Annotated

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from nettle_api.api.auth import UserClaims, verify_jwt
from nettle_api.deps import DBClient
from nettle_api.models import User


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
    user = db.get(User, user_id)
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

    stmt = select(User).where(
        User.auth_provider == "auth0",
        User.auth_subject == sub,
    )
    user = db.execute(stmt).scalar_one_or_none()
    if user:
        email = claims.get("email")
        if email and user.email != email:
            user.email = email
        return _to_profile(user)

    new_user = User(
        auth_provider="auth0",
        auth_subject=sub,
        email=claims.get("email"),
    )
    db.add(new_user)
    db.flush()
    return _to_profile(new_user)


CurUser = Annotated[UserProfile, Depends(get_or_create_user)]
