from fastapi import APIRouter, Depends

from nettle_api.api.auth import CurrentUser, UserClaims
from nettle_api.mongo import get_or_create_user

router = APIRouter()


@router.get("/me")
async def me(user: CurrentUser) -> UserClaims:
    return user


@router.get("/profile")
async def profile(user=Depends(get_or_create_user)):
    return user
