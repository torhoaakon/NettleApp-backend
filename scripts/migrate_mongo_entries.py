#!/usr/bin/env python
"""One-off script to migrate entries from MongoDB into the SQL store."""

from __future__ import annotations

import argparse
import json
import sys
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient

from nettle_api.db import SessionLocal, init_db
from nettle_api.services.entries import EntryService
from nettle_api.services.tags import TagService

DEFAULT_OWNER_MAP = {
    # "Old Name": "user-id",
    "Tor": "tor-id",
}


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
        "--dry-run",
        action="store_true",
        default=True,
        help="Only print planned operations without writing to SQL (default)",
    )
    return parser.parse_args()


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
    owner = doc.get("owner") or ""
    user_id = owners.get(owner)
    if not user_id:
        raise RuntimeError(f"Missing owner mapping for '{owner}'")

    timestamp = float(doc.get("timestamp") or 0)
    urls, ids = normalize_icon(doc)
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

    created = 0
    skipped = 0
    errors: dict[str, str] = {}

    for doc in collection.find():
        doc_id = str(doc.get("_id"))
        try:
            payload = convert_entry(doc, owners)
            tag_ids = tag_service.ensure_tags(
                payload.pop("tags", []), allow_create=True
            )
            if args.dry_run:
                print(f"Would migrate {doc_id}: {payload['name']}")
                continue
            entry = entry_service.create_entry(**payload)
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
