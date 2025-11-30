#!/usr/bin/env python
"""One-off script to migrate entries from MongoDB into the SQL store.

NOTE: owner mappings must point to SQL user IDs (not Auth0 subjects). If you only
have Auth0 subjects, resolve them to user IDs first before running this script,
otherwise created_by/last_modified_by will be wrong.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from nettle_api.db import SessionLocal, init_db
from nettle_api.models import Audience
from nettle_api.services.entries import EntryService
from nettle_api.services.tags import TagService
from pymongo import MongoClient
from sqlalchemy import select

DEFAULT_OWNER_MAP = {
    # "Old Name": "user-id",
    "Tor": "tor-id",
}

# Assign both woffer + resident audiences to every migrated entry by default.
DEFAULT_AUDIENCE_NAMES = ["woffer", "resident"]


def load_owner_map(path: Path | None) -> dict[str, str]:
    if not path:
        return DEFAULT_OWNER_MAP.copy()
    if not path.exists():
        raise SystemExit(f"Owner map file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate Mongo entries to SQL")
    parser.add_argument("mongo_db", help="MongoDB database name")
    parser.add_argument(
        "--collection",
        default="entries",
        help="MongoDB collection containing legacy entries",
    )
    parser.add_argument(
        "--owner-map",
        type=Path,
        help="JSON file mapping legacy owner names to user IDs",
    )
    parser.add_argument(
        "--no-dry-run",
        action="store_true",
        help="Only print planned operations without writing to SQL (default)",
    )
    return parser.parse_args()


def resolve_audience_ids(session, names: list[str]) -> list[str]:
    """Resolve configured audience names into database IDs."""
    stmt = select(Audience.name, Audience.id).where(Audience.name.in_(names))
    rows = {name: aud_id for name, aud_id in session.execute(stmt)}
    missing = [name for name in names if name not in rows]
    if missing:
        raise SystemExit(
            f"Audiences not found in database: {', '.join(missing)} "
            "— run the API once to seed defaults."
        )
    return [rows[name] for name in names]


def normalize_icon(document: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    url = document.get("icon_url")
    if not url:
        return {}, {}
    parts = url.rstrip("/").split("/")
    last = parts[-1]
    icon_id = last.split(".")[0]
    urls = {"legacy": url}
    ids = {"legacy": icon_id} if icon_id else {}
    if not icon_id:
        raise RuntimeError(f"Could not extract icon id from {url}")
    return urls, ids


def convert_entry(doc: dict[str, Any], owners: dict[str, str]) -> dict[str, Any]:
    doc_id = str(doc.get("_id") or "").strip()
    if not doc_id:
        raise RuntimeError("Document is missing _id")
    owner = doc.get("owner") or ""
    user_id = owners.get(owner)
    if not user_id:
        raise RuntimeError(f"Missing owner mapping for '{owner}'")

    timestamp = float(doc.get("timestamp") or 0)
    urls, ids = normalize_icon(doc)
    ids["legacy_doc_id"] = doc_id
    tags = doc.get("tags") or []

    return {
        "name": doc.get("name", "Unnamed"),
        "description": doc.get("description"),
        "user_id": user_id,
        "timestamp": timestamp,
        "icon_urls": urls,
        "icon_ids": ids,
        "tags": tags,
    }


def load_existing_legacy_ids(session) -> set[str]:
    """Collect legacy_doc_id values already persisted to avoid duplicates."""
    from nettle_api.models import Entry

    stmt = select(Entry.icon_ids)
    ids: set[str] = set()
    for (icon_ids,) in session.execute(stmt):
        if isinstance(icon_ids, dict):
            legacy = icon_ids.get("legacy_doc_id")
            if legacy:
                ids.add(str(legacy))
    return ids


def main() -> None:
    load_dotenv()
    args = parse_args()
    owners = load_owner_map(args.owner_map)

    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        raise SystemExit("MONGO_URI is not set; please add it to your environment/.env")

    client = MongoClient(mongo_uri)
    collection = client[args.mongo_db][args.collection]

    init_db()
    session = SessionLocal()
    entry_service = EntryService(session)
    tag_service = TagService(session)
    audience_ids = resolve_audience_ids(session, DEFAULT_AUDIENCE_NAMES)
    existing_legacy_ids = load_existing_legacy_ids(session)

    created = 0
    skipped = 0
    errors: dict[str, str] = {}

    for doc in collection.find():
        doc_id = str(doc.get("_id"))
        try:
            if doc_id in existing_legacy_ids:
                print(f"Skipping {doc_id}: already migrated.")
                skipped += 1
                continue
            payload = convert_entry(doc, owners)
            tag_ids = tag_service.ensure_tags(
                payload.pop("tags", []), allow_create=True
            )
            if not args.no_dry_run:
                print(
                    f"Would migrate {doc_id}: {payload['name']} "
                    f"(audiences: {', '.join(DEFAULT_AUDIENCE_NAMES)})"
                )
                continue
            entry = entry_service.create_entry(**payload)
            entry_service.replace_entry_audiences(entry, audience_ids)
            entry_service.replace_entry_tags(entry, tag_ids)
            session.commit()
            created += 1
        except Exception as exc:
            session.rollback()
            errors[doc_id] = str(exc)
            skipped += 1

    summary = {
        "created": created,
        "skipped": skipped,
        "errors": errors,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
