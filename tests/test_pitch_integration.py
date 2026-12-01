from hashlib import sha256

import pytest

from scripts.smoke_search import smoke_search
from src.database import Database, utc_now
from src.demo import seed_demo
from src.search.engine import SearchEngine


def test_extended_demo_keeps_expired_and_unpublished_offers_out_of_search(tmp_path):
    path = tmp_path / "pitch.sqlite3"
    now = utc_now()
    with Database(path) as db:
        db.initialize()
        outcomes = seed_demo(db, now=now, extended=True)
        assert seed_demo(db, now=now, extended=True) == outcomes
    with Database(path, read_only=True) as db:
        engine = SearchEngine(db, is_simulated=True, now=now)
        stats = engine.index_stats()
        assert (stats.medicines, stats.packages, stats.acquired) == (8, 27, 28)
        assert (stats.analyzed, stats.published, stats.admitted, stats.expired) == (25, 10, 7, 3)
        assert stats.excluded == 18
        assert stats.expired_evidence == 3
        assert stats.reasons["Controlli fuori validità"] == 3
        assert sum(stats.reasons.values()) == stats.excluded
        assert all(stats.outcomes[status] > 0 for status in ("pass", "fail", "uncertain"))
        assert db.connection.execute("SELECT count(*) FROM sellers").fetchone()[0] == 8
        assert engine.search("000000011").offers
        assert not engine.search("000000012").offers
        assert not engine.evidence("000000012", "pitch-000000012")
        assert not engine.search("000000022").offers

    before = sha256(path.read_bytes()).digest()
    assert "7 offerte consultabili" in smoke_search(path, mode="demo", aic="000000011")
    with pytest.raises(ValueError, match="modalità"):
        smoke_search(path, mode="real")
    assert sha256(path.read_bytes()).digest() == before


def test_smoke_checks_real_mode_against_an_empty_compatible_database(tmp_path):
    path = tmp_path / "real.sqlite3"
    with Database(path) as db:
        db.initialize()
    before = path.read_bytes()
    assert "Catalogo vuoto" in smoke_search(path, mode="real")
    assert path.read_bytes() == before


def test_smoke_refuses_incompatible_database(tmp_path):
    path = tmp_path / "incompatible.sqlite3"
    path.touch()
    with pytest.raises(ValueError, match="Versione"):
        smoke_search(path, mode="real")
    assert not path.read_bytes()
