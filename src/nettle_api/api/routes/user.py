from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from nettle_api.api.auth import CurrentUserClaims, UserClaims
from nettle_api.deps import CurUser, DBClient
from nettle_api.services.roles import RoleService
from nettle_api.services.users import UserService

router = APIRouter()


def ensure_admin(user: CurUser) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privilege required",
        )


class UserOut(BaseModel):
    id: str
    auth_provider: str
    auth_subject: str
    email: str | None = None
    name: str | None = None
    picture: str | None = None
    roles: list[str]
    audiences: list[str]
    is_admin: bool = False


class RoleInfo(BaseModel):
    id: str
    name: str
    is_admin: bool


class ManagedUserOut(BaseModel):
    id: str
    auth_provider: str
    auth_subject: str
    email: str | None = None
    name: str | None = None
    picture: str | None = None
    roles: list[RoleInfo]


class ListUsersResponse(BaseModel):
    total: int
    users: list[ManagedUserOut]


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
        name=user.name,
        picture=user.picture,
        roles=[role.name for role in user.roles],
        audiences=sorted(user.audience_ids),
        is_admin=user.is_admin,
    )


@router.get("")
async def list_users(
    current: CurUser,
    db: DBClient,
    search: str | None = None,
    role_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> ListUsersResponse:
    ensure_admin(current)
    user_service = UserService(db)
    role_service = RoleService(db)

    users = user_service.list_users(
        search=search, role_id=role_id, limit=limit, offset=offset
    )
    role_map = role_service.roles_by_user_ids(user.id for user in users)

    return ListUsersResponse(
        total=user_service.count_users(search=search, role_id=role_id),
        users=[
        ManagedUserOut(
            id=user.id,
            auth_provider=user.auth_provider,
            auth_subject=user.auth_subject,
            email=user.email,
            name=user.name,
            picture=user.picture,
            roles=[
                RoleInfo(id=role.id, name=role.name, is_admin=role.is_admin)
                for role in role_map.get(user.id, [])
            ],
        )
            for user in users
        ],
    )


@router.get("/{user_id}/roles")
async def list_roles_for_user(
    user_id: str,
    current: CurUser,
    db: DBClient,
) -> list[RoleInfo]:
    ensure_admin(current)
    role_service = RoleService(db)
    roles = role_service.get_roles_for_user(user_id)
    if not roles:
        user_service = UserService(db)
        if not user_service.get_by_id(user_id):
            raise HTTPException(status_code=404, detail="User not found")
    return [
        RoleInfo(id=role.id, name=role.name, is_admin=role.is_admin) for role in roles
    ]


@router.post("/{user_id}/roles/{role_id}", status_code=201)
async def grant_user_role(
    user_id: str,
    role_id: str,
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


@router.delete("/{user_id}/roles/{role_id}")
async def revoke_user_role(
    user_id: str,
    role_id: str,
    current: CurUser,
    db: DBClient,
):
    ensure_admin(current)
    service = RoleService(db)
    removed = service.remove_role_from_user(user_id=user_id, role_id=role_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Membership not found")
    return {"status": "revoked", "user_id": user_id, "role_id": role_id}
