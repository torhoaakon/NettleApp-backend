import uvicorn

from .app_factory import create_app
from .settings import Settings


def main() -> None:
    settings = Settings.load()
    app = create_app(settings)
    host: str = settings.server.host
    port: int = settings.server.port
    uvicorn.run(app, host=host, port=port)
