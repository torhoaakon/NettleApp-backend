from __future__ import annotations

from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorClient

from .settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[attr-defined]


def get_db(request: Request):
    return request.app.state.db  # type: ignore[attr-defined]


def get_mongo_client(request: Request) -> AsyncIOMotorClient:
    return request.app.state.mongo  # type: ignore[attr-defined]
