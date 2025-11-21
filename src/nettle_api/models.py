from __future__ import annotations

from uuid import uuid4

from sqlalchemy import (
    Boolean,
    ForeignKey,
    JSON,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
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
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    picture: Mapped[str | None] = mapped_column(String, nullable=True)


class ImgurToken(Base):
    __tablename__ = "imgur_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    access_token: Mapped[str] = mapped_column(String, nullable=False, default="")
    refresh_token: Mapped[str] = mapped_column(String, nullable=False, default="")
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=_uuid_str, nullable=False
    )
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Audience(Base):
    __tablename__ = "audiences"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=_uuid_str, nullable=False
    )
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role_id: Mapped[str] = mapped_column(
        String, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )


class RoleAudience(Base):
    __tablename__ = "role_audiences"
    __table_args__ = (UniqueConstraint("role_id", "audience_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[str] = mapped_column(
        String, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    audience_id: Mapped[str] = mapped_column(
        String, ForeignKey("audiences.id", ondelete="CASCADE"), nullable=False
    )


class EntryAudience(Base):
    __tablename__ = "entry_audiences"
    __table_args__ = (UniqueConstraint("entry_id", "audience_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(
        String, ForeignKey("entries.id", ondelete="CASCADE"), nullable=False
    )
    audience_id: Mapped[str] = mapped_column(
        String, ForeignKey("audiences.id", ondelete="CASCADE"), nullable=False
    )


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=_uuid_str, nullable=False
    )
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)


class EntryTag(Base):
    __tablename__ = "entry_tags"
    __table_args__ = (UniqueConstraint("entry_id", "tag_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(
        String, ForeignKey("entries.id", ondelete="CASCADE"), nullable=False
    )
    tag_id: Mapped[str] = mapped_column(
        String, ForeignKey("tags.id", ondelete="CASCADE"), nullable=False
    )
