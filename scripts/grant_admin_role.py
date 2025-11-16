#!/usr/bin/env python
"""Assign the built-in admin role to an existing user."""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from nettle_api.db import SessionLocal, init_db
from nettle_api.models import Role, User
from nettle_api.services.roles import RoleService


def find_user(session, *, subject: str | None, email: str | None) -> User | None:
    if subject:
        stmt = select(User).where(User.auth_subject == subject)
        return session.execute(stmt).scalar_one_or_none()
    if email:
        stmt = select(User).where(User.email == email)
        return session.execute(stmt).scalar_one_or_none()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", help="Auth0 subject (sub) to promote", default=None)
    parser.add_argument("--email", help="User email to promote", default=None)
    args = parser.parse_args()

    if not args.subject and not args.email:
        parser.error("Provide --subject or --email")

    init_db()
    with SessionLocal() as session:
        user = find_user(session, subject=args.subject, email=args.email)
        if not user:
            print("User not found", file=sys.stderr)
            return 1

        admin_role = session.execute(
            select(Role).where(Role.name == "admin")
        ).scalar_one_or_none()
        if not admin_role:
            print("Admin role not seeded", file=sys.stderr)
            return 1

        service = RoleService(session)
        service.assign_role_to_user(user_id=user.id, role_id=admin_role.id)
        session.commit()
        print(
            f"Granted admin role to user {user.id} (subject={user.auth_subject}, email={user.email})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
