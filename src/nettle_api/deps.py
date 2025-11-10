from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from nettle_api.imgur_client import ImgurClient

from .settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[attr-defined]


def get_db(request: Request) -> AsyncIOMotorDatabase:
    return request.app.state.db  # type: ignore[attr-defined]


def get_mongo_client(request: Request) -> AsyncIOMotorClient:
    return request.app.state.mongo  # type: ignore[attr-defined]


def get_imgur(request: Request) -> ImgurClient:
    return request.app.state.imgur


DBClient = Annotated[AsyncIOMotorDatabase, Depends(get_db)]
