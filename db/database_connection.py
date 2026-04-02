"""
database_connection.py
───────────
Generic database module providing both **sync** and **async** SQLAlchemy
sessions for any major SQL database.

Supported databases
───────────────────
┌─────────────┬────────────────┬──────────────────┬──────────────────────────┐
│ DB Type     │ Sync driver    │ Async driver     │ Install                  │
├─────────────┼────────────────┼──────────────────┼──────────────────────────┤
│ postgresql  │ psycopg2       │ psycopg (v3)     │ psycopg2-binary          │
│             │                │                  │ psycopg[binary]          │
├─────────────┼────────────────┼──────────────────┼──────────────────────────┤
│ mysql       │ pymysql        │ aiomysql         │ pymysql aiomysql         │
├─────────────┼────────────────┼──────────────────┼──────────────────────────┤
│ sqlite      │ (built-in)     │ aiosqlite        │ aiosqlite                │
├─────────────┼────────────────┼──────────────────┼──────────────────────────┤
│ oracle      │ oracledb       │ oracledb         │ oracledb                 │
├─────────────┼────────────────┼──────────────────┼──────────────────────────┤
│ mssql       │ pyodbc         │ aioodbc          │ pyodbc aioodbc           │
└─────────────┴────────────────┴──────────────────┴──────────────────────────┘

.env example
────────────
DATABASE_TYPE=postgresql
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_USERNAME=postgres
DATABASE_PASSWORD=secret
DATABASE_NAME=mydb
DATABASE_SSL=true              # set false for local dev

POOL_SIZE=5
MAX_OVERFLOW=10
POOL_RECYCLE=1800
"""

from __future__ import annotations

import logging
import socket
import os
from contextlib import contextmanager, asynccontextmanager
from typing import AsyncGenerator, Generator, Optional
from urllib.parse import quote

from dotenv import load_dotenv
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

load_dotenv()

logger = logging.getLogger(__name__)


