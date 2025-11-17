from __future__ import annotations

import pytest
from sqlalchemy import select

from nettle_api.models import Entry, EntryTag, Tag
from nettle_api.services.entries import EntryService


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


def fetch_entry_tag_links(session, entry_id: str) -> list[tuple[int, str]]:
    rows = session.execute(
        select(EntryTag.id, EntryTag.tag_id).where(EntryTag.entry_id == entry_id)
    )
    return sorted(rows.all())


def test_replace_entry_tags_deduplicates_and_sorts(session, entry):
    service = EntryService(session)

    tags = service.replace_entry_tags(
        entry,
        ["blåbær", "Straße-42", "blåbær", " summer ", None, ""],
    )
    session.flush()

    assert tags == ["Straße-42", "blåbær", "summer"]

    stored = fetch_entry_tag_links(session, entry.id)
    assert len(stored) == 3
    assert session.execute(select(Tag).where(Tag.name == "summer")).scalar_one()


def test_replace_entry_tags_only_updates_deltas(session, entry):
    service = EntryService(session)

    service.replace_entry_tags(entry, ["alpha", "beta"])
    session.flush()
    first_links = fetch_entry_tag_links(session, entry.id)

    # Replacing with the same set (different order) should not create/delete rows
    service.replace_entry_tags(entry, ["beta", "alpha"])
    session.flush()
    second_links = fetch_entry_tag_links(session, entry.id)
    assert first_links == second_links

    # Adding a new tag drops/adds only the delta
    service.replace_entry_tags(entry, ["alpha", "gamma"])
    session.flush()
    third_links = fetch_entry_tag_links(session, entry.id)
    assert len(third_links) == 2
    tag_names = sorted(row.name for row in session.execute(select(Tag)).scalars())
    assert tag_names == ["alpha", "beta", "gamma"]


def test_replace_entry_tags_validates_input(session, entry):
    service = EntryService(session)

    with pytest.raises(ValueError):
        service.replace_entry_tags(entry, ["invalid!"])

    with pytest.raises(ValueError):
        service.replace_entry_tags(entry, ["x" * 101])
