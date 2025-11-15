from fastapi import APIRouter, Depends

from ..db import DB_FILE
from ..deps import get_settings
from ..settings import Settings

router = APIRouter()


@router.get("/")
async def health(settings: Settings = Depends(get_settings)):
    return {
        "ok": True,
        "server": {"host": settings.server.host, "port": settings.server.port},
        "database": {"sqlite_file": str(DB_FILE)},
    }