# ── Declarative base (shared by all models) ──────────────────────────────────
class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base. Import this in your models."""
    pass


# ── Driver resolution table ───────────────────────────────────────────────────
#   (database_type, mode) -> SQLAlchemy driver string
#   Empty string = no driver suffix needed (e.g. SQLite sync)
_DRIVER_MAP: dict[tuple[str, str], str] = {
    ("postgresql", "sync"):  "psycopg",      # psycopg3 handles both sync and async
    ("postgresql", "async"): "psycopg",      # psycopg3 - native async
    ("mysql",      "sync"):  "pymysql",
    ("mysql",      "async"): "aiomysql",
    ("sqlite",     "sync"):  "",             # built-in, no suffix
    ("sqlite",     "async"): "aiosqlite",
    ("oracle",     "sync"):  "oracledb",
    ("oracle",     "async"): "oracledb",
    ("mssql",      "sync"):  "pyodbc",
    ("mssql",      "async"): "aioodbc",
}

_SUPPORTED_TYPES = {t for t, _ in _DRIVER_MAP}


# ── Database configuration ────────────────────────────────────────────────────
class DatabaseConfig(BaseSettings):
    """
    Loads database config from environment / .env file.
    All fields map directly to env vars (case-insensitive).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Core
    database_type: str = Field(
        default="postgresql",
        description=f"One of: {', '.join(sorted(_SUPPORTED_TYPES))}",
    )

    # Connection
    database_host: str = Field(default="localhost")
    database_port: int = Field(default=5432)
    database_username: str = Field(default="postgres")
    database_password: str = Field(default="")
    database_name: str = Field(default="postgres")

    # SQLite only
    database_path: Optional[str] = Field(
        default=None,
        description="Path to .db file (SQLite only). Defaults to ./app.db",
    )

    # SSL - enable for cloud DBs (Supabase, PlanetScale, RDS, etc.)
    database_ssl: bool = Field(
        default=False,
        description="Enable SSL/TLS. Set true for Supabase, RDS, cloud DBs.",
    )

    # Pool (ignored for SQLite)
    pool_size: int = Field(default=5)
    max_overflow: int = Field(default=10)
    pool_recycle: int = Field(default=1800, description="Seconds before recycling a connection")
    pool_pre_ping: bool = Field(default=True)

    # Debug
    db_echo: bool = Field(default=False, description="Log all SQL statements")

    # ── Validators ────────────────────────────────────────────────────────
    @model_validator(mode="after")
    def validate_type(self) -> "DatabaseConfig":
        if self.database_type not in _SUPPORTED_TYPES:
            raise ValueError(
                f"database_type '{self.database_type}' not supported. "
                f"Choose from: {sorted(_SUPPORTED_TYPES)}"
            )
        return self

    @model_validator(mode="after")
    def validate_password(self) -> "DatabaseConfig":
        if self.database_type not in ("sqlite",) and not self.database_password.strip():
            raise ValueError("DATABASE_PASSWORD is required for non-SQLite databases.")
        return self

    # ── Helpers ───────────────────────────────────────────────────────────
    def _is_sqlite(self) -> bool:
        return self.database_type == "sqlite"

    def _sqlite_path(self) -> str:
        path = self.database_path or "./app.db"
        return path if os.path.isabs(path) else os.path.abspath(path)

    def _driver(self, mode: str) -> str:
        return _DRIVER_MAP[(self.database_type, mode)]

    def _base_url(self, driver: str) -> str:
        dialect = self.database_type
        suffix = f"+{driver}" if driver else ""
        user = quote(self.database_username, safe="")
        password = quote(self.database_password, safe="")
        url = (
            f"{dialect}{suffix}://{user}:{password}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )
        # Append SSL as a query param — most reliable way for cloud DBs
        if self.database_ssl:
            url += "?sslmode=require"
        return url

    # ── Public URL builders ───────────────────────────────────────────────
    def build_sync_url(self) -> str:
        if self._is_sqlite():
            return f"sqlite:///{self._sqlite_path()}"
        return self._base_url(self._driver("sync"))

    def build_async_url(self) -> str:
        if self._is_sqlite():
            return f"sqlite+aiosqlite:///{self._sqlite_path()}"
        return self._base_url(self._driver("async"))

    def _is_local(self) -> bool:
        """True if connecting to localhost / 127.0.0.1 — skip IPv4 forcing."""
        return self.database_host in ("localhost", "127.0.0.1", "::1")

    def _resolve_ipv4(self) -> str:
        """
        Resolve the database hostname to an IPv4 address.
        Prevents connection failures on networks that can't reach IPv6 addresses
        (common with cloud DBs like Supabase that may resolve to IPv6).
        Falls back to the hostname if resolution fails.
        """
        try:
            results = socket.getaddrinfo(
                self.database_host, None, socket.AF_INET  # AF_INET = IPv4 only
            )
            ipv4 = results[0][4][0]
            logger.debug("Resolved %s -> %s (IPv4)", self.database_host, ipv4)
            return ipv4
        except Exception:
            logger.debug("IPv4 resolution failed for %s, using hostname", self.database_host)
            return self.database_host

    def build_connect_args(self) -> dict:
        """Extra connect_args passed to the underlying DBAPI."""
        if self._is_sqlite():
            return {"check_same_thread": False}
        # SSL is handled via URL query param (?sslmode=require)
        # No extra connect_args needed for PostgreSQL/MySQL
        return {}

    def _pool_kwargs(self) -> dict:
        """Pool kwargs - omitted for SQLite."""
        if self._is_sqlite():
            return {}
        return {
            "pool_size": self.pool_size,
            "max_overflow": self.max_overflow,
            "pool_recycle": self.pool_recycle,
            "pool_pre_ping": self.pool_pre_ping,
        }

    def _masked_url(self, url: str) -> str:
        return url.replace(self.database_password, "****") if self.database_password else url


# ── Sync Database Manager ─────────────────────────────────────────────────────
class SyncDatabaseManager:
    """
    Synchronous database manager via SQLAlchemy.

    FastAPI dependency:
        def get_db():
            yield from sync_db.get_db()

    Context manager:
        with sync_db.session_scope() as session:
            session.add(obj)
    """

    def __init__(self, config: DatabaseConfig) -> None:
        self.config = config
        self._engine = None
        self._session_factory: Optional[sessionmaker] = None

    @property
    def engine(self):
        if self._engine is None:
            self._engine = create_engine(
                self.config.build_sync_url(),
                echo=self.config.db_echo,
                connect_args=self.config.build_connect_args(),
                **self.config._pool_kwargs(),
            )
            self._session_factory = sessionmaker(
                bind=self._engine,
                autocommit=False,
                autoflush=False,
            )
            logger.info(
                "Sync engine ready: %s",
                self.config._masked_url(self.config.build_sync_url()),
            )
        return self._engine

    def get_db(self) -> Generator[Session, None, None]:
        """FastAPI-compatible dependency. Use with Depends()."""
        self.engine  # ensure init
        db: Session = self._session_factory()
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Auto-commit on success, auto-rollback on error."""
        self.engine  # ensure init
        session: Session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def test_connection(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Sync connection OK")
            return True
        except Exception as e:
            logger.error("Sync connection failed: %s", e)
            return False

    def create_tables(self) -> None:
        """Create all tables defined on Base."""
        Base.metadata.create_all(bind=self.engine)
        logger.info("Tables created (sync).")

    def close(self) -> None:
        if self._engine:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.info("Sync engine disposed.")


# ── Async Database Manager ────────────────────────────────────────────────────
class AsyncDatabaseManager:
    """
    Asynchronous database manager via SQLAlchemy async engine.

    FastAPI dependency:
        async def get_db():
            async with async_db.session_scope() as session:
                yield session

    Context manager:
        async with async_db.session_scope() as session:
            session.add(obj)
    """

    def __init__(self, config: DatabaseConfig) -> None:
        self.config = config
        self._engine: Optional[AsyncEngine] = None
        self._session_factory: Optional[async_sessionmaker[AsyncSession]] = None

    @property
    def engine(self) -> AsyncEngine:
        if self._engine is None:
            self._engine = create_async_engine(
                self.config.build_async_url(),
                echo=self.config.db_echo,
                connect_args=self.config.build_connect_args(),
                **self.config._pool_kwargs(),
            )
            self._session_factory = async_sessionmaker(
                bind=self._engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autocommit=False,
                autoflush=False,
            )
            logger.info(
                "Async engine ready: %s",
                self.config._masked_url(self.config.build_async_url()),
            )
        return self._engine

    async def get_db(self) -> AsyncGenerator[AsyncSession, None]:
        """FastAPI-compatible async dependency. Use with Depends()."""
        self.engine  # ensure init
        async with self._session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    @asynccontextmanager
    async def session_scope(self) -> AsyncGenerator[AsyncSession, None]:
        """Auto-commit on success, auto-rollback on error."""
        self.engine  # ensure init
        async with self._session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def test_connection(self) -> bool:
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("Async connection OK")
            return True
        except Exception as e:
            logger.error("Async connection failed: %s", e)
            return False

    async def create_tables(self) -> None:
        """Create all tables defined on Base."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Tables created (async).")

    async def close(self) -> None:
        if self._engine:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.info("Async engine disposed.")


