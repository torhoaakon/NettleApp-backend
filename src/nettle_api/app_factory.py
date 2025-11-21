from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .api.routes import entries, tags, user
from .db import SessionLocal, init_db
from .imgur_client import ImgurClient, ImgurTokens
from .models import Audience, ImgurToken, Role, RoleAudience
from .routes import health, roles
from .settings import Settings

DEFAULT_AUDIENCES: list[tuple[str, str]] = [
    ("resident", "Resident-only content"),
    ("woffer", "Work-off resident content"),
    ("visitor", "Visitor-facing content"),
    ("allow new tags", "Allowed to create tags"),
]

DEFAULT_ROLES: list[dict[str, object]] = [
    {
        "name": "admin",
        "description": "Full administrative access",
        "is_admin": True,
        "audiences": "*",
    },
    {
        "name": "resident",
        "description": "Resident role with standard access",
        "is_admin": False,
        "audiences": ["resident", "allow new tags"],
    },
    {
        "name": "woffer",
        "description": "Work-off resident role",
        "is_admin": False,
        "audiences": ["woffer"],
    },
    {
        "name": "visitor",
        "description": "Visitor/read-only role",
        "is_admin": False,
        "audiences": ["visitor"],
    },
]


def _load_or_seed_tokens(settings: Settings) -> ImgurTokens:
    """Load Imgur tokens from SQLite, or seed them from settings."""
    with SessionLocal() as session:
        token = session.get(ImgurToken, 1)
        if token:
            tokens = ImgurTokens(token.access_token, token.refresh_token)
            tokens.updated_at = token.updated_at
            return tokens

    access = settings.imgur.access_token or ""
    refresh = settings.imgur.refresh_token or ""
    tokens = ImgurTokens(access, refresh)

    with SessionLocal() as session:
        session.merge(
            ImgurToken(
                id=1,
                access_token=tokens.access_token,
                refresh_token=tokens.refresh_token,
                updated_at=tokens.updated_at,
            )
        )
        session.commit()

    return tokens


def _save_tokens(tokens: ImgurTokens) -> None:
    with SessionLocal() as session:
        token = session.get(ImgurToken, 1)
        if not token:
            token = ImgurToken(id=1)
            session.add(token)
        token.access_token = tokens.access_token
        token.refresh_token = tokens.refresh_token
        token.updated_at = tokens.updated_at
        session.commit()


def _seed_roles_and_audiences() -> None:
    with SessionLocal() as session:
        audience_map = {
            aud.name: aud for aud in session.execute(select(Audience)).scalars()
        }
        for name, description in DEFAULT_AUDIENCES:
            audience = audience_map.get(name)
            if not audience:
                audience = Audience(name=name, description=description)
                session.add(audience)
                session.flush()
                audience_map[name] = audience
            elif description and audience.description != description:
                audience.description = description

        role_map = {role.name: role for role in session.execute(select(Role)).scalars()}
        for cfg in DEFAULT_ROLES:
            name = cfg["name"]
            description = cfg.get("description")
            is_admin = bool(cfg.get("is_admin"))
            role = role_map.get(name)
            if not role:
                role = Role(
                    name=name,
                    description=description,
                    is_admin=is_admin,
                )
                session.add(role)
                session.flush()
                role_map[name] = role
            else:
                role.is_admin = is_admin
                if description and role.description != description:
                    role.description = description

            desired = cfg.get("audiences")
            desired_ids: set[str]
            if desired == "*":
                desired_ids = {aud.id for aud in audience_map.values()}
            else:
                desired_ids = {
                    audience_map[aud_name].id
                    for aud_name in (desired or [])
                    if aud_name in audience_map
                }

            if not desired_ids:
                continue

            existing_ids = {
                row[0]
                for row in session.execute(
                    select(RoleAudience.audience_id).where(
                        RoleAudience.role_id == role.id
                    )
                )
            }
            missing = desired_ids - existing_ids
            for audience_id in missing:
                session.add(RoleAudience(role_id=role.id, audience_id=audience_id))

        session.commit()


def create_app(settings: Settings) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        init_db()

        tokens = _load_or_seed_tokens(settings)
        _seed_roles_and_audiences()

        assert settings.imgur is not None, "Please set imgur settings, they are missing"
        assert (
            settings.imgur.client_id is not None
        ), "Please set imgur settings, 'client_id' missing"
        assert (
            settings.imgur.client_secret is not None
        ), "Please set imgur settings, 'client_secret' missing"

        app.state.imgur = ImgurClient(
            base_url=str(settings.imgur.base_url),
            client_id=settings.imgur.client_id,
            client_secret=settings.imgur.client_secret,
            tokens=tokens,
            save_tokens=_save_tokens,
        )

        try:
            yield
        finally:
            pass

    app = FastAPI(lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_router = APIRouter(prefix="/api")

    api_router.include_router(health.router, prefix="/health")
    api_router.include_router(entries.router, prefix="/entries")
    api_router.include_router(roles.router, prefix="/roles")
    api_router.include_router(user.router, prefix="/user")
    api_router.include_router(tags.router)

    app.include_router(api_router)

    return app
