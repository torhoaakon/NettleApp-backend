from __future__ import annotations

import pytest
from sqlalchemy import select

from nettle_api.models import Entry, EntryTag, Tag
from nettle_api.services.entries import EntryService
from nettle_api.services.tags import TagService


@pytest.fixture()
def entry(session):
    service = EntryService(session)
    entry = service.create_entry(
        name="Tagged Entry",
        description=None,
        user_id="user-1",
        timestamp=0.0,
    )
    session.flush()
    return entry


@pytest.fixture()
def tag_service(session) -> TagService:
    return TagService(session)


def fetch_entry_tag_links(session, entry_id: str) -> list[tuple[int, str]]:
    rows = session.execute(
        select(EntryTag.id, EntryTag.tag_id).where(EntryTag.entry_id == entry_id)
    )
    return sorted(rows.all())


def test_replace_entry_tags_deduplicates_and_sorts(session, entry, tag_service):
    service = EntryService(session)

    tag_map = tag_service.ensure_tags(
        ["blåbær", "Straße-42", "blåbær", " summer ", None, ""], allow_create=True
    )
    tags = service.replace_entry_tags(entry, tag_map)
    session.flush()

    assert tags == ["Straße-42", "blåbær", "summer"]

    stored = fetch_entry_tag_links(session, entry.id)
    assert len(stored) == 3
    assert session.execute(select(Tag).where(Tag.name == "summer")).scalar_one()


def test_replace_entry_tags_only_updates_deltas(session, entry, tag_service):
    service = EntryService(session)

    tag_map = tag_service.ensure_tags(["alpha", "beta"], allow_create=True)
    service.replace_entry_tags(entry, tag_map)
    session.flush()
    first_links = fetch_entry_tag_links(session, entry.id)

    # Replacing with the same set (different order) should not create/delete rows
    service.replace_entry_tags(
        entry, tag_service.ensure_tags(["beta", "alpha"], allow_create=False)
    )
    session.flush()
    second_links = fetch_entry_tag_links(session, entry.id)
    assert first_links == second_links

    # Adding a new tag drops/adds only the delta
    service.replace_entry_tags(
        entry, tag_service.ensure_tags(["alpha", "gamma"], allow_create=True)
    )
    session.flush()
    third_links = fetch_entry_tag_links(session, entry.id)
    assert len(third_links) == 2
    tag_names = sorted(row.name for row in session.execute(select(Tag)).scalars())
    assert tag_names == ["alpha", "beta", "gamma"]


def test_tag_service_validates_and_permission(session, entry, tag_service):
    service = EntryService(session)

    with pytest.raises(ValueError):
        tag_service.ensure_tags(["invalid!"], allow_create=True)

    with pytest.raises(ValueError):
        tag_service.ensure_tags(["x" * 101], allow_create=True)

    tag_service.ensure_tags(["allowed"], allow_create=True)
    session.flush()
    with pytest.raises(PermissionError):
        tag_service.ensure_tags(["new-tag"], allow_create=False)

    tag_map = tag_service.ensure_tags(["allowed"], allow_create=False)
    replaced = service.replace_entry_tags(entry, tag_map)
    assert replaced == ["allowed"]


def test_tag_service_list_and_filter(session, tag_service):
    tag_service.ensure_tags(["alpha", "beta", "blåbær"], allow_create=True)
    session.flush()

    names = [tag.name for tag in tag_service.list_tags()]
    assert names == ["alpha", "beta", "blåbær"]

    filtered = [tag.name for tag in tag_service.list_tags(search="bær")]
    assert filtered == ["blåbær"]
