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

    def get_audience_ids_for_roles(self, role_ids: Iterable[str]) -> set[str]:
        ids = list(role_ids)
        if not ids:
            return set()
        stmt = select(RoleAudience.audience_id).where(RoleAudience.role_id.in_(ids))
        return {row[0] for row in self.session.execute(stmt)}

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
