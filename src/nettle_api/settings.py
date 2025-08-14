from pathlib import Path

from pydantic import AnyHttpUrl, BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppCfg(BaseModel):
    appname: str


class ServerCfg(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000


class MongoCfg(BaseModel):
    # uri: str
    # db_name: str
    # Explicitly required (no default/empty string)
    uri: str = Field(..., description="Mongo connection string, e.g. mongodb+srv://…")
    db_name: str = Field(..., description="Mongo database name")


class ImgurCfg(BaseModel):
    base_url: AnyHttpUrl = AnyHttpUrl("https://api.imgur.com/3")
    client_id: str | None = Field(None, description="Imgur OAuth client id")
    client_secret: str | None = Field(None, description="Imgur OAuth client secret")
    access_token: str | None = None
    refresh_token: str | None = None


class MongoSecrets(BaseModel):
    uri: str


class ImgurSecrets(BaseModel):
    client_id: str
    client_secret: str
    access_token: str
    refresh_token: str


class Secrets(BaseModel):
    mongo: MongoSecrets
    imgur: ImgurSecrets


class Settings(BaseSettings):
    """
    Loads from (in order of precedence):
      1) Environment variables (including nested like MONGO__URI)
      2) config/secrets.env (KEY=VALUE lines)  [we inject into env]
      3) config/app.local.toml (optional)
      4) config/app.toml (defaults)
    """

    model_config = SettingsConfigDict(
        env_nested_delimiter="__",
        extra="ignore",
    )

    server: ServerCfg = ServerCfg()
    mongo: MongoCfg
    imgur: ImgurCfg

    secrets: Secrets

    @classmethod
    def load(
        cls,
        app_toml: Path = Path("config/app.toml"),
        app_local_toml: Path | None = Path("config/app.local.toml"),
        secrets: Path | None = Path("config/secrets.toml"),
        # secrets_env: Path | None = Path("config/secrets.env"),
    ) -> "Settings":
        import tomllib

        data: dict = {}
        if app_toml.is_file():
            data |= tomllib.loads(app_toml.read_text("utf-8"))
        if app_local_toml and app_local_toml.is_file():
            data |= tomllib.loads(app_local_toml.read_text("utf-8"))

        if secrets and secrets.is_file():
            data["secrets"] = tomllib.loads(secrets.read_text("utf-8"))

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
            # if secrets_env and secrets_env.is_file():
            #     files.append(str(secrets_env) + " (env)")
            if secrets and secrets.is_file():
                files.append(str(secrets))

            if files:
                lines.append(f"Loaded configuration from: {', '.join(files)}")
            lines.append("Configuration error(s):")
            for err in e.errors():
                loc = ".".join(str(p) for p in err.get("loc", []))
                msg = err.get("msg", "invalid value")

                lines.append(f"  - {loc}: {msg}")
            # Raise a clean exception that will print nicely and abort startup
            raise SystemExit("\n".join(lines))
