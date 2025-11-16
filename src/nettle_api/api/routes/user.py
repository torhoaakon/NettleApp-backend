from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nettle_api.api.auth import CurrentUserClaims, UserClaims
from nettle_api.deps import CurUser

router = APIRouter()


class UserOut(BaseModel):
    id: str
    auth_provider: str
    auth_subject: str
    email: str | None = None
    roles: list[str]
    audiences: list[str]
    is_admin: bool = False


@router.get("/me")
async def me(user: CurrentUserClaims) -> UserClaims:
    return user


@router.get("/profile")
async def profile(user: CurUser):
    return UserOut(
        id=str(user.id),
        auth_provider=user.auth_provider,
        auth_subject=user.auth_subject,
        email=user.email,
        roles=[role.name for role in user.roles],
        audiences=sorted(user.audience_ids),
        is_admin=user.is_admin,
    )
