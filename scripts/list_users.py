#!/usr/bin/env python
"""Print users currently stored in the database."""

from __future__ import annotations

from sqlalchemy import select

from nettle_api.db import SessionLocal, init_db
from nettle_api.models import User


def main() -> None:
    init_db()
    with SessionLocal() as session:
        stmt = select(User).order_by(User.email, User.id)
        rows = session.execute(stmt).scalars().all()
        for user in rows:
            print(
                f"id={user.id} provider={user.auth_provider} subject={user.auth_subject} email={user.email}"
            )


if __name__ == "__main__":
    main()
