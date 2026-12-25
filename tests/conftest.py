"""Test setup. Tests use only the separate database lexsecure_test."""

import os
from pathlib import Path

import bcrypt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import SQLAlchemyError

from database.connection import Base, Settings, get_engine, get_settings

TEST_DATABASE = "lexsecure_test"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "backend" / "alembic.ini"


def _use_test_database() -> None:
    """Create lexsecure_test if needed and point the app at it."""
    main_url = make_url(Settings().database_url)
    try:
        server = create_engine(main_url, isolation_level="AUTOCOMMIT", hide_parameters=True)
        with server.connect() as connection:
            found = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_DATABASE}
            )
            if not found:
                connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
        server.dispose()
    except SQLAlchemyError as error:
        # Do not show the full error: it can contain connection details.
        pytest.exit(f"Could not prepare the test database: {type(error).__name__}", 1)
    # This changes only the running test process, not backend/.env.
    os.environ["DATABASE_URL"] = main_url.set(database=TEST_DATABASE).render_as_string(
        hide_password=False
    )
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(scope="session")
def engine():
    _use_test_database()
    engine = get_engine()
    with engine.connect() as connection:
        name = connection.scalar(text("SELECT current_database()"))
    if name != TEST_DATABASE:
        pytest.exit("Refusing to run: this is not the test database.", 1)
    command.upgrade(Config(ALEMBIC_INI), "head")
    return engine


@pytest.fixture(autouse=True)
def clean_state(engine, tmp_path, monkeypatch):
    """Start each test with empty tables and an empty image folder."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    monkeypatch.setattr(get_settings(), "storage_dir", tmp_path)


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """Real bcrypt, but with fewer rounds so the tests are quick. The app is not changed."""
    salt = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda: salt(rounds=4))


@pytest.fixture
def client(engine):
    from main import app

    return TestClient(app)
