from dotenv import load_dotenv

load_dotenv()

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from nettle_api.api.routes import user

from .db import SessionLocal, init_db
from .imgur_client import ImgurClient, ImgurTokens
from .models import ImgurToken
from .routes import entries, health
from .settings import Settings


def _load_or_seed_tokens(settings: Settings) -> ImgurTokens:
    """Load Imgur tokens from SQLite, or seed them from settings."""
    with SessionLocal() as session:
        token = session.get(ImgurToken, 1)
        if token:
            tokens = ImgurTokens(token.access_token, token.refresh_token)
            tokens.updated_at = token.updated_at
            return tokens

    src = settings.secrets.imgur if settings.secrets else settings.imgur
    access = src.access_token or ""
    refresh = src.refresh_token or ""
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


def create_app(settings: Settings) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        init_db()

        tokens = _load_or_seed_tokens(settings)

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

    api_router = APIRouter(prefix="/api")

    api_router.include_router(health.router, prefix="/health")
    api_router.include_router(entries.router, prefix="/entries")
    api_router.include_router(user.router, prefix="/user")

    app.include_router(api_router)

    return app
