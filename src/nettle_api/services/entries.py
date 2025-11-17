from __future__ import annotations

from collections.abc import Iterable, Mapping

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from nettle_api.models import Entry, EntryAudience, EntryTag, Tag


class EntryService:
    def __init__(self, session: Session):
        self.session = session

    def create_entry(
        self,
        *,
        name: str,
        description: str | None,
        user_id: str,
        timestamp: float,
        icon_urls: Mapping[str, str] | None = None,
        icon_ids: Mapping[str, str] | None = None,
    ) -> Entry:
        entry = Entry(
            name=name,
            description=description,
            created_at=timestamp,
            created_by=user_id,
            last_modified=timestamp,
            last_modified_by=user_id,
        )
        if icon_urls:
            entry.icon_urls = dict(icon_urls)
        if icon_ids:
            entry.icon_ids = dict(icon_ids)

        self.session.add(entry)
        self.session.flush()
        return entry

    def get_entry(self, entry_id: str) -> Entry | None:
        return self.session.get(Entry, entry_id)

    def list_entry_audience_ids(self, entry_id: str) -> list[str]:
        stmt = select(EntryAudience.audience_id).where(
            EntryAudience.entry_id == entry_id
        )
        return sorted(row[0] for row in self.session.execute(stmt))

    def list_entry_tags(self, entry_id: str) -> list[str]:
        stmt = (
            select(Tag.name)
            .join(EntryTag, EntryTag.tag_id == Tag.id)
            .where(EntryTag.entry_id == entry_id)
        )
        return sorted(row[0] for row in self.session.execute(stmt))

    def replace_entry_audiences(
        self, entry: Entry, audience_ids: Iterable[str]
    ) -> list[str]:
        ids = sorted({aud_id for aud_id in audience_ids})
        self.session.execute(
            delete(EntryAudience).where(EntryAudience.entry_id == entry.id)
        )
        for aud_id in ids:
            self.session.add(EntryAudience(entry_id=entry.id, audience_id=aud_id))
        return ids

    def replace_entry_tags(self, entry: Entry, tags: Iterable[str]) -> list[str]:
        unique_tags = sorted(
            {tag.strip() for tag in tags if tag is not None and tag.strip()}
        )
        if not unique_tags:
            self.session.execute(
                delete(EntryTag).where(EntryTag.entry_id == entry.id)
            )
            return []

        tag_ids = {
            row[0]: row[1]
            for row in self.session.execute(
                select(Tag.name, Tag.id).where(Tag.name.in_(unique_tags))
            )
        }

        for name in unique_tags:
            if name in tag_ids:
                continue
            tag = Tag(name=name)
            self.session.add(tag)
            self.session.flush()
            tag_ids[name] = tag.id

        desired_ids = {tag_ids[name] for name in unique_tags}
        current_ids = {
            row[0]
            for row in self.session.execute(
                select(EntryTag.tag_id).where(EntryTag.entry_id == entry.id)
            )
        }

        to_delete = current_ids - desired_ids
        if to_delete:
            self.session.execute(
                delete(EntryTag).where(
                    EntryTag.entry_id == entry.id,
                    EntryTag.tag_id.in_(to_delete),
                )
            )

        to_add = desired_ids - current_ids
        for tag_id in to_add:
            self.session.add(EntryTag(entry_id=entry.id, tag_id=tag_id))

        return unique_tags

    def update_entry(
        self,
        entry: Entry,
        *,
        updated_by: str,
        timestamp: float,
        name: str | None = None,
        description: str | None = None,
        icon_urls: Mapping[str, str] | None = None,
        icon_ids: Mapping[str, str] | None = None,
    ) -> Entry:
        if name:
            entry.name = name
        if description is not None:
            entry.description = description
        if icon_urls is not None:
            entry.icon_urls = dict(icon_urls)
        if icon_ids is not None:
            entry.icon_ids = dict(icon_ids)

        entry.last_modified = timestamp
        entry.last_modified_by = updated_by
        return entry
