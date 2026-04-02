# Learning Repo (Google ADK + DB Utilities)

This repo is for learning and experimenting with `google-adk`, along with reusable database utilities you can plug into any project.

## Google ADK resources

Example ADK agent:
- `agent_1/agent.py`

Local ADK working directories (artifacts/state):
- `.adk/`
- `agent_1/.adk/`

## Reusable database utility (`db/`)

The `db/` module provides a database-agnostic connection layer for Python backends using SQLAlchemy (both sync and async).

Key idea: switch databases by changing environment variables only (no code changes). The module reads from the project-root `.env` file via `db/database_connection.py`.

### What’s supported

- PostgreSQL
- MySQL
- SQLite
- Oracle
- MS-SQL

### Required `.env` variables

These are the env vars used by `db/database_connection.py`:

- Core:
  - `DATABASE_TYPE` (e.g. `postgresql`, `mysql`, `sqlite`, `oracle`, `mssql`)
- Connection (non-SQLite):
  - `DATABASE_HOST`
  - `DATABASE_PORT`
  - `DATABASE_USERNAME`
  - `DATABASE_PASSWORD`
  - `DATABASE_NAME`
  - `DATABASE_SSL` (`true`/`false`)
- SQLite:
  - `DATABASE_PATH` (defaults to `./app.db` if not set)
- Pool / debugging:
  - `POOL_SIZE`
  - `MAX_OVERFLOW`
  - `POOL_RECYCLE`
  - `DB_ECHO` (`true`/`false`)

Notes:
- `DATABASE_DRIVER` is present in some `.env` files, but the `db/` module determines the SQLAlchemy driver automatically from `DATABASE_TYPE`.
- For migrations, Alembic reads `DATABASE_URL` from the module (`alembic/env.py` imports it from `db/database_connection.py`).

Use `db/.env.database.example` as the starting point for DB variables.

### Example usage

Sync SQLAlchemy session scope:

```python
from db.database_connection import db

with db.sync.session_scope() as session:
    # session.add(...)
    pass
```

Async (e.g., FastAPI dependency):

```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from db.database_connection import db

async def get_users(session: AsyncSession = Depends(db.async_.get_db)):
    ...
```

## Repo entry points

- Run the ADK example: `python agent_1/agent.py`
- Run the DB module directly (smoke test): `python db/database_connection.py`