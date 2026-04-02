import importlib.util
import os
from typing import Optional

import pytest

from db.database_connection import DatabaseConfig


def _bool_from_env(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _has_module(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def get_local_postgresql_config() -> Optional[DatabaseConfig]:
    """
    Reads local test DB connection info from env vars.

    Required:
      - TEST_POSTGRESQL_PASSWORD
    """

    password = os.getenv("TEST_POSTGRESQL_PASSWORD", "")
    if not password:
        return None

    return DatabaseConfig(
        database_type="postgresql",
        database_host=os.getenv("TEST_POSTGRESQL_HOST", "localhost"),
        database_port=int(os.getenv("TEST_POSTGRESQL_PORT", "5432")),
        database_username=os.getenv("TEST_POSTGRESQL_USERNAME", "postgres"),
        database_password=password,
        database_name=os.getenv("TEST_POSTGRESQL_DATABASE", "learning_test"),
        database_ssl=_bool_from_env(os.getenv("TEST_POSTGRESQL_SSL", "false")),
        # Pool tuning isn't relevant for tests but keep defaults stable.
    )


def get_local_mysql_sync_config() -> Optional[DatabaseConfig]:
    """
    Reads local test DB connection info from env vars.

    Required:
      - TEST_MYSQL_PASSWORD
    """

    password = os.getenv("TEST_MYSQL_PASSWORD", "")
    if not password:
        return None

    # Ensure drivers exist; otherwise SQLAlchemy will raise during URL/engine creation.
    if not _has_module("pymysql"):
        return None

    return DatabaseConfig(
        database_type="mysql",
        database_host=os.getenv("TEST_MYSQL_HOST", "localhost"),
        database_port=int(os.getenv("TEST_MYSQL_PORT", "3306")),
        database_username=os.getenv("TEST_MYSQL_USERNAME", "root"),
        database_password=password,
        database_name=os.getenv("TEST_MYSQL_DATABASE", "learning_test"),
        database_ssl=_bool_from_env(os.getenv("TEST_MYSQL_SSL", "false")),
    )


def get_local_mysql_async_config() -> Optional[DatabaseConfig]:
    """
    Async tests require aiomysql.
    """

    password = os.getenv("TEST_MYSQL_PASSWORD", "")
    if not password:
        return None
    if not _has_module("aiomysql"):
        return None

    return DatabaseConfig(
        database_type="mysql",
        database_host=os.getenv("TEST_MYSQL_HOST", "localhost"),
        database_port=int(os.getenv("TEST_MYSQL_PORT", "3306")),
        database_username=os.getenv("TEST_MYSQL_USERNAME", "root"),
        database_password=password,
        database_name=os.getenv("TEST_MYSQL_DATABASE", "learning_test"),
        database_ssl=_bool_from_env(os.getenv("TEST_MYSQL_SSL", "false")),
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """
    Skip DB-integration tests unless local credentials are present.
    """

    has_pg = get_local_postgresql_config() is not None
    has_mysql_sync = get_local_mysql_sync_config() is not None
    has_mysql_async = get_local_mysql_async_config() is not None

    for item in items:
        nodeid = item.nodeid
        if "postgresql" in nodeid and not has_pg:
            item.add_marker(pytest.mark.skip(reason="Missing TEST_POSTGRESQL_PASSWORD"))
        if "mysql_sync" in nodeid and not has_mysql_sync:
            item.add_marker(pytest.mark.skip(reason="Missing TEST_MYSQL_PASSWORD (or missing pymysql driver)"))
        if "mysql_async" in nodeid and not has_mysql_async:
            item.add_marker(pytest.mark.skip(reason="Missing TEST_MYSQL_PASSWORD (or missing aiomysql driver)"))

