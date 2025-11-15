## Database

- By default the API stores its SQLite database at `NettleApp-backend/nettle.db`.
- Override the location by setting `NETTLE_DB_FILE` to an absolute path or a path relative to the repo root before starting the app, e.g. `NETTLE_DB_FILE=~/.local/share/nettle/nettle.db uv run python -m nettle_api`.

### Alembic migrations

- Run all migrations (and create the SQLite file if needed): `uv run alembic upgrade head`. Set `NETTLE_DB_FILE=…` before the command if you keep the DB elsewhere.
- Generate a new migration after changing SQLAlchemy models: `uv run alembic revision --autogenerate -m "short description"`, then inspect and commit the generated file under `migrations/versions/`.
