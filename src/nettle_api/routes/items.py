import httpx
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from ..imgur_client import ImgurClient

router = APIRouter()


@router.put("/items/{item_id}")
async def upsert_item(
    request: Request,
    item_id: str,
    name: str | None = Form(None),
    description: str | None = Form(None),
    owner: str | None = Form(None),
    version: str | None = Form(None),
    icon: UploadFile | None = File(None),
):
    db = request.app.state.db
    imgur: ImgurClient = request.app.state.imgur

    existing = await db.items.find_one({"_id": item_id})
    doc = dict(existing or {"_id": item_id})

    # Field updates…
    update = {}
    if name is not None:
        update["name"] = name
    if description is not None:
        update["description"] = description
    if owner is not None:
        update["owner"] = owner
    if version is not None:
        update["version"] = version

    # Icon handling
    if icon is not None:
        content = await icon.read()
        # Upload to account (uses Bearer token; refreshes if needed)
        try:
            uploaded = await imgur.upload_image(icon.filename or "icon.png", content)
        except httpx.HTTPStatusError as e:
            raise HTTPException(502, f"Imgur upload failed: {e.response.text[:200]}")

        # Delete old icon (best-effort). You can use id *or* deletehash.
        old_id = doc.get("icon_id")
        old_deletehash = doc.get("icon_deletehash")
        try:
            if old_id:
                await imgur.delete_image(old_id)
            elif old_deletehash:
                await imgur.delete_image(old_deletehash)
        except Exception:
            pass  # log warning

        update["icon_url"] = uploaded["link"]
        update["icon_id"] = uploaded.get("id")  # authenticated id
        update["icon_deletehash"] = uploaded.get("deletehash")

    # Timestamps
    from time import time

    update["timestamp"] = f"{time():.6f}"
    update["updated_at"] = int(time() * 1000)

    await db.items.update_one({"_id": item_id}, {"$set": update}, upsert=True)
    return await db.items.find_one({"_id": item_id})
