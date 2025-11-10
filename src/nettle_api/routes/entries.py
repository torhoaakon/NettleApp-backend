from __future__ import annotations

import time
from typing import Dict, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel
from pymongo.results import UpdateResult

from nettle_api.imgur_client import ImgurClient

from ..deps import get_db, get_imgur
from ..image_utils import make_variants

# ========== Constants ==================


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DB_ENTRY_VERSION = "0.2.6"


def now_ms() -> int:
    return int(time.time() * 1000)


# ========== Globals ====================

router = APIRouter()
UserId = str


# ========== Schemas ====================
class EntryIn(BaseModel):
    name: str
    description: Optional[str] = None
    owner: UserId


class EntryUp(BaseModel):
    name: Optional[str]
    description: Optional[str] = None
    owner: UserId  # This one is quesnable


# @dataclass(init=True)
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


# ========== Routes ====================

# @router.put("/new_entry", summary="Insert entry; optional multi-size icon upload")
# async def insert_entry(
#     request: Request,
#     json: Annotated[EntryIn, Body()],
#     icon: Optional[UploadFile],
# ):
#     pass


# I don't want upsert, since I want the db to give me a uuid
@router.put(
    "/update/{entry_id}", summary="Update entry; optional multi-size icon upload"
)
async def update_entry(
    request: Request,
    entry_id: str,
    # JSON fields (Content-Type: application/json)
    json: EntryUp,
    icon: Optional[UploadFile],
):
    """
    - If called with `icon` set, small/medium/large variants are generated,
      uploads all to Imgur (authenticated), deletes previously stored versions,
      and stores the URL map + ids for future delete.
    """
    col = get_db(request).entries
    imgur = get_imgur(request)

    existing = await col.find_one({"_id": entry_id})
    if not existing:
        raise HTTPException(status_code=500, detail="Entry was not found.")

    doc = dict(existing or {"_id": entry_id})

    # Merge fields from body
    patch: Dict[str, object] = {}

    # Handle icon upload (multi-size)
    if icon is not None:
        icon_meta = await handle_icon_upload(imgur, icon)

        # Store new URLs + ids
        # patch["icon_urls"] = urls
        # patch["icon_meta"] = {"ids": ids}  # keep ids so we can delete next time
        patch["icon"] = icon_meta
        print(icon_meta)

        old_meta = doc.get("icon")
        if old_meta is not None:
            await delete_old_imgur_images(imgur, IconMeta.model_validate_json(old_meta))

    # Timestamps
    patch["timestamp"] = f"{time.time():.6f}"
    patch["updated_at"] = now_ms()

    update_res: UpdateResult = await col.update_one(
        {"_id": entry_id}, {"$set": patch}, upsert=True
    )
    return await col.find_one({"_id": entry_id})
