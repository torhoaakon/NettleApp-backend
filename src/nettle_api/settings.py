from pathlib import Path

from pydantic import AnyHttpUrl, BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"


class AppCfg(BaseModel):
    appname: str


class ServerCfg(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000


class ImgurCfg(BaseModel):
    base_url: AnyHttpUrl = AnyHttpUrl("https://api.imgur.com/3")
    client_id: str | None = Field(None, description="Imgur OAuth client id")
    client_secret: str | None = Field(None, description="Imgur OAuth client secret")
    access_token: str | None = None
    refresh_token: str | None = None


class Settings(BaseSettings):
    """
    Loads from (in order of precedence):
      1) Environment variables (including `.env` values, nested like IMGUR__CLIENT_ID)
      2) config/app.local.toml (optional, overrides below)
      3) config/app.toml (defaults)
    """

    model_config = SettingsConfigDict(
        env_nested_delimiter="__",
        extra="ignore",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
    )

    server: ServerCfg = ServerCfg()
    imgur: ImgurCfg
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        description="Allowed CORS origins for the API",
    )

    @classmethod
    def load(
        cls,
        app_toml: Path = Path("config/app.toml"),
        app_local_toml: Path | None = Path("config/app.local.toml"),
    ) -> "Settings":
        import tomllib

        data: dict = {}
        if app_toml.is_file():
            data |= tomllib.loads(app_toml.read_text("utf-8"))
        if app_local_toml and app_local_toml.is_file():
            data |= tomllib.loads(app_local_toml.read_text("utf-8"))

        try:
            return cls(**data)
        except ValidationError as e:
            # Build a concise, actionable message
            lines = []
            files = []
            if app_toml.is_file():
                files.append(str(app_toml))
            if app_local_toml and app_local_toml.is_file():
                files.append(str(app_local_toml))

            if files:
                lines.append(f"Loaded configuration from: {', '.join(files)}")
            lines.append("Configuration error(s):")
            for err in e.errors():
                loc = ".".join(str(p) for p in err.get("loc", []))
                msg = err.get("msg", "invalid value")

                lines.append(f"  - {loc}: {msg}")
            # Raise a clean exception that will print nicely and abort startup
            raise SystemExit("\n".join(lines))
