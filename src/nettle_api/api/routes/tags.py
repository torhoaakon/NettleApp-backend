from fastapi import APIRouter, Depends

from ...deps import CurUser, DBClient
from ...services.tags import TagService

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("")
def list_tags(
    _: CurUser,
    db: DBClient,
):
    service = TagService(db)
    tags = service.list_tags()
    return {"tags": [tag.name for tag in tags]}
