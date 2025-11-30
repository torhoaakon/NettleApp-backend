#!/usr/bin/env python
"""Replace entry created_by/last_modified_by values that contain Auth0 subjects with SQL user IDs.

This is intended for cleaning legacy/test data where entries were stored with auth subjects
instead of the primary key from the users table.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from typing import Iterable

from sqlalchemy import select

from nettle_api.db import SessionLocal, init_db
from nettle_api.models import Entry, User


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Replace entry user fields with SQL user IDs when possible"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist updates. Without this flag the script only prints what would change.",
    )
    parser.add_argument(
        "--provider",
        default="auth0",
        help="Auth provider to match when resolving subjects (default: auth0)",
    )
    return parser.parse_args()


def load_users(session, provider: str) -> tuple[set[str], dict[str, str]]:
    """Return (user_ids, subject -> user_id) for the given provider."""
    users = list(session.scalars(select(User)))
    ids = {u.id for u in users}
    subjects = {
        u.auth_subject: u.id for u in users if u.auth_provider == provider
    }
    return ids, subjects


def main() -> None:
    args = parse_args()
    init_db()
    session = SessionLocal()

    user_ids, subjects = load_users(session, args.provider)
    updates = 0
    unchanged = 0
    missing: dict[str, set[str]] = defaultdict(set)

    def resolve(value: str) -> str | None:
        if value in user_ids:
            return value
        return subjects.get(value)

    entries: Iterable[Entry] = session.scalars(select(Entry))
    for entry in entries:
        current_created = entry.created_by
        current_modified = entry.last_modified_by

        new_created = resolve(current_created)
        new_modified = resolve(current_modified)

        if new_created == current_created and new_modified == current_modified:
            unchanged += 1
            continue

        if new_created is None:
            missing["created_by"].add(current_created)
        else:
            entry.created_by = new_created

        if new_modified is None:
            missing["last_modified_by"].add(current_modified)
        else:
            entry.last_modified_by = new_modified

        updates += 1

    if args.apply:
        session.commit()
        action = "Updated"
    else:
        session.rollback()
        action = "Would update"

    print(
        f"{action} {updates} entries; left unchanged: {unchanged}. "
        f"Missing mappings: "
        f"created_by={sorted(missing.get('created_by', []))} "
        f"last_modified_by={sorted(missing.get('last_modified_by', []))}"
    )


if __name__ == "__main__":
    main()
