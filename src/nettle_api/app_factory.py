from dotenv import load_dotenv

load_dotenv()

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from motor.motor_asyncio import AsyncIOMotorClient

from nettle_api.api.routes import user

from .db import init_db
from .imgur_client import ImgurClient, ImgurTokens
from .routes import docs, entries, health
from .settings import Settings


def create_app(settings: Settings) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        init_db()

        mongo_uri = settings.secrets.mongo.uri
        client = AsyncIOMotorClient(mongo_uri)

        app.state.mongo = client
        app.state.db = client[settings.mongo.db_name]

        # Load tokens (prefer DB over settings so refreshes persist)
        tokens_doc = await app.state.db.secrets.find_one({"_id": "imgur_tokens"})
        if tokens_doc and tokens_doc.get("access_token"):
            tokens = ImgurTokens(
                tokens_doc["access_token"], tokens_doc["refresh_token"]
            )
        else:
            tokens = ImgurTokens(
                settings.secrets.imgur.access_token or "",
                settings.secrets.imgur.refresh_token or "",
            )

        async def save_tokens(t: ImgurTokens):
            await app.state.db.secrets.update_one(
                {"_id": "imgur_tokens"},
                {
                    "$set": {
                        "access_token": t.access_token,
                        "refresh_token": t.refresh_token,
                        "updated_at": t.updated_at,
                    }
                },
                upsert=True,
            )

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
            save_tokens=save_tokens,
        )

        try:
            yield
        finally:
            client.close()

    app = FastAPI(lifespan=lifespan)

    api_router = APIRouter(prefix="/api")

    api_router.include_router(health.router, prefix="/health")
    api_router.include_router(docs.router, prefix="/docs")
    api_router.include_router(entries.router, prefix="/entries")
    api_router.include_router(user.router, prefix="/user")

    app.include_router(api_router)

    return app
