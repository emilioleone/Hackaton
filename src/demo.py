"""Caricatore di fixture, non parte della pipeline di verifica reale."""

import json
from datetime import datetime, timedelta
from pathlib import Path

from src.database import Database, PublicationError, utc_now
from src.models import Drug, DrugIngredient, RawOffer, Seller, VerificationCheck

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "data" / "demo" / "fixtures.json"
EXTENDED_FIXTURE_PATH = FIXTURE_PATH.with_name("fixtures_extended.json")


def seed_demo(
    db: Database, *, now: datetime | None = None, extended: bool = False,
) -> dict[str, str]:
    """Idempotente su DB demo; rifiuta qualsiasi record reale preesistente.

    Ritorna per ogni offerta 'published' oppure la motivazione di esclusione.
    Il clock iniettabile permette test deterministici.
    """
    now = now or utc_now()
    for table in ("drugs", "sellers", "raw_offers", "verification_log"):
        if db.connection.execute(f"SELECT 1 FROM {table} WHERE is_simulated=0 LIMIT 1").fetchone():
            raise ValueError("Il database contiene dati reali: usare un DB demo separato")
    paths = (FIXTURE_PATH, EXTENDED_FIXTURE_PATH) if extended else (FIXTURE_PATH,)
    outcome = {}
    for path in paths:
        fixture = json.loads(path.read_text(encoding="utf-8"))
        outcome.update(_load_fixture(db, fixture, now))
    return outcome


def _load_fixture(db: Database, fixture: dict, now: datetime) -> dict[str, str]:
    if fixture["is_simulated"] is not True:
        raise ValueError("Dataset non simulato")
    for key, model, writer in (
        ("drugs", Drug, db.upsert_drug),
        ("ingredients", DrugIngredient, db.upsert_ingredient),
        ("sellers", Seller, db.upsert_seller),
        ("offers", RawOffer, db.upsert_raw_offer),
    ):
        for value in fixture[key]:
            writer(model.model_validate(value))
    outcome = {}
    expired = set(fixture.get("expired_offers", ()))
    for offer_id, scenario in fixture["check_scenarios"].items():
        check_time = now - timedelta(days=2) if offer_id in expired else now
        fingerprint = db.subject_hash(offer_id)
        for name, status in scenario.items():
            db.record_check(VerificationCheck(
                offer_id=offer_id, check_name=name, status=status, subject_hash=fingerprint,
                evidence_reference=f"fixture://SIMULATED/{offer_id}/{name}",
                details="SIMULAZIONE: nessuna verifica reale effettuata", checked_at=check_time,
                valid_until=check_time + timedelta(days=1), is_simulated=True,
            ))
        try:
            db.publish_offer(offer_id, now=check_time)
            outcome[offer_id] = "expired" if offer_id in expired else "published"
        except PublicationError as exc:
            outcome[offer_id] = str(exc)
    return outcome
