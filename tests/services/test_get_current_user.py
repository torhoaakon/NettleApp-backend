from nettle_api.deps import get_current_user
from nettle_api.models import Audience, Role, RoleAudience, UserRole
from nettle_api.services.roles import RoleService
from nettle_api.services.users import UserService


def test_get_current_user_creates_and_updates_profile(session):
    user_service = UserService(session)

    claims = {
        "sub": "auth0|abc123",
        "email": "one@example.com",
        "name": "One User",
        "picture": "http://example.com/pic1.png",
    }

    ctx = get_current_user(service=user_service, claims=claims)
    assert ctx.user.email == "one@example.com"
    assert ctx.user.name == "One User"
    assert ctx.user.picture == "http://example.com/pic1.png"

    # Updated claims should refresh stored profile fields.
    updated_claims = {
        "sub": "auth0|abc123",
        "email": "two@example.com",
        "name": "Two User",
        "picture": "http://example.com/pic2.png",
    }
    ctx2 = get_current_user(service=user_service, claims=updated_claims)
    assert ctx2.user.email == "two@example.com"
    assert ctx2.user.name == "Two User"
    assert ctx2.user.picture == "http://example.com/pic2.png"


def test_get_current_user_populates_roles_and_audiences(session):
    user_service = UserService(session)
    role_service = RoleService(session)

    audience = Audience(name="resident", description="Resident")
    role = Role(name="admin", is_admin=True)
    session.add_all([audience, role])
    session.flush()
    session.add(RoleAudience(role_id=role.id, audience_id=audience.id))
    session.commit()

    claims = {"sub": "auth0|xyz", "email": "role@example.com"}
    ctx = get_current_user(service=user_service, claims=claims)

    # Assign role after initial creation, then re-fetch to populate context.
    session.add(UserRole(user_id=ctx.user.id, role_id=role.id))
    session.commit()

    ctx_with_role = get_current_user(service=user_service, claims=claims)
    assert ctx_with_role.is_admin is True
    assert "resident" in ctx_with_role.audience_names
