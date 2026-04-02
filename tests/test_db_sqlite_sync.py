import uuid
from sqlalchemy import delete, select

from db.database_connection import DatabaseConfig, SyncDatabaseManager
from db.models import User


def test_sqlite_sync_crud(tmp_path):
    email = f"test_{uuid.uuid4().hex}@example.com"
    config = DatabaseConfig(
        database_type="sqlite",
        database_path=str(tmp_path / "test.db"),
        database_ssl=False,
    )

    db = SyncDatabaseManager(config)
    assert db.test_connection()

    db.create_tables()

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
        # Ensure pending INSERT is flushed before we SELECT in the same transaction.
        session.flush()
        rows = session.execute(select(User).where(User.email == email)).scalars().all()
        assert len(rows) == 1
        assert rows[0].email == email

    # Verify persisted
    with db.session_scope() as session:
        rows = session.execute(select(User).where(User.email == email)).scalars().all()
        assert len(rows) == 1

    # Cleanup
    with db.session_scope() as session:
        session.execute(delete(User).where(User.email == email))

    db.close()

