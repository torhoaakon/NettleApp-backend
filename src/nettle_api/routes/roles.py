from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from nettle_api.deps import CurUser, DBClient
from nettle_api.services.roles import RoleService

router = APIRouter()


def ensure_admin(user: CurUser) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privilege required",
        )


class RoleOut(BaseModel):
    id: str
    name: str
    description: str | None = None
    is_admin: bool
    audience_ids: list[str]


class AudienceOut(BaseModel):
    id: str
    name: str
    description: str | None = None


class RoleUserOut(BaseModel):
    id: str
    auth_provider: str
    auth_subject: str
    email: str | None = None


@router.get("")
async def list_roles(current: CurUser, db: DBClient):
    ensure_admin(current)
    service = RoleService(db)
    roles = service.list_roles()
    audience_map = service.audience_map_for_roles(role.id for role in roles)
    return [
        RoleOut(
            id=role.id,
            name=role.name,
            description=role.description,
            is_admin=role.is_admin,
            audience_ids=audience_map.get(role.id, []),
        )
        for role in roles
    ]


@router.get("/audiences")
async def list_audiences(current: CurUser, db: DBClient):
    ensure_admin(current)
    service = RoleService(db)
    audiences = service.list_audiences()
    return [
        AudienceOut(id=aud.id, name=aud.name, description=aud.description)
        for aud in audiences
    ]


@router.get("/{role_id}/users")
async def list_users_for_role(role_id: str, current: CurUser, db: DBClient):
    ensure_admin(current)
    service = RoleService(db)
    users = service.list_users_for_role(role_id)
    if not users and not any(role.id == role_id for role in service.list_roles()):
        raise HTTPException(status_code=404, detail="Role not found")
    return [
        RoleUserOut(
            id=user.id,
            auth_provider=user.auth_provider,
            auth_subject=user.auth_subject,
            email=user.email,
        )
        for user in users
    ]


@router.get("/users/{user_id}")
async def list_roles_for_user(user_id: str, current: CurUser, db: DBClient):
    ensure_admin(current)
    service = RoleService(db)
    roles = service.get_roles_for_user(user_id)
    if not roles:
        # check if user exists
        other = service.session.get(type(current.user), user_id)  # type: ignore[arg-type]
        if other is None:
            raise HTTPException(status_code=404, detail="User not found")
    audience_map = service.audience_map_for_roles(role.id for role in roles)
    return [
        RoleOut(
            id=role.id,
            name=role.name,
            description=role.description,
            is_admin=role.is_admin,
            audience_ids=audience_map.get(role.id, []),
        )
        for role in roles
    ]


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
