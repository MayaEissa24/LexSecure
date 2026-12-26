"""Database update 0002, the case number rule and the photo setting."""

import pytest
from alembic import command
from alembic.config import Config
from conftest import ALEMBIC_INI
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import text

from database.connection import Settings
from schemas.messages import CaseNumber

case_number = TypeAdapter(CaseNumber)


def test_update_keeps_old_messages_and_can_be_undone(engine):
    config = Config(ALEMBIC_INI)
    command.downgrade(config, "0001")
    try:
        with engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO users (email, full_name, password_hash) "
                    "VALUES ('a@example.com', 'A', 'x'), ('b@example.com', 'B', 'x')"
                )
            )
            db.execute(
                text(
                    "INSERT INTO communications (sender_id, receiver_id, created_at) "
                    "SELECT min(id), max(id), '2026-01-01' FROM users"
                )
            )
    finally:
        command.upgrade(config, "head")

    with engine.connect() as db:
        row = db.execute(text("SELECT * FROM communications")).one()
    assert row.sent_at == row.created_at  # an old message still counts as sent
    assert (row.case_number, row.opened_at) == (None, None)
    command.check(config)  # the tables match models.py exactly


@pytest.mark.parametrize(
    ("given", "saved"),
    [
        ("24-0817", "24-0817"),
        ("  A/12.b   7 ", "A/12.b 7"),
        ("قضية 24", "قضية 24"),
        ("x" * 20, "x" * 20),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_good_case_numbers(given, saved):
    assert case_number.validate_python(given) == saved


@pytest.mark.parametrize("bad", ["x" * 21, "24_0817", "<b>24</b>", "a@example.com", "24\x000817"])
def test_bad_case_numbers_are_refused(bad):
    with pytest.raises(ValidationError, match="at most 20 characters"):
        case_number.validate_python(bad)


def test_photos_can_be_reused_unless_the_setting_is_on(monkeypatch):
    monkeypatch.delenv("COVERS_SINGLE_USE", raising=False)
    assert Settings(_env_file=None, database_url="x", jwt_secret="x" * 32).covers_single_use is False
    monkeypatch.setenv("COVERS_SINGLE_USE", "true")
    assert Settings(_env_file=None, database_url="x", jwt_secret="x" * 32).covers_single_use is True
