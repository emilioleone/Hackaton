from datetime import datetime, timezone

import pytest

from src.database import Database
from src.demo import seed_demo


@pytest.fixture
def now():
    return datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


@pytest.fixture
def db(tmp_path, now):
    with Database(tmp_path / "test.sqlite3") as database:
        database.initialize()
        seed_demo(database, now=now)
        yield database
