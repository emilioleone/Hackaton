"""Import di estratti ufficiali reali, esclusivamente in DB temporanei dei test."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from scripts.build_database import build_database
from src.database import Database, PublicationError
from src.ingestion.aifa import load_sources, validate_database
from src.ingestion.aifa_files import SOURCES, inspect_format, sha256_file
from src.models import REQUIRED_CHECKS, RawOffer, Seller, VerificationCheck

FIXTURES = Path(__file__).parent / "fixtures"


def make_raw(tmp_path, snapshot="test-excerpt-a"):
    raw = tmp_path / "raw"
    folder = raw / "snapshots" / snapshot
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, fixture in (("confezioni_fornitura", "aifa_confezioni_excerpt.csv"), ("PA_confezioni", "aifa_pa_excerpt.csv")):
        path = folder / (name + ".csv")
        path.write_bytes((FIXTURES / fixture).read_bytes())
        files[name] = dict(source_url=SOURCES[name], path=path.relative_to(raw).as_posix(),
                           size_bytes=path.stat().st_size, sha256=sha256_file(path),
                           downloaded_at="2026-12-01T13:39:49+00:00", format=inspect_format(path))
    manifest = dict(schema_version=1, snapshot_id=snapshot, is_simulated=False,
                    test_only_excerpt=True, files=files)
    (raw / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return raw


def run_build(tmp_path, raw, name="catalog.db"):
    return build_database(raw, tmp_path / name, report=tmp_path / "report.md", allow_test_excerpt=True)


def test_official_excerpt_import_preserves_every_row(tmp_path):
    raw = make_raw(tmp_path)
    result = run_build(tmp_path, raw)
    sources = load_sources(raw)
    with Database(result["database_path"], read_only=True) as db:
        summary = validate_database(db.connection, sources)
        assert summary["drugs"] == len(sources.drugs)
        assert summary["matched_pa_rows"] + summary["unmatched_pa_rows"] == len(sources.ingredients)
        assert summary["unmatched_pa_rows"] == 1
        assert summary["pa_row_mismatches"] == summary["ingredient_group_mismatches"] == 0
        assert summary["foreign_key_violations"] == []
        assert summary["duplicate_ingredient_groups_all_pa"] > 0
        assert db.get_drug("012745028").aic == "012745028"
        assert len(db.list_drugs()) == len(sources.drugs)
        row = db.connection.execute("SELECT * FROM drugs WHERE aic='012745028'").fetchone()
        assert row["dosage_value"] == 500 and row["package_size"] == 10
        assert row["supply_regime"] == "SOP" and row["online_eligibility"] == "ELIGIBLE"
        row = db.connection.execute("SELECT * FROM drugs WHERE aic='012745143'").fetchone()
        assert row["dosage_value"] == 1000 and row["package_size"] == 12
        assert row["supply_regime"] == "RR" and row["online_sale_allowed"] == 0
        assert db.connection.execute("SELECT count(*) FROM drugs_fts WHERE drugs_fts MATCH 'paracetamolo'").fetchone()[0] > 0
        assert summary["commercial_tables"] == dict(sellers=0, raw_offers=0, verification_log=0, verified_index=0)
        assert db.connection.execute("SELECT count(*) FROM aifa_pa_raw WHERE quantity IS NULL").fetchone()[0] > 0
        original = sources.drugs.iloc[0].to_dict()
        stored = json.loads(db.connection.execute("SELECT raw_json FROM aifa_drugs_raw WHERE source_row=1").fetchone()[0])
        assert stored == original


def test_idempotent_build_does_not_rewrite_database(tmp_path):
    raw = make_raw(tmp_path)
    first = run_build(tmp_path, raw)
    second = run_build(tmp_path, raw)
    assert second["reused_existing_database"] is True
    assert first["sha256"] == second["sha256"]
    assert first["built_at"] == second["built_at"]
    assert first["summary"]["matched_pa_rows"] == second["summary"]["matched_pa_rows"]


def add_test_only_commercial_data(path):
    # Venditore e offerta inventati esclusivamente nel DB temporaneo del test.
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    with Database(path) as db:
        db.upsert_seller(Seller(seller_id="unit-vendor", name="UNIT TEST ONLY", domain="unit.invalid",
                               authorization_reference="UNIT TEST ONLY", authorized=True,
                               source_url="fixture://UNIT_TEST_ONLY", source_retrieved_at=now))
        db.upsert_raw_offer(RawOffer(offer_id="unit-offer", drug_aic="012745028", seller_id="unit-vendor",
                                    url="https://unit.invalid/offer", title="UNIT TEST ONLY", price_cents=1,
                                    available=True, captured_at=now))
        for check in REQUIRED_CHECKS:
            db.record_check(VerificationCheck(offer_id="unit-offer", check_name=check, status="pass",
                                             subject_hash=db.subject_hash("unit-offer"),
                                             evidence_reference="fixture://UNIT_TEST_ONLY", details="UNIT TEST ONLY",
                                             checked_at=now, valid_until=now + timedelta(days=1)))
        db.publish_offer("unit-offer", now=now)


def test_refresh_preserves_commercial_records_and_revokes_index(tmp_path):
    raw = make_raw(tmp_path)
    first = run_build(tmp_path, raw)
    add_test_only_commercial_data(first["database_path"])
    make_raw(tmp_path, snapshot="test-excerpt-b")
    second = run_build(tmp_path, raw)
    assert second["previous_database_backup"] is not None
    assert Path(second["previous_database_backup"]).is_file()
    assert second["summary"]["commercial_tables"] == dict(sellers=1, raw_offers=1, verification_log=5, verified_index=0)
    assert second["summary"]["revoked_verified_offers"] == 1
    with Database(second["database_path"]) as db:
        assert db.connection.execute("SELECT name FROM sellers").fetchone()[0] == "UNIT TEST ONLY"


def test_failed_refresh_leaves_valid_file_and_manifest_untouched(tmp_path, monkeypatch):
    raw = make_raw(tmp_path)
    first = run_build(tmp_path, raw)
    path = Path(first["database_path"])
    manifest_path = path.with_suffix(".db.manifest.json")
    previous_manifest = manifest_path.read_bytes()
    make_raw(tmp_path, snapshot="test-excerpt-b")
    def broken(connection, *args, **kwargs):
        connection.execute("DELETE FROM drugs_fts")
        connection.commit()
        raise RuntimeError("import failure on staging only")
    monkeypatch.setattr("scripts.build_database.import_sources", broken)
    with pytest.raises(RuntimeError, match="staging"):
        run_build(tmp_path, raw)
    assert sha256_file(path) == first["sha256"]
    assert manifest_path.read_bytes() == previous_manifest
    assert not list(tmp_path.glob("*.build.lock"))
    assert not list(tmp_path.glob(".*.building_*"))


def test_corrupt_source_never_replaces_valid_database(tmp_path):
    raw = make_raw(tmp_path)
    first = run_build(tmp_path, raw)
    manifest = json.loads((raw / "manifest.json").read_text())
    source = raw / manifest["files"]["PA_confezioni"]["path"]
    source.write_bytes(source.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="Integrità"):
        run_build(tmp_path, raw)
    assert sha256_file(Path(first["database_path"])) == first["sha256"]


def test_demo_destination_and_simulated_records_are_rejected(tmp_path):
    raw = make_raw(tmp_path)
    with pytest.raises(ValueError, match="demo"):
        run_build(tmp_path, raw, name="demo.sqlite3")
    result = run_build(tmp_path, raw)
    path = Path(result["database_path"])
    with Database(path) as db:
        db.connection.execute("UPDATE drugs SET is_simulated=1 WHERE aic='012745028'")
        db.connection.commit()
    digest = sha256_file(path)
    with pytest.raises(ValueError, match="simulati"):
        run_build(tmp_path, raw)
    assert sha256_file(path) == digest


def test_v1_migration_preserves_rows_and_legacy_api(tmp_path):
    path = tmp_path / "legacy.db"
    c = sqlite3.connect(path)
    c.executescript((FIXTURES / "schema_v1.sql").read_text(encoding="utf-8"))
    c.execute("INSERT INTO drugs VALUES (?,?,?,?,?,?,?,?,?)", (
        "012745028", "TACHIPIRINA", "500 MG", "Compressa", "10 COMPRESSE", 1,
        SOURCES["confezioni_fornitura"], "2026-12-01T13:39:49+00:00", 0))
    c.execute("INSERT INTO drug_ingredients VALUES (?,?,?)", ("012745028", "PARACETAMOLO", None))
    c.commit()
    c.close()
    add_test_only_commercial_data(path)
    from src.models import DrugIngredient
    with Database(path) as db:
        db.initialize()
        db.initialize()
        assert db.connection.execute("PRAGMA user_version").fetchone()[0] == 2
        assert len(db.list_drugs()) == 1 and db.get_drug("012745028").dosage == "500 MG"
        db.upsert_ingredient(DrugIngredient(drug_aic="012745028", ingredient="PARACETAMOLO", strength="500 mg"))
        assert db.connection.execute("SELECT count(*) FROM drug_ingredients").fetchone()[0] == 1
        assert db.connection.execute("SELECT strength FROM drug_ingredients").fetchone()[0] == "500 mg"
        assert db.connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.connection.execute("SELECT count(*) FROM sellers").fetchone()[0] == 1
        assert db.connection.execute("SELECT count(*) FROM raw_offers").fetchone()[0] == 1
        assert db.connection.execute("SELECT count(*) FROM verification_log").fetchone()[0] == 5
        assert db.connection.execute("SELECT count(*) FROM verified_index").fetchone()[0] == 0


def test_missing_dosage_model_is_readable_but_offer_not_publishable(tmp_path):
    raw = make_raw(tmp_path)
    result = run_build(tmp_path, raw)
    add_test_only_commercial_data(result["database_path"])
    with Database(result["database_path"]) as db:
        with db.connection:
            db.connection.execute("UPDATE drugs SET dosage=NULL WHERE aic='012745028'")
        assert db.get_drug("012745028").dosage is None
        with pytest.raises(PublicationError, match="incompleti"):
            db.publish_offer("unit-offer", now=datetime(2026, 12, 2, tzinfo=timezone.utc))


def test_removed_package_archived_without_deleting_offer_or_inferring_status(tmp_path):
    import pandas as pd

    raw = make_raw(tmp_path)
    first = run_build(tmp_path, raw)
    add_test_only_commercial_data(first["database_path"])
    make_raw(tmp_path, snapshot="test-excerpt-b")
    manifest_path = raw / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    entry = manifest["files"]["confezioni_fornitura"]
    path = raw / entry["path"]
    df = pd.read_csv(path, sep=";", dtype=str, keep_default_na=False)
    df[df.CODICE_AIC != "012745028"].to_csv(path, index=False, sep=";")
    entry.update(sha256=sha256_file(path), size_bytes=path.stat().st_size, format=inspect_format(path))
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    second = run_build(tmp_path, raw)
    with Database(second["database_path"]) as db:
        old = db.get_drug("012745028")
        assert old is not None and old.online_sale_allowed is False
        assert "012745028" not in {d.aic for d in db.list_drugs()}
        row = db.connection.execute("SELECT * FROM drugs WHERE aic='012745028'").fetchone()
        assert row["catalog_active"] == 0
        assert row["administrative_status"] == "UNKNOWN"
        assert row["administrative_status_raw"] == "Autorizzata"
        assert db.connection.execute("SELECT count(*) FROM raw_offers").fetchone()[0] == 1
        assert db.connection.execute("SELECT count(*) FROM verification_log").fetchone()[0] == 5
        assert db.connection.execute("SELECT count(*) FROM verified_index").fetchone()[0] == 0


def test_excerpt_cannot_accidentally_be_built_as_complete_production_snapshot(tmp_path):
    raw = make_raw(tmp_path)
    with pytest.raises(ValueError, match="estratti"):
        build_database(raw, tmp_path / "production.db", report=tmp_path / "report.md")
    assert not (tmp_path / "production.db").exists()
