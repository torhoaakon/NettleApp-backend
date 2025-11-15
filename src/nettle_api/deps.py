from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from sqlalchemy.orm import Session

from nettle_api.db import get_session
from nettle_api.imgur_client import ImgurClient

from .settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[attr-defined]


def get_mongo_client(request: Request) -> AsyncIOMotorClient:
    return request.app.state.mongo  # type: ignore[attr-defined]


def get_db(request: Request) -> AsyncIOMotorDatabase:
    return request.app.state.db  # type: ignore[attr-defined]


def get_sql_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_imgur(request: Request) -> ImgurClient:
    return request.app.state.imgur


DBClient = Annotated[Session, Depends(get_sql_db)]
