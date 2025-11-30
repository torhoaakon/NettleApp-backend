from __future__ import annotations

from enum import StrEnum
from typing import Dict, Mapping, Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError

from ...deps import CurUser, DBClient, get_imgur
from ...image_utils import make_variants
from ...imgur_client import ImgurClient
from ...models import Entry, User
from ...services.entries import EntryService
from ...services.tags import TagService
from ...services.users import UserService
from ...utils import utcnow

router = APIRouter(tags=["entries"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DB_ENTRY_VERSION = "0.3.0"
TAG_CREATOR_AUDIENCE = "allow new tags"


class EntryUser(BaseModel):
    id: str
    name: str | None = None
    email: str | None = None
    picture: str | None = None


class EntryOut(BaseModel):
    id: str
    name: str
    description: str
    audience_ids: list[str]
    tags: list[str]
    icon: "IconMeta"
    created_at: float
    created_by: EntryUser
    last_modified: float
    last_modified_by: EntryUser


class EntrySort(StrEnum):
    UPDATED = "updated"
    CREATED = "created"


class SortDirection(StrEnum):
    ASC = "asc"
    DESC = "desc"


class EntryIn(BaseModel):
    name: str
    description: Optional[str] = None
    audience_ids: list[str]
    tags: list[str] = Field(default_factory=list)


class EntryUp(BaseModel):
    name: Optional[str]
    description: Optional[str] = None
    audience_ids: Optional[list[str]] = None
    tags: Optional[list[str]] = None


class IconMeta(BaseModel):
    urls: Dict[str, str]
    ids: Dict[str, str]


async def handle_icon_upload(imgur: ImgurClient, icon: UploadFile) -> IconMeta:
    if icon.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(400, "Only JPEG, PNG, WEBP allowed.")
    raw = await icon.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image too large (max 5 MB).")
    try:
        variants = make_variants(raw)
    except Exception as e:
        raise HTTPException(400, f"Invalid image: {e}")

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
                ids[label] = up["deletehash"]
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"Imgur upload failed: {e.response.text[:200]}")

    return IconMeta(urls=urls, ids=ids)


async def delete_old_imgur_images(imgur: ImgurClient, meta: IconMeta) -> None:
    for label, old in meta.ids.items():
        try:
            await imgur.delete_image(old)
        except Exception:
            pass


def user_summary(user_id: str, users: Mapping[str, User] | None) -> EntryUser:
    if users and user_id in users:
        user = users[user_id]
        name = user.name or user.email or user.auth_subject
        return EntryUser(
            id=user.id,
            name=name,
            email=user.email,
            picture=user.picture,
        )
    return EntryUser(id=user_id)


def entry_to_schema(
    entry: Entry,
    audience_ids: list[str],
    tags: list[str],
    users: Mapping[str, User] | None = None,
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
        created_by=user_summary(entry.created_by, users),
        last_modified=entry.last_modified,
        last_modified_by=user_summary(entry.last_modified_by, users),
    )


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
        raise HTTPException(
            status_code=403, detail="Entry has no audience assignments."
        )
    if not user.audience_ids.intersection(entry_audiences):
        raise HTTPException(status_code=403, detail="You cannot access this entry.")


def ensure_tags_allowed(user: CurUser, tags: list[str], db: DBClient) -> dict[str, str]:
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


def parse_entry_payload(raw: str, model_cls):
    try:
        return model_cls.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.errors())


@router.get("", summary="List entries")
def list_entries(
    user: CurUser,
    db: DBClient,
    search: str | None = None,
    tags: str | None = None,
    sort: EntrySort = EntrySort.UPDATED,
    direction: SortDirection = SortDirection.DESC,
):
    tag_filter = [t.strip() for t in (tags or "").split(",") if t.strip()]
    entry_service = EntryService(db)
    entries = entry_service.search_entries(
        search=search,
        tag_names=tag_filter,
        audience_ids=user.audience_ids,
        is_admin=user.is_admin,
        sort_by=sort.value,
        descending=direction == SortDirection.DESC,
    )
    tag_service = TagService(db)
    all_tags = [tag.name for tag in tag_service.list_tags()]
    user_service = UserService(db)

    user_ids: set[str] = set()
    for entry in entries:
        user_ids.add(entry.created_by)
        user_ids.add(entry.last_modified_by)
    user_map = user_service.users_by_ids(user_ids) if user_ids else {}

    results = []
    for entry in entries:
        audience_ids = entry_service.list_entry_audience_ids(entry.id)
        if not user.is_admin and not user.audience_ids.intersection(audience_ids):
            continue
        tags_for_entry = entry_service.list_entry_tags(entry.id)
        try:
            results.append(
                entry_to_schema(entry, audience_ids, tags_for_entry, user_map)
            )
        except ValidationError as e:
            raise HTTPException(status_code=500, detail=e.errors())

    return {"entries": results, "all_tags": all_tags}


