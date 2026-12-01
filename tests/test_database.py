import sqlite3
from datetime import timedelta

import pytest

from src.database import Database, PublicationError
from src.migrations import SCHEMA_VERSION
from src.demo import seed_demo
from src.models import CheckName, CheckStatus, VerificationCheck


def check(db, now, name=CheckName.DRUG_IDENTITY, **changes):
    values = dict(offer_id="demo-pass", check_name=name, status=CheckStatus.PASS,
                  subject_hash=db.subject_hash("demo-pass"),
                  evidence_reference="fixture://SIMULATED/test", details="SIMULATO",
                  checked_at=now, valid_until=now + timedelta(hours=1), is_simulated=True)
    values.update(changes)
    return VerificationCheck(**values)


def test_initialization_idempotent_and_fts(tmp_path):
    with Database(tmp_path / "empty.sqlite3") as db:
        db.initialize()
        db.initialize()
        tables = {r[0] for r in db.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"drugs", "drug_ingredients", "sellers", "raw_offers", "verification_log", "verified_index", "drugs_fts"} <= tables
        assert db.connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert db.read_verified_offers("000000001") == []


def test_only_complete_fixture_is_published(db, now):
    assert [o.offer.offer_id for o in db.read_verified_offers("000000001", now=now)] == ["demo-pass"]
    assert db.read_verified_offers("000000002", now=now) == []
    assert db.read_verified_offers("000000003", now=now) == []
    assert db.connection.execute("SELECT count(*) FROM verified_index").fetchone()[0] == 1


@pytest.mark.parametrize("offer_id", ["demo-uncertain", "demo-missing", "demo-ineligible", "absent"])
def test_rejected_offers(db, now, offer_id):
    with pytest.raises(PublicationError):
        db.publish_offer(offer_id, now=now)


@pytest.mark.parametrize("name", list(CheckName))
@pytest.mark.parametrize("status", [CheckStatus.FAIL, CheckStatus.UNCERTAIN])
def test_each_negative_latest_check_revokes(db, now, name, status):
    db.record_check(check(db, now, name, status=status))
    assert db.read_verified_offers("000000001", now=now) == []
    with pytest.raises(PublicationError):
        db.publish_offer("demo-pass", now=now)


@pytest.mark.parametrize("name", list(CheckName))
def test_every_check_is_mandatory(tmp_path, now, name):
    # DB isolato senza log preesistente: non cancellare lo storico append-only.
    from src.models import REQUIRED_CHECKS
    from src.demo import FIXTURE_PATH
    from src.models import Drug, DrugIngredient, RawOffer, Seller
    import json

    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    with Database(tmp_path / "missing.sqlite3") as db:
        db.initialize()
        for key, model, writer in (("drugs", Drug, db.upsert_drug),
                                   ("ingredients", DrugIngredient, db.upsert_ingredient),
                                   ("sellers", Seller, db.upsert_seller),
                                   ("offers", RawOffer, db.upsert_raw_offer)):
            for value in fixture[key]:
                writer(model.model_validate(value))
        for other in REQUIRED_CHECKS - {name}:
            db.record_check(check(db, now, other))
        with pytest.raises(PublicationError, match="incompleti"):
            db.publish_offer("demo-pass", now=now)


def test_expiry_blocks_reads_and_republication(db, now):
    later = now + timedelta(days=1)
    assert db.read_verified_offers("000000001", now=later) == []
    with pytest.raises(PublicationError):
        db.publish_offer("demo-pass", now=later)


@pytest.mark.parametrize("change", [
    {"subject_hash": "0" * 64},
    {"is_simulated": False},
    {"checked_at": timedelta(hours=1)},
])
def test_stale_mixed_or_future_checks_block(db, now, change):
    if "checked_at" in change:
        change = {"checked_at": now + change["checked_at"], "valid_until": now + timedelta(hours=2)}
    db.record_check(check(db, now, **change))
    with pytest.raises(PublicationError):
        db.publish_offer("demo-pass", now=now)


@pytest.mark.parametrize("statement", [
    "UPDATE raw_offers SET price_cents=500 WHERE offer_id='demo-pass'",
    "UPDATE sellers SET authorized=NULL WHERE seller_id='seller-demo'",
    "UPDATE drugs SET dosage='101 mg' WHERE aic='000000001'",
    "UPDATE drug_ingredients SET strength='101 mg' WHERE drug_aic='000000001'",
])
def test_context_changes_invalidate_index_and_old_checks(db, now, statement):
    with db.connection:
        db.connection.execute(statement)
    assert db.read_verified_offers("000000001", now=now) == []
    with pytest.raises(PublicationError):
        db.publish_offer("demo-pass", now=now)


def test_fts_covers_ingredients_and_packaging(db):
    for query in ("simulatina", "DemoCalma", "compresse", "100"):
        rows = db.connection.execute("SELECT aic FROM drugs_fts WHERE drugs_fts MATCH ?", (query,)).fetchall()
        assert "000000001" in {r[0] for r in rows}


def test_foreign_keys_and_append_only_log(db):
    with pytest.raises(sqlite3.IntegrityError):
        with db.connection:
            db.connection.execute("UPDATE raw_offers SET seller_id='missing' WHERE offer_id='demo-pass'")
    for sql in ("DELETE FROM verification_log", "UPDATE verification_log SET status='pass'"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            with db.connection:
                db.connection.execute(sql)


def test_read_only_and_demo_idempotency(db, now):
    seed_demo(db, now=now)
    assert db.connection.execute("SELECT count(*) FROM verified_index").fetchone()[0] == 1
    with Database(db.path, read_only=True) as reader:
        assert len(reader.read_verified_offers("000000001", now=now)) == 1
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            reader.connection.execute("DELETE FROM verified_index")


def test_demo_refuses_real_records(db, now):
    with db.connection:
        db.connection.execute("UPDATE sellers SET is_simulated=0 WHERE seller_id='seller-unknown'")
    with pytest.raises(ValueError, match="dati reali"):
        seed_demo(db, now=now)
