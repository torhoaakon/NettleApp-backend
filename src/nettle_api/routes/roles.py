from fastapi import APIRouter, Depends, HTTPException, status

from nettle_api.deps import CurUser, DBClient
from nettle_api.services.roles import RoleService

router = APIRouter()


def ensure_admin(user: CurUser) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privilege required",
        )


@router.post("/{role_id}/users/{user_id}")
async def grant_role_to_user(
    role_id: str,
    user_id: str,
    current: CurUser,
    db: DBClient,
):
    ensure_admin(current)
    service = RoleService(db)
    try:
        service.assign_role_to_user(user_id=user_id, role_id=role_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"status": "assigned", "user_id": user_id, "role_id": role_id}


@router.delete("/{role_id}/users/{user_id}")
async def revoke_role_from_user(
    role_id: str,
    user_id: str,
    current: CurUser,
    db: DBClient,
):
    ensure_admin(current)
    service = RoleService(db)
    removed = service.remove_role_from_user(user_id=user_id, role_id=role_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Membership not found")
    return {"status": "revoked", "user_id": user_id, "role_id": role_id}


@router.post("/{role_id}/audiences/{audience_id}")
async def grant_audience_to_role(
    role_id: str,
    audience_id: str,
    current: CurUser,
    db: DBClient,
):
    ensure_admin(current)
    service = RoleService(db)
    try:
        service.assign_audience_to_role(role_id=role_id, audience_id=audience_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"status": "assigned", "role_id": role_id, "audience_id": audience_id}


@router.delete("/{role_id}/audiences/{audience_id}")
async def revoke_audience_from_role(
    role_id: str,
    audience_id: str,
    current: CurUser,
    db: DBClient,
):
    ensure_admin(current)
    service = RoleService(db)
    removed = service.remove_audience_from_role(
        role_id=role_id, audience_id=audience_id
    )
    if not removed:
        raise HTTPException(status_code=404, detail="Mapping not found")
    return {"status": "revoked", "role_id": role_id, "audience_id": audience_id}
