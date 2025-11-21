from sqlalchemy import select

from nettle_api.models import Role, UserRole
from nettle_api.services.roles import RoleService
from nettle_api.services.users import UserService


def test_list_users_filters_by_role_and_search(session):
    user_service = UserService(session)
    role_service = RoleService(session)

    role = role_service.session.merge(Role(name="resident", is_admin=False))
    other_role = role_service.session.merge(Role(name="visitor", is_admin=False))
    session.flush()

    alice = user_service.create_user(
        provider="auth0", subject="auth0|alice", email="alice@example.com"
    )
    bob = user_service.create_user(
        provider="auth0", subject="auth0|bob", email="bob@example.com"
    )
    session.add_all(
        [
            UserRole(user_id=alice.id, role_id=role.id),
            UserRole(user_id=bob.id, role_id=other_role.id),
        ]
    )
    session.commit()

    by_role = user_service.list_users(role_id=role.id)
    assert [u.id for u in by_role] == [alice.id]

    by_search = user_service.list_users(search="bob")
    assert [u.id for u in by_search] == [bob.id]

    assert user_service.count_users() == 2
    assert user_service.count_users(role_id=role.id) == 1
    assert user_service.count_users(search="alice") == 1


def test_roles_by_user_ids_maps_roles(session):
    user_service = UserService(session)
    role_service = RoleService(session)

    admin_role = role_service.session.merge(Role(name="admin", is_admin=True))
    resident_role = role_service.session.merge(Role(name="resident", is_admin=False))
    session.flush()

    carol = user_service.create_user(
        provider="auth0", subject="auth0|carol", email="carol@example.com"
    )
    dave = user_service.create_user(
        provider="auth0", subject="auth0|dave", email="dave@example.com"
    )

    session.add_all(
        [
            UserRole(user_id=carol.id, role_id=admin_role.id),
            UserRole(user_id=carol.id, role_id=resident_role.id),
            UserRole(user_id=dave.id, role_id=resident_role.id),
        ]
    )
    session.commit()

    mapping = role_service.roles_by_user_ids([carol.id, dave.id])
    assert {r.name for r in mapping[carol.id]} == {"admin", "resident"}
    assert {r.name for r in mapping[dave.id]} == {"resident"}


def test_assign_role_is_idempotent(session):
    user_service = UserService(session)
    role_service = RoleService(session)

    role = role_service.session.merge(Role(name="resident", is_admin=False))
    session.flush()

    erin = user_service.create_user(
        provider="auth0", subject="auth0|erin", email="erin@example.com"
    )

    role_service.assign_role_to_user(user_id=erin.id, role_id=role.id)
    # Second call should not duplicate the membership.
    role_service.assign_role_to_user(user_id=erin.id, role_id=role.id)
    session.commit()

    membership_count = session.execute(
        select(Role.id).join(UserRole, Role.id == UserRole.role_id).where(
            UserRole.user_id == erin.id
        )
    ).all()
    assert len(membership_count) == 1


def test_remove_role_from_user(session):
    user_service = UserService(session)
    role_service = RoleService(session)

    role = role_service.session.merge(Role(name="resident", is_admin=False))
    session.flush()

    frank = user_service.create_user(
        provider="auth0", subject="auth0|frank", email="frank@example.com"
    )

    role_service.assign_role_to_user(user_id=frank.id, role_id=role.id)
    removed = role_service.remove_role_from_user(user_id=frank.id, role_id=role.id)
    session.commit()

    assert removed is True
    remaining = role_service.get_roles_for_user(frank.id)
    assert remaining == []