@router.put("/new", summary="Insert new entry; optional multi-size icon upload")
async def new_entry(
    user: CurUser,
    db: DBClient,
    payload: str = Form(...),
    icon: Optional[UploadFile] = File(None),
    imgur: ImgurClient = Depends(get_imgur),
):
    payload_model = parse_entry_payload(payload, EntryIn)
    audience_ids = ensure_assignable_audiences(user, payload_model.audience_ids)

    service = EntryService(db)
    icon_meta: IconMeta | None = None
    if icon is not None:
        icon_meta = await handle_icon_upload(imgur, icon)

    timestamp = utcnow().timestamp()
    entry = service.create_entry(
        name=payload_model.name,
        description=payload_model.description,
        user_id=user.id,
        timestamp=timestamp,
        icon_urls=icon_meta.urls if icon_meta else None,
        icon_ids=icon_meta.ids if icon_meta else None,
    )
    assigned_audiences = service.replace_entry_audiences(entry, audience_ids)
    tag_map = ensure_tags_allowed(user, payload_model.tags, db)
    assigned_tags = service.replace_entry_tags(entry, tag_map)

    try:
        return entry_to_schema(
            entry, assigned_audiences, assigned_tags, {user.id: user.user}
        )
    except ValidationError as e:
        raise HTTPException(status_code=500, detail=e.errors())


@router.put(
    "/update/{entry_id}", summary="Update entry; optional multi-size icon upload"
)
async def update_entry(
    user: CurUser,
    db: DBClient,
    entry_id: str,
    payload: str = Form("{}"),
    icon: Optional[UploadFile] = File(None),
    imgur: ImgurClient = Depends(get_imgur),
):
    service = EntryService(db)
    entry = service.get_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry was not found.")

    entry_audiences = service.list_entry_audience_ids(entry.id)
    ensure_user_can_access_entry(user, entry_audiences)

    try:
        payload_model = parse_entry_payload(payload, EntryUp)
    except HTTPException:
        payload_model = EntryUp.model_validate({})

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
        name=payload_model.name,
        description=payload_model.description,
        icon_urls=new_icon_meta.urls if new_icon_meta else None,
        icon_ids=new_icon_meta.ids if new_icon_meta else None,
    )

    if payload_model.audience_ids is not None:
        new_audience_ids = ensure_assignable_audiences(user, payload_model.audience_ids)
        entry_audiences = service.replace_entry_audiences(entry, new_audience_ids)
    if payload_model.tags is not None:
        tag_map = ensure_tags_allowed(user, payload_model.tags, db)
        entry_tags = service.replace_entry_tags(entry, tag_map)
    else:
        entry_tags = service.list_entry_tags(entry.id)

    if new_icon_meta and old_icon_meta.ids:
        await delete_old_imgur_images(imgur, old_icon_meta)

    try:
        lookup = UserService(db).users_by_ids({entry.created_by, user.id})
        return entry_to_schema(updated_entry, entry_audiences, entry_tags, lookup)
    except ValidationError as e:
        raise HTTPException(status_code=500, detail=e.errors())


@router.delete("/{entry_id}", status_code=204)
async def delete_entry(
    user: CurUser,
    entry_id: str,
    db: DBClient,
):
    service = EntryService(db)
    entry = service.get_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry was not found.")
    audiences = service.list_entry_audience_ids(entry.id)
    ensure_user_can_access_entry(user, audiences)
    service.delete_entry(entry)
    return None
