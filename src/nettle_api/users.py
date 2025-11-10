from typing import Annotated

from bson import ObjectId
from fastapi import Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel

from nettle_api.api.auth import UserClaims, verify_jwt
from nettle_api.deps import get_db


class UserProfile(BaseModel):
    id: ObjectId
    auth_provider: str
    auth_subject: str
    email: str | None = None


async def get_or_create_user(
    db: AsyncIOMotorDatabase = Depends(get_db),
    claims: UserClaims = Depends(verify_jwt),
) -> UserProfile:
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="JWT missing 'sub' claim")

    user = await db.users.find_one({"auth_provider": "auth0", "auth_subject": sub})
    if user:
        email = claims.get("email")
        if email and user.get("email") != email:
            await db.users.update_one({"_id": user["_id"]}, {"$set": {"email": email}})
            user["email"] = email
        return user

    # create new
    user_doc = {
        "auth_provider": "auth0",
        "auth_subject": sub,
        "email": claims.get("email"),
    }
    result = await db.users.insert_one(user_doc)
    user_doc["_id"] = result.inserted_id
    return UserProfile(**user_doc)


CurUser = Annotated[UserProfile, Depends(get_or_create_user)]
