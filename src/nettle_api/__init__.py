from pathlib import Path

import uvicorn
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

__all__ = ["main"]


def main() -> None:
    from .settings import Settings
    from .app_factory import create_app

    settings = Settings.load()
    app = create_app(settings)
    uvicorn.run(app, host=settings.server.host, port=settings.server.port, reload=True)
