from __future__ import annotations

from typing import Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from nettle_api.imgur_client import ImgurClient
from nettle_api.models import Entry
from nettle_api.utils import utcnow

from ..deps import CurUser, DBClient, get_imgur
from ..image_utils import make_variants
from ..services.entries import EntryService
from ..services.tags import TagService

# ========== Constants ==================


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DB_ENTRY_VERSION = "0.3.0"
TAG_CREATOR_AUDIENCE = "allow new tags"


# ========== Globals ====================

router = APIRouter()


# ========== Schemas ====================
class EntryOut(BaseModel):
    id: str
    name: str
    description: str
    audience_ids: list[str]
    tags: list[str]
    icon: IconMeta
    created_at: float
    created_by: str
    last_modified: float
    last_modified_by: str


class EntryIn(BaseModel):
    name: str
    description: Optional[str] = None
    audience_ids: list[str]
    tags: list[str] = Field(default_factory=list, max_length=20)


class EntryUp(BaseModel):
    name: Optional[str]
    description: Optional[str] = None
    audience_ids: Optional[list[str]] = None
    tags: Optional[list[str]] = Field(default=None, max_length=20)


class IconMeta(BaseModel):
    urls: Dict[str, str]
    ids: Dict[str, str]


# ========== Helpers ====================


async def handle_icon_upload(imgur: ImgurClient, icon: UploadFile) -> IconMeta:
    if icon.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(400, "Only JPEG, PNG, WEBP allowed.")
    raw = await icon.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image too large (max 5 MB).")
    try:
        variants = make_variants(raw)  # bytes for small/medium/large
    except Exception as e:
        raise HTTPException(400, f"Invalid image: {e}")

    # Upload each variant; collect urls and ids
    urls: Dict[str, str] = {}
    ids: Dict[str, str] = {}
    try:
        for label, v in variants.items():
            filename = (icon.filename or "icon") + f"_{label}{v['ext']}"
            up = await imgur.upload_image(filename, v["bytes"])
            urls[label] = up["link"]
            if up.get("id"):
                ids[label] = up["id"]
            elif up.get("deletehash"):
                ids[label] = up["deletehash"]  # fallback
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"Imgur upload failed: {e.response.text[:200]}")

    return IconMeta(urls=urls, ids=ids)


async def delete_old_imgur_images(imgur: ImgurClient, meta: IconMeta) -> None:
    """Best-effort delete of old variants (if present)."""
    for label, old in meta.ids.items():
        try:
            await imgur.delete_image(old)
        except Exception:
            pass  # TODO: log warning once logger available


def entry_to_schema(
    entry: Entry, audience_ids: list[str], tags: list[str]
) -> EntryOut:
    icon_meta = IconMeta(
        urls=entry.icon_urls or {},
        ids=entry.icon_ids or {},
    )
    return EntryOut(
        id=entry.id,
        name=entry.name,
        description=entry.description or "",
        audience_ids=audience_ids,
        tags=tags,
        icon=icon_meta,
        created_at=entry.created_at,
        created_by=entry.created_by,
        last_modified=entry.last_modified,
        last_modified_by=entry.last_modified_by,
    )


def internal_model_error(model_name: str, exc: ValidationError) -> HTTPException:
    # You can log `exc` separately; here we give the client a structured but safe message
    return HTTPException(
        status_code=500,
        detail={
            "message": f"Stored data for {model_name} is invalid.",
            "errors": exc.errors(),  # Pydantic's structured error format
        },
    )


# ========== Routes ====================


def ensure_assignable_audiences(user: CurUser, requested: list[str]) -> list[str]:
    unique_ids = sorted({aud for aud in requested})
    if not unique_ids:
        raise HTTPException(status_code=400, detail="audience_ids must be provided")
    if user.is_admin:
        return unique_ids
    missing = [aud for aud in unique_ids if aud not in user.audience_ids]
    if missing:
        raise HTTPException(
            status_code=403,
            detail=f"You cannot assign audiences: {', '.join(missing)}",
        )
    return unique_ids


