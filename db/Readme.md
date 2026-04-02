# Abstract Database Connection Module

This `db` module provides a comprehensive, database-agnostic connection layer for robust Python backends. Using SQLAlchemy 2.0 and Pydantic Settings, it delivers a unified interface allowing your application to switch seamlessly between different SQL databases simply by altering environment variables. No code changes are required!

## Features

- **Database Agnostic:** Supports PostgreSQL, MySQL, SQLite, Oracle, and MS-SQL.
- **Unified Sync & Async Support:** Exposes both synchronous and asynchronous session makers.
- **Zero-Code Switching:** Switch dialects purely via `.env` files.
- **Production Ready:** Built-in connection pooling, health checks (pre-ping), and IPv4 resolution fallback for flawless cloud deployments (e.g., Supabase, RDS).

## How it works

The core module, `database_connection.py`, dynamically generates SQLAlchemy Database URLs and selects the correct synchronous or asynchronous drivers based on the `DATABASE_TYPE` in your `.env`.

### Supported Databases

| DB Type | Sync Driver | Async Driver | Required Packages |
| :--- | :--- | :--- | :--- |
| **postgresql** | `psycopg` (v3) | `psycopg` (v3) | `psycopg` |
| **mysql** | `pymysql` | `aiomysql` | `pymysql`, `aiomysql` |
| **sqlite** | (built-in) | `aiosqlite` | `aiosqlite` |
| **oracle** | `oracledb` | `oracledb` | `oracledb` |
| **mssql** | `pyodbc` | `aioodbc` | `pyodbc`, `aioodbc` |

## Setup & Configuration

Define your database coordinates in a `.env` file at the project root.

### Example: PostgreSQL (Local or Cloud)
```env
DATABASE_TYPE=postgresql
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_USERNAME=admin
DATABASE_PASSWORD=secret
DATABASE_NAME=my_app_db
DATABASE_SSL=false 

# Pool configurations
POOL_SIZE=5
MAX_OVERFLOW=10
POOL_RECYCLE=1800
```

### Example: SQLite (Testing or Local Dev)
```env
DATABASE_TYPE=sqlite
DATABASE_PATH=./test.db
```

### Example: MySQL
```env
DATABASE_TYPE=mysql
DATABASE_HOST=127.0.0.1
DATABASE_PORT=3306
DATABASE_USERNAME=root
DATABASE_PASSWORD=secret
DATABASE_NAME=my_app_db
```

## Usage in your application

### 1. Defining Models

Always import the common `Base` declarative class from the connection module to ensure all models share the same metadata.

```python
# db/models.py
from db.database_connection import Base
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255))
```

### 2. Using the DatabaseManager

The `db` singleton initialized in the module provides everything you need to execute queries or interact with FastAPI dependencies.

**Synchronous Example:**
```python
from db.database_connection import db
from db.models import User

# Using the context manager (auto-commits on success, rolls back on error)
with db.sync.session_scope() as session:
    new_user = User(email="test@example.com")
    session.add(new_user)
    # session.commit() is handled automatically
```

**Asynchronous Example (FastAPI):**
```python
from fastapi import FastAPI, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from db.database_connection import db
from db.models import User

app = FastAPI()

@app.get("/users")
async def get_users(session: AsyncSession = Depends(db.async_.get_db)):
    result = await session.execute(select(User))
    return result.scalars().all()
```

### 3. Graceful Shutdown

For production environments, ensure you dispose of the connection pools when your application shuts down.

```python
# During app shutdown
await db.close()
```
