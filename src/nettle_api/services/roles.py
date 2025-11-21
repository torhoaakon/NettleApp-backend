from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from nettle_api.models import Audience, Role, RoleAudience, User, UserRole


class RoleService:
    def __init__(self, session: Session):
        self.session = session

    def get_roles_for_user(self, user_id: str) -> list[Role]:
        stmt = (
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
        )
        return list(self.session.scalars(stmt))

    def get_audiences_for_roles(self, role_ids: Iterable[str]) -> list[Audience]:
        ids = list(role_ids)
        if not ids:
            return []
        stmt = (
            select(Audience)
            .join(RoleAudience, RoleAudience.audience_id == Audience.id)
            .where(RoleAudience.role_id.in_(ids))
            .order_by(Audience.name)
        )
        return list(self.session.scalars(stmt))

    def list_roles(self) -> list[Role]:
        stmt = select(Role).order_by(Role.name)
        return list(self.session.scalars(stmt))

    def list_audiences(self) -> list[Audience]:
        stmt = select(Audience).order_by(Audience.name)
        return list(self.session.scalars(stmt))

    def audience_map_for_roles(self, role_ids: Iterable[str]) -> dict[str, list[str]]:
        ids = list(role_ids)
        if not ids:
            return {}
        stmt = select(RoleAudience.role_id, RoleAudience.audience_id).where(
            RoleAudience.role_id.in_(ids)
        )
        mapping: dict[str, list[str]] = {role_id: [] for role_id in ids}
        for role_id, audience_id in self.session.execute(stmt):
            mapping.setdefault(role_id, []).append(audience_id)
        for audience_list in mapping.values():
            audience_list.sort()
        return mapping

    def list_users_for_role(self, role_id: str) -> list[User]:
        stmt = (
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .where(UserRole.role_id == role_id)
            .order_by(User.email, User.id)
        )
        return list(self.session.scalars(stmt))

    def roles_by_user_ids(self, user_ids: Iterable[str]) -> dict[str, list[Role]]:
        ids = list(user_ids)
        if not ids:
            return {}
        stmt = (
            select(Role, UserRole.user_id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id.in_(ids))
            .order_by(Role.name)
        )
        mapping: dict[str, list[Role]] = {uid: [] for uid in ids}
        for role, user_id in self.session.execute(stmt):
            mapping.setdefault(user_id, []).append(role)
        return mapping

    def assign_role_to_user(self, user_id: str, role_id: str) -> None:
        user = self.session.get(User, user_id)
        if not user:
            raise LookupError("User not found")
        role = self.session.get(Role, role_id)
        if not role:
            raise LookupError("Role not found")
        stmt = select(UserRole).where(
            UserRole.user_id == user_id, UserRole.role_id == role_id
        )
        if not self.session.execute(stmt).scalar_one_or_none():
            self.session.add(UserRole(user_id=user_id, role_id=role_id))
            # Flush so subsequent checks in the same transaction see the membership.
            self.session.flush()

    def remove_role_from_user(self, user_id: str, role_id: str) -> bool:
        result = self.session.execute(
            delete(UserRole).where(
                UserRole.user_id == user_id, UserRole.role_id == role_id
            )
        )
        return result.rowcount > 0

    def assign_audience_to_role(self, role_id: str, audience_id: str) -> None:
        role = self.session.get(Role, role_id)
        if not role:
            raise LookupError("Role not found")
        audience = self.session.get(Audience, audience_id)
        if not audience:
            raise LookupError("Audience not found")
        stmt = select(RoleAudience).where(
            RoleAudience.role_id == role_id,
            RoleAudience.audience_id == audience_id,
        )
        if not self.session.execute(stmt).scalar_one_or_none():
            self.session.add(RoleAudience(role_id=role_id, audience_id=audience_id))

    def remove_audience_from_role(self, role_id: str, audience_id: str) -> bool:
        result = self.session.execute(
            delete(RoleAudience).where(
                RoleAudience.role_id == role_id,
                RoleAudience.audience_id == audience_id,
            )
        )
        return result.rowcount > 0