def ensure_user_can_access_entry(user: CurUser, entry_audiences: list[str]) -> None:
    if user.is_admin:
        return
    if not entry_audiences:
        raise HTTPException(status_code=403, detail="Entry has no audience assignments.")
    if not user.audience_ids.intersection(entry_audiences):
        raise HTTPException(status_code=403, detail="You cannot access this entry.")


def ensure_tags_allowed(
    user: CurUser, tags: list[str], db: DBClient
) -> dict[str, str]:
    if not tags:
        return {}
    tag_service = TagService(db)
    allow_create = user.is_admin or (TAG_CREATOR_AUDIENCE in user.audience_names)
    try:
        return tag_service.ensure_tags(tags, allow_create=allow_create)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/new", summary="Insert new entry; optional multi-size icon upload")
async def new_entry(
    user: CurUser,
    # JSON fields (Content-Type: application/json)
    json: EntryIn,
    icon: Optional[UploadFile],
    db: DBClient,
    imgur: ImgurClient = Depends(get_imgur),
):
    """
    - If called with `icon` set, small/medium/large variants are generated,
      uploads all to Imgur (authenticated), deletes previously stored versions,
      and stores the URL map + ids for future delete.
    """
    audience_ids = ensure_assignable_audiences(user, json.audience_ids)

    service = EntryService(db)
    icon_meta: IconMeta | None = None
    if icon is not None:
        icon_meta = await handle_icon_upload(imgur, icon)

    timestamp = utcnow().timestamp()
    entry = service.create_entry(
        name=json.name,
        description=json.description,
        user_id=user.id,
        timestamp=timestamp,
        icon_urls=icon_meta.urls if icon_meta else None,
        icon_ids=icon_meta.ids if icon_meta else None,
    )
    assigned_audiences = service.replace_entry_audiences(entry, audience_ids)
    tag_map = ensure_tags_allowed(user, json.tags, db)
    assigned_tags = service.replace_entry_tags(entry, tag_map)

    try:
        return entry_to_schema(entry, assigned_audiences, assigned_tags)
    except ValidationError as e:
        raise internal_model_error("EntryOut", e)


# I don't want upsert, since I want the db to give me a uuid
@router.put(
    "/update/{entry_id}", summary="Update entry; optional multi-size icon upload"
)
async def update_entry(
    user: CurUser,
    entry_id: str,
    # JSON fields (Content-Type: application/json)
    json: EntryUp,
    icon: Optional[UploadFile],
    db: DBClient,
    imgur: ImgurClient = Depends(get_imgur),
):
    """
    - If called with `icon` set, small/medium/large variants are generated,
      uploads all to Imgur (authenticated), deletes previously stored versions,
      and stores the URL map + ids for future delete.
    """
    service = EntryService(db)
    entry = service.get_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry was not found.")

    entry_audiences = service.list_entry_audience_ids(entry.id)
    entry_tags = service.list_entry_tags(entry.id)
    ensure_user_can_access_entry(user, entry_audiences)

    timestamp = utcnow().timestamp()
    old_icon_meta = IconMeta(
        urls=entry.icon_urls or {},
        ids=entry.icon_ids or {},
    )
    new_icon_meta: IconMeta | None = None
    if icon is not None:
        new_icon_meta = await handle_icon_upload(imgur, icon)

    updated_entry = service.update_entry(
        entry,
        updated_by=user.id,
        timestamp=timestamp,
        name=json.name,
        description=json.description,
        icon_urls=new_icon_meta.urls if new_icon_meta else None,
        icon_ids=new_icon_meta.ids if new_icon_meta else None,
    )

    if json.audience_ids is not None:
        new_audience_ids = ensure_assignable_audiences(user, json.audience_ids)
        entry_audiences = service.replace_entry_audiences(entry, new_audience_ids)
    if json.tags is not None:
        tag_map = ensure_tags_allowed(user, json.tags, db)
        entry_tags = service.replace_entry_tags(entry, tag_map)

    if new_icon_meta and old_icon_meta.ids:
        await delete_old_imgur_images(imgur, old_icon_meta)

    try:
        return entry_to_schema(updated_entry, entry_audiences, entry_tags)
    except ValidationError as e:
        raise internal_model_error("EntryOut", e)
