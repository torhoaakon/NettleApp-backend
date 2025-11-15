from __future__ import annotations

from nettle_api.services.entries import EntryService
from nettle_api.services.users import UserService


def test_entry_service_create_and_update(session):
    service = EntryService(session)
    entry = service.create_entry(
        name="Test Entry",
        description="Initial desc",
        user_id="user-1",
        timestamp=123.0,
        icon_urls={"small": "s-url"},
        icon_ids={"small": "s-id"},
    )

    assert entry.id
    assert entry.name == "Test Entry"
    assert entry.icon_urls == {"small": "s-url"}

    fetched = service.get_entry(entry.id)
    assert fetched is entry

    updated = service.update_entry(
        entry,
        updated_by="user-2",
        timestamp=456.0,
        name="Updated Name",
        description="Updated desc",
        icon_urls={"large": "l-url"},
        icon_ids={"large": "l-id"},
    )

    assert updated.name == "Updated Name"
    assert updated.description == "Updated desc"
    assert updated.last_modified == 456.0
    assert updated.last_modified_by == "user-2"
    assert updated.icon_urls == {"large": "l-url"}
    assert updated.icon_ids == {"large": "l-id"}


def test_user_service_create_and_lookup(session):
    service = UserService(session)
    user = service.create_user(provider="auth0", subject="abc123", email="a@example.com")

    assert user.id
    assert user.email == "a@example.com"

    by_auth = service.get_by_auth("auth0", "abc123")
    assert by_auth is user

    by_id = service.get_by_id(user.id)
    assert by_id is user

    # Simulate email refresh similar to dependency logic
    user.email = "new@example.com"
    session.commit()

    refreshed = service.get_by_id(user.id)
    assert refreshed.email == "new@example.com"
