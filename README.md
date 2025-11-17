## Database

- By default the API stores its SQLite database at `NettleApp-backend/nettle.db`.
- Override the location by setting `NETTLE_DB_FILE` to an absolute path or a path relative to the repo root before starting the app, e.g. `NETTLE_DB_FILE=~/.local/share/nettle/nettle.db uv run python -m nettle_api`.

## Configuration

- Base defaults live in `config/app.toml`; add overrides in `config/app.local.toml` if you need repo-specific tweaks that should not leak upstream.
- Secrets now live in `.env` at the repo root (same folder as `pyproject.toml`). Populate nested keys for Pydantic settings (e.g. `IMGUR__CLIENT_ID`, `IMGUR__CLIENT_SECRET`, `IMGUR__ACCESS_TOKEN`, `IMGUR__REFRESH_TOKEN`).
- `.env` is loaded automatically before any module (including Auth0 helpers) touches environment variables, so you can simply run `UV_CACHE_DIR=.uv-cache uv run python -m nettle_api` after creating the file.

### Service layer

- Persistence logic for entries and users lives under `src/nettle_api/services/`. Routes consume these services instead of reaching directly into SQLAlchemy so the code stays reusable and easy to unit test. Add future domain logic in this package to keep the pattern consistent.

### Alembic migrations

- Run all migrations (and create the SQLite file if needed): `uv run alembic upgrade head`. Set `NETTLE_DB_FILE=…` before the command if you keep the DB elsewhere.
- Generate a new migration after changing SQLAlchemy models: `uv run alembic revision --autogenerate -m "short description"`, then inspect and commit the generated file under `migrations/versions/`.
- When preparing for Postgres, point `NETTLE_DB_FILE` (or a future `DATABASE_URL`) at your Postgres DSN before running the same commands so migrations apply to the correct database.

### Admin helpers

- List stored users (helpful to find Auth0 subjects or emails): `UV_CACHE_DIR=.uv-cache uv run python scripts/list_users.py`
- Grant the built-in `admin` role to an existing user: `UV_CACHE_DIR=.uv-cache uv run python scripts/grant_admin_role.py --email you@example.com` (or pass `--subject auth0|abc123`). This bootstraps the first administrator without touching Auth0 directly.
