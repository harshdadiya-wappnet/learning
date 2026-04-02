import uuid

import pytest
from sqlalchemy import delete, select

from db.database_connection import AsyncDatabaseManager, DatabaseConfig
from db.models import User


@pytest.mark.asyncio
async def test_sqlite_async_crud(tmp_path):
    email = f"test_{uuid.uuid4().hex}@example.com"
    config = DatabaseConfig(
        database_type="sqlite",
        database_path=str(tmp_path / "test.db"),
        database_ssl=False,
    )

    db = AsyncDatabaseManager(config)
    assert await db.test_connection()

    await db.create_tables()

    async with db.session_scope() as session:
        await session.execute(delete(User).where(User.email == email))
        session.add(
            User(
                first_name="Test",
                last_name="User",
                mobile_number="1234567890",
                email=email,
                password="pw",
            )
        )
        # Ensure pending INSERT is flushed before we SELECT.
        await session.flush()
        rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
        assert len(rows) == 1
        assert rows[0].email == email

    # Verify persisted
    async with db.session_scope() as session:
        rows = (await session.execute(select(User).where(User.email == email))).scalars().all()
        assert len(rows) == 1

    # Cleanup
    async with db.session_scope() as session:
        await session.execute(delete(User).where(User.email == email))

    await db.close()

