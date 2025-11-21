#!/usr/bin/env python
"""Utility script to wipe all entries (and their audience/tag links) from the DB."""

from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv
from sqlalchemy import delete, func, select

from nettle_api.db import SessionLocal, init_db
from nettle_api.models import Entry, EntryAudience, EntryTag


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Delete all entries and related audience/tag links."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Actually perform deletion (otherwise dry-run/exit).",
    )
    return parser.parse_args()


def count(session, model) -> int:
    return session.execute(select(func.count()).select_from(model)).scalar_one()


def wipe_entries(force: bool) -> None:
    init_db()
    session = SessionLocal()
    try:
        entry_count = count(session, Entry)
        aud_count = count(session, EntryAudience)
        tag_count = count(session, EntryTag)

        if not entry_count:
            print("No entries found; nothing to delete.")
            return

        print(
            f"Found {entry_count} entries "
            f"({aud_count} audience links, {tag_count} tag links)."
        )
        if not force:
            print("Add --force to delete.")
            return

        session.execute(delete(EntryTag))
        session.execute(delete(EntryAudience))
        session.execute(delete(Entry))
        session.commit()
        print("Deleted all entries and related links.")
    finally:
        session.close()


def main() -> None:
    load_dotenv()
    args = parse_args()
    wipe_entries(force=args.force)


if __name__ == "__main__":
    sys.exit(main())
