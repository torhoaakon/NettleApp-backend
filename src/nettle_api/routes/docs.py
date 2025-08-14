import time
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..deps import get_db

router = APIRouter()


class DocIn(BaseModel):
    _id: str
    title: Optional[str] = None
    body: Optional[str] = None
    imageUrl: Optional[str] = None
    deleted: bool | None = False
    updated_at: Optional[int] = None


def now_ms() -> int:
    return int(time.time() * 1000)


@router.get("/docs", response_model=List[dict])
async def list_docs(db=Depends(get_db)):
    cur = db.docs.find({"deleted": {"$ne": True}}).sort("updated_at", -1).limit(100)
    return [d async for d in cur]


@router.get("/docs/{doc_id}")
async def get_doc(doc_id: str, db=Depends(get_db)):
    return {"msg": "Hey"}

    doc = await db.docs.find_one({"_id": doc_id})
    if not doc:
        raise HTTPException(404)
    return doc


@router.put("/docs/{doc_id}")
async def put_doc(doc_id: str, payload: DocIn, db=Depends(get_db)):
    payload.updated_at = max(payload.updated_at or 0, now_ms())
    await db.docs.update_one({"_id": doc_id}, {"$set": payload.dict()}, upsert=True)
    return await db.docs.find_one({"_id": doc_id})


@router.delete("/docs/{doc_id}")
async def delete_doc(doc_id: str, db=Depends(get_db)):
    ts = now_ms()
    await db.docs.update_one(
        {"_id": doc_id}, {"$set": {"deleted": True, "updated_at": ts}}, upsert=True
    )
    return {"_id": doc_id, "deleted": True, "updated_at": ts}
