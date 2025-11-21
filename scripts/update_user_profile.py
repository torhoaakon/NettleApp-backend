#!/usr/bin/env python
"""Update a user's profile fields (email, name, picture) in the local DB."""

from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv

from nettle_api.db import SessionLocal, init_db
from nettle_api.services.users import UserService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create or update a user's profile")
    parser.add_argument(
        "--user-id",
        help="Local user ID to update; omit to create a new user",
    )
    parser.add_argument(
        "--subject",
        help="Auth0 subject (e.g. auth0|abc123) required when creating",
    )
    parser.add_argument("--email", help="New email")
    parser.add_argument("--name", help="New display name")
    parser.add_argument("--picture", help="New profile picture URL")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show planned changes without saving"
    )
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()

    if not (args.email or args.name or args.picture):
        raise SystemExit("Nothing to update; provide --email/--name/--picture")

    init_db()
    session = SessionLocal()
    service = UserService(session)

    if args.user_id:
        user = service.get_by_id(args.user_id)
        if not user:
            raise SystemExit(f"User not found: {args.user_id}")
    else:
        if not args.subject:
            raise SystemExit("Creating a user requires --subject (Auth0 subject id)")
        # Default provider is auth0 for now.
        user = service.create_user(
            provider="auth0",
            subject=args.subject,
            email=args.email,
            name=args.name,
            picture=args.picture,
        )

    before = {"email": user.email, "name": user.name, "picture": user.picture}
    updates = {
        k: v
        for k, v in {
            "email": args.email,
            "name": args.name,
            "picture": args.picture,
        }.items()
        if v is not None
    }

    for field, value in updates.items():
        setattr(user, field, value)

    after = {"email": user.email, "name": user.name, "picture": user.picture}

    print("Current:", before)
    print("Updated:", after)

    if args.dry_run:
        session.rollback()
        print("Dry run: no changes saved.")
        return

    session.commit()
    print("Saved.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
