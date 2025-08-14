from contextlib import asynccontextmanager

from fastapi import FastAPI
from motor.motor_asyncio import AsyncIOMotorClient

from nettle_api.routes import docs, health

from .settings import Settings


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings

        mongo_uri = settings.secrets.mongo.uri
        client = AsyncIOMotorClient(mongo_uri)
        app.state.mongo = client
        app.state.db = client[settings.mongo.db_name]
        try:
            yield
        finally:
            client.close()

    app = FastAPI(lifespan=lifespan)

    app.include_router(health.router, prefix="/api")
    app.include_router(docs.router, prefix="/api")

    return app
