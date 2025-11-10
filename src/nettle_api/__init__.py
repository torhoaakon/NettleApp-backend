import uvicorn
from fastapi import FastAPI

from .app_factory import create_app
from .settings import Settings

settings: Settings = Settings.load()
app: FastAPI = create_app(settings)


def main() -> None:
    uvicorn.run(app, host=settings.server.host, port=settings.server.port, reload=True)
