from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from nettle_api.models import User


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
    ) -> User:
        user = User(
            auth_provider=provider,
            auth_subject=subject,
            email=email,
        )
        self.session.add(user)
        self.session.flush()
        return user
