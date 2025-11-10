from __future__ import annotations

import time
from datetime import datetime
from typing import Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, ValidationError
from pymongo.results import InsertOneResult, UpdateResult

from nettle_api.imgur_client import ImgurClient
from nettle_api.users import CurUser
from nettle_api.utils import utcnow

from ..deps import DBClient, get_db, get_imgur
from ..image_utils import make_variants

# ========== Constants ==================


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DB_ENTRY_VERSION = "0.2.6"


def now_ms() -> int:
    return int(time.time() * 1000)


# ========== Globals ====================

router = APIRouter()


# ========== Schemas ====================
class EntryOut(BaseModel):
    id: str
    name: str
    description: str
    icon: IconMeta
    created_at: float
    created_by: str
    last_modified: float
    last_modified_by: str


class EntryIn(BaseModel):
    name: str
    description: Optional[str] = None


class EntryUp(BaseModel):
    name: Optional[str]
    description: Optional[str] = None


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


async def delete_old_imgur_images(imgur: ImgurClient, meta: IconMeta):

    raise Exception("Not yet implemented")

    # Best-effort delete of old variants (if present)
    old_meta = doc.get("icon_meta") or {}
    old_ids: Dict[str, str] = (
        old_meta.get("ids", {}) if isinstance(old_meta, dict) else {}
    )

    for label, old in meta.ids.items():
        try:
            await imgur.delete_image(old)
        except Exception:
            pass  # log warning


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


@router.put("/new", summary="Insert new entry; optional multi-size icon upload")
async def new_entry(
    user: CurUser,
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
    col = db.entries

    entry_doc = {}

    # Handle icon upload (multi-size)
    if icon is not None:
        icon_meta = await handle_icon_upload(imgur, icon)

        # Store new URLs + ids
        # patch["icon_urls"] = urls
        # patch["icon_meta"] = {"ids": ids}  # keep ids so we can delete next time
        entry_doc["icon"] = icon_meta

    entry_doc["name"] = json.name
    entry_doc["description"] = json.description
    entry_doc["created_at"] = utcnow().timestamp()
    entry_doc["created_by"] = user.id
    entry_doc["last_modified"] = utcnow().timestamp()
    entry_doc["last_modified_by"] = user.id

    res: InsertOneResult = await col.insert_one({"$set": entry_doc})
    entry_doc["id"] = str(res.inserted_id)

    try:
        return EntryOut(**entry_doc)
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
    col = db.entries

    doc = await col.find_one({"_id": entry_id})
    if not doc:
        raise HTTPException(status_code=500, detail="Entry was not found.")

    # TODO: Check whether the user is authorized for this change

    # Merge fields from body
    patch = {}

    patch["last_modified"] = now_ms()
    patch["last_modified_by"] = user.id

    if json.name:
        patch["name"] = json.name
    if json.description:
        patch["description"] = json.description

    doc |= patch

    # Handle icon upload (multi-size)
    if icon is not None:
        icon_meta: IconMeta = await handle_icon_upload(imgur, icon)
        doc["icon"] = patch["icon"] = icon_meta

        old_meta = doc.get("icon")
        if old_meta is not None:
            await delete_old_imgur_images(imgur, IconMeta.model_validate_json(old_meta))

    _: UpdateResult = await col.update_one(
        {"_id": entry_id}, {"$set": patch}, upsert=True
    )

    try:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        return EntryOut(**doc)
    except ValidationError as e:
        raise internal_model_error("EntryOut", e)
