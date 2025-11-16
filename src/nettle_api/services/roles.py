from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from nettle_api.models import Role, RoleAudience, UserRole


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
