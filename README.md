## Database

- By default the API stores its SQLite database at `NettleApp-backend/nettle.db`.
- Override the location by setting `NETTLE_DB_FILE` to an absolute path or a path relative to the repo root before starting the app, e.g. `NETTLE_DB_FILE=~/.local/share/nettle/nettle.db uv run python -m nettle_api`.
