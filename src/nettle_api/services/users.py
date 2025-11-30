from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from nettle_api.models import User, UserRole


class UserService:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, user_id: str) -> User | None:
        return self.session.get(User, user_id)

    def get_by_auth(self, provider: str, subject: str) -> User | None:
        stmt = select(User).where(
            User.auth_provider == provider,
            User.auth_subject == subject,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def create_user(
        self,
        *,
        provider: str,
        subject: str,
        email: str | None = None,
        name: str | None = None,
        picture: str | None = None,
    ) -> User:
        user = User(
            auth_provider=provider,
            auth_subject=subject,
            email=email,
            name=name,
            picture=picture,
        )
        self.session.add(user)
        self.session.flush()
        return user

    def list_users(
        self,
        *,
        search: str | None = None,
        role_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[User]:
        stmt = select(User)

        if role_id:
            role_filter = (
                select(UserRole.user_id)
                .where(UserRole.user_id == User.id, UserRole.role_id == role_id)
                .exists()
            )
            stmt = stmt.where(role_filter)

        term = (search or "").strip().lower()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    func.lower(User.email).like(like),
                    func.lower(User.auth_subject).like(like),
                )
            )

        stmt = stmt.order_by(User.email, User.id)
        stmt = stmt.offset(max(offset, 0)).limit(max(1, min(limit, 200)))
        return list(self.session.scalars(stmt))

    def count_users(self, *, search: str | None = None, role_id: str | None = None) -> int:
        stmt = select(func.count()).select_from(User)

        if role_id:
            role_filter = (
                select(UserRole.user_id)
                .where(UserRole.user_id == User.id, UserRole.role_id == role_id)
                .exists()
            )
            stmt = stmt.where(role_filter)

        term = (search or "").strip().lower()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    func.lower(User.email).like(like),
                    func.lower(User.auth_subject).like(like),
                )
            )

        return self.session.execute(stmt).scalar_one()

    def users_by_ids(self, user_ids: set[str]) -> dict[str, User]:
        if not user_ids:
            return {}
        stmt = select(User).where(User.id.in_(user_ids))
        return {user.id: user for user in self.session.scalars(stmt)}