# ── Unified manager ───────────────────────────────────────────────────────────
class DatabaseManager:
    """
    Single entry point exposing both sync and async managers.

        db = DatabaseManager()           # reads config from .env
        db = DatabaseManager(my_config)  # or pass config explicitly

        # sync
        with db.sync.session_scope() as session:
            ...

        # async
        async with db.async_.session_scope() as session:
            ...

        # FastAPI
        app.dependency_overrides[get_db] = db.sync.get_db
        app.dependency_overrides[get_db] = db.async_.get_db
    """

    def __init__(self, config: Optional[DatabaseConfig] = None) -> None:
        self.config = config or DatabaseConfig()
        self.sync  = SyncDatabaseManager(self.config)
        self.async_ = AsyncDatabaseManager(self.config)

    def show_configuration(self) -> None:
        cfg = self.config
        masked_sync  = cfg._masked_url(cfg.build_sync_url())
        masked_async = cfg._masked_url(cfg.build_async_url())
        print("=" * 60)
        print("  Database Configuration")
        print("=" * 60)
        print(f"  Type        : {cfg.database_type}")
        print(f"  Sync URL    : {masked_sync}")
        print(f"  Async URL   : {masked_async}")
        print(f"  SSL         : {cfg.database_ssl}")
        if not cfg._is_sqlite():
            print(f"  Pool size   : {cfg.pool_size}  (overflow: {cfg.max_overflow})")
            print(f"  Recycle     : {cfg.pool_recycle}s")
        print(f"  Echo SQL    : {cfg.db_echo}")
        print("=" * 60)

    async def close(self) -> None:
        self.sync.close()
        await self.async_.close()


# ── Module-level singleton ────────────────────────────────────────────────────
db = DatabaseManager()
DATABASE_URL = db.config.build_sync_url()


# ── Quick smoke test ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import asyncio

    async def main():
        db.show_configuration()
        print()
        sync_ok  = db.sync.test_connection()
        async_ok = await db.async_.test_connection()
        print(f"\n  Sync  connection : {' OK' if sync_ok  else ' Failed'}")
        print(f"  Async connection : {' OK' if async_ok else ' Failed'}")
        await db.close()

    asyncio.run(main())