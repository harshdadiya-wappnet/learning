import uuid

import pytest
from sqlalchemy import delete, select

from db.database_connection import AsyncDatabaseManager, SyncDatabaseManager
from db.models import User
from tests.conftest import (
    get_local_mysql_async_config,
    get_local_mysql_sync_config,
    get_local_postgresql_config,
)


def _make_email() -> str:
    return f"test_{uuid.uuid4().hex}@example.com"


def _run_sync_crud(db: SyncDatabaseManager) -> None:
    assert db.test_connection()
    db.create_tables()

    email = _make_email()

    with db.session_scope() as session:
        session.execute(delete(User).where(User.email == email))
        session.add(
            User(
                first_name="Test",
                last_name="User",
                mobile_number="1234567890",
                email=email,
                password="pw",
            )
        )
        rows = session.execute(select(User).where(User.email == email)).scalars().all()
        assert len(rows) == 1
        assert rows[0].email == email

    with db.session_scope() as session:
        rows = session.execute(select(User).where(User.email == email)).scalars().all()
        assert len(rows) == 1

    with db.session_scope() as session:
        session.execute(delete(User).where(User.email == email))


@pytest.mark.parametrize("postgresql", [True])
def test_postgresql_sync_crud(postgresql: bool) -> None:
    config = get_local_postgresql_config()
    if config is None:
        pytest.skip("Missing TEST_POSTGRESQL_PASSWORD")

    db = SyncDatabaseManager(config)
    try:
        _run_sync_crud(db)
    finally:
        db.close()


@pytest.mark.parametrize("mysql_sync", [True])
def test_mysql_sync_crud(mysql_sync: bool) -> None:
    config = get_local_mysql_sync_config()
    if config is None:
        pytest.skip("Missing TEST_MYSQL_PASSWORD or pymysql driver")

    db = SyncDatabaseManager(config)
    try:
        _run_sync_crud(db)
    finally:
        db.close()


@pytest.mark.asyncio
async def test_postgresql_async_crud() -> None:
    config = get_local_postgresql_config()
    if config is None:
        pytest.skip("Missing TEST_POSTGRESQL_PASSWORD")

    db = AsyncDatabaseManager(config)
    try:
        assert await db.test_connection()
        await db.create_tables()

        email = _make_email()

        async with db.session_scope() as session:
            session.execute(delete(User).where(User.email == email))
            session.add(
                User(
                    first_name="Test",
                    last_name="User",
                    mobile_number="1234567890",
                    email=email,
                    password="pw",
                )
            )
            rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
            assert len(rows) == 1
            assert rows[0].email == email

        async with db.session_scope() as session:
            rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
            assert len(rows) == 1

        async with db.session_scope() as session:
            session.execute(delete(User).where(User.email == email))
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_mysql_async_crud() -> None:
    config = get_local_mysql_async_config()
    if config is None:
        pytest.skip("Missing TEST_MYSQL_PASSWORD or aiomysql driver")

    db = AsyncDatabaseManager(config)
    try:
        assert await db.test_connection()
        await db.create_tables()

        email = _make_email()

        async with db.session_scope() as session:
            session.execute(delete(User).where(User.email == email))
            session.add(
                User(
                    first_name="Test",
                    last_name="User",
                    mobile_number="1234567890",
                    email=email,
                    password="pw",
                )
            )
            rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
            assert len(rows) == 1
            assert rows[0].email == email

        async with db.session_scope() as session:
            rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
            assert len(rows) == 1

        async with db.session_scope() as session:
            session.execute(delete(User).where(User.email == email))
    finally:
        await db.close()

