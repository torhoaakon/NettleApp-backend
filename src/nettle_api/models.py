from __future__ import annotations

from uuid import uuid4

from sqlalchemy import JSON, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def _uuid_str() -> str:
    return str(uuid4())


class Entry(Base):
    __tablename__ = "entries"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=_uuid_str, nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon_urls: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    icon_ids: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[float] = mapped_column(Float, nullable=False)
    created_by: Mapped[str] = mapped_column(String, nullable=False)
    last_modified: Mapped[float] = mapped_column(Float, nullable=False)
    last_modified_by: Mapped[str] = mapped_column(String, nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("auth_provider", "auth_subject"),)

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=_uuid_str, nullable=False
    )
    auth_provider: Mapped[str] = mapped_column(String, nullable=False)
    auth_subject: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str | None] = mapped_column(String, nullable=True)


class ImgurToken(Base):
    __tablename__ = "imgur_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    access_token: Mapped[str] = mapped_column(String, nullable=False, default="")
    refresh_token: Mapped[str] = mapped_column(String, nullable=False, default="")
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
