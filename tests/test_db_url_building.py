from db.database_connection import DatabaseConfig


def test_build_url_postgresql_sync_and_async_no_ssl():
    cfg = DatabaseConfig(
        database_type="postgresql",
        database_host="localhost",
        database_port=5432,
        database_username="user",
        database_password="pass",
        database_name="mydb",
        database_ssl=False,
    )

    sync_url = cfg.build_sync_url()
    async_url = cfg.build_async_url()

    assert sync_url.startswith("postgresql+psycopg://user:pass@localhost:5432/")
    assert sync_url.endswith("/mydb")

    assert async_url.startswith("postgresql+psycopg://user:pass@localhost:5432/")
    assert async_url.endswith("/mydb")


def test_build_url_postgresql_ssl_adds_sslmode():
    cfg = DatabaseConfig(
        database_type="postgresql",
        database_host="localhost",
        database_port=5432,
        database_username="user",
        database_password="pass",
        database_name="mydb",
        database_ssl=True,
    )

    url = cfg.build_sync_url()
    assert "sslmode=require" in url


def test_build_url_mysql_drivers():
    cfg = DatabaseConfig(
        database_type="mysql",
        database_host="localhost",
        database_port=3306,
        database_username="user",
        database_password="pass",
        database_name="mydb",
        database_ssl=False,
    )

    sync_url = cfg.build_sync_url()
    async_url = cfg.build_async_url()

    assert sync_url.startswith("mysql+pymysql://user:pass@localhost:3306/")
    assert async_url.startswith("mysql+aiomysql://user:pass@localhost:3306/")


def test_build_url_sqlite_uses_absolute_path(tmp_path):
    db_path = tmp_path / "test.db"
    cfg = DatabaseConfig(
        database_type="sqlite",
        database_path=str(db_path),
    )

    url = cfg.build_sync_url()
    assert url.startswith("sqlite:///")
    assert str(db_path.resolve()) in url

