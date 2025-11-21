from pathlib import Path

import uvicorn
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

from .app_factory import create_app
from .settings import Settings

settings = Settings.load()
app = create_app(settings)

__all__ = ["app", "main"]


def main() -> None:
    uvicorn.run("nettle_api:app", host=settings.server.host, port=settings.server.port)
