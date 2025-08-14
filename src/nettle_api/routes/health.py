from fastapi import APIRouter, Depends

from ..deps import get_settings
from ..settings import Settings

router = APIRouter()


@router.get("/health")
async def health(settings: Settings = Depends(get_settings)):
    return {
        "ok": True,
        "server": {"host": settings.server.host, "port": settings.server.port},
        "mongo_db": settings.mongo.db_name,
    }
