from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import OrderedDict

import regex as re
from sqlalchemy import select
from sqlalchemy.orm import Session

from nettle_api.models import Entry, EntryTag, Tag, _uuid_str

TAG_PATTERN = re.compile(r"^[\p{L}\p{N}\-_ ]+$", re.UNICODE)
MAX_TAG_LENGTH = 100


class TagService:
    def __init__(self, session: Session):
        self.session = session

    def normalize_tags(self, tags: Iterable[str]) -> list[str]:
        cleaned: set[str] = set()
        for raw in tags:
            if raw is None:
                continue
            tag = raw.strip()
            if not tag:
                continue
            if len(tag) > MAX_TAG_LENGTH:
                raise ValueError(f"Tag '{tag}' exceeds {MAX_TAG_LENGTH} characters")
            if not TAG_PATTERN.fullmatch(tag):
                raise ValueError(f"Tag '{tag}' contains invalid characters")
            cleaned.add(tag)
        return sorted(cleaned)

    def ensure_tags(
        self, tags: Iterable[str], *, allow_create: bool
    ) -> "OrderedDict[str, str]":
        normalized = self.normalize_tags(tags)
        if not normalized:
            return OrderedDict()

        existing = {
            row[0]: row[1]
            for row in self.session.execute(
                select(Tag.name, Tag.id).where(Tag.name.in_(normalized))
            )
        }
        missing = [name for name in normalized if name not in existing]
        if missing:
            if not allow_create:
                raise PermissionError(
                    f"You cannot create tags: {', '.join(sorted(missing))}"
                )
            for name in missing:
                tag = Tag(id=_uuid_str(), name=name)
                self.session.add(tag)
                existing[name] = tag.id

        return OrderedDict((name, existing[name]) for name in normalized)

    def list_tags(self, search: str | None = None, limit: int = 25) -> list[Tag]:
        stmt = select(Tag).order_by(Tag.name).limit(limit)
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(Tag.name.ilike(term))
        return list(self.session.scalars(stmt))

    def entries_with_tag(self, tag_name: str) -> list[Entry]:
        normalized = self.normalize_tags([tag_name])
        if not normalized:
            return []
        stmt = (
            select(Entry)
            .join(EntryTag, EntryTag.entry_id == Entry.id)
            .join(Tag, Tag.id == EntryTag.tag_id)
            .where(Tag.name == normalized[0])
        )
        return list(self.session.scalars(stmt))
