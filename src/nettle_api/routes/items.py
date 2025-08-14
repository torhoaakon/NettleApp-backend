from __future__ import annotations

import time
from typing import Dict, Optional

import httpx
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from ..image_utils import make_variants

router = APIRouter()


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def now_ms() -> int:
    return int(time.time() * 1000)


class ItemIn(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    owner: Optional[str] = None
    version: Optional[str] = None


@router.put("/items/{item_id}", summary="Upsert item; optional multi-size icon upload")
async def upsert_item(
    request: Request,
    item_id: str,
    # JSON fields (Content-Type: application/json)
    json: Optional[ItemIn] = None,
    # Multipart form fields (when uploading)
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    owner: Optional[str] = Form(None),
    version: Optional[str] = Form(None),
    icon: Optional[UploadFile] = File(None),
):
    """
    - If called with JSON only, updates text fields.
    - If called with multipart + `icon`, generates small/medium/large variants,
      uploads all to Imgur (authenticated), deletes previously stored versions,
      and stores the URL map + ids for future delete.
    """
    db = request.app.state.db
    imgur = request.app.state.imgur  # ImgurClient injected in lifespan
    col = db.items

    existing = await col.find_one({"_id": item_id})
    doc = dict(existing or {"_id": item_id})

    # Merge fields from body
    patch: Dict[str, object] = {}
    if json:
        patch.update(
            {
                k: v
                for k, v in json.model_dump(exclude_unset=True).items()
                if v is not None
            }
        )
    if name is not None:
        patch["name"] = name
    if description is not None:
        patch["description"] = description
    if owner is not None:
        patch["owner"] = owner
    if version is not None:
        patch["version"] = version

    # Handle icon upload (multi-size)
    if icon is not None:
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

        # Best-effort delete of old variants (if present)
        old_meta = doc.get("icon_meta") or {}
        old_ids: Dict[str, str] = (
            old_meta.get("ids", {}) if isinstance(old_meta, dict) else {}
        )
        for label, old in old_ids.items():
            try:
                await imgur.delete_image(old)
            except Exception:
                pass  # log warning

        # Store new URLs + ids
        patch["icon_urls"] = urls
        patch["icon_meta"] = {"ids": ids}  # keep ids so we can delete next time

    # Timestamps
    patch["timestamp"] = f"{time.time():.6f}"
    patch["updated_at"] = now_ms()

    await col.update_one({"_id": item_id}, {"$set": patch}, upsert=True)
    return await col.find_one({"_id": item_id})
