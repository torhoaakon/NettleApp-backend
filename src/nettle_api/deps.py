from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from nettle_api.db import get_session
from nettle_api.imgur_client import ImgurClient

from .settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[attr-defined]


def get_sql_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_imgur(request: Request) -> ImgurClient:
    return request.app.state.imgur


DBClient = Annotated[Session, Depends(get_sql_db)]
