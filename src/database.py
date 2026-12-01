"""SQLite locale. La pubblicazione è l'unico punto di ingresso nell'indice verificato.

Il DB non costituisce un confine contro un processo che possiede accesso SQL arbitrario.
Usare l'API pubblica; l'account online in produzione dovrà avere accesso in sola lettura.
"""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from src.models import (
    REQUIRED_CHECKS, CheckStatus, Drug, DrugIngredient, RawOffer, Seller,
    VerificationCheck, VerifiedOffer,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(value: datetime) -> str:
    if value.utcoffset() is None:
        raise ValueError("Timezone obbligatoria")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


class PublicationError(ValueError):
    """Offerta non pubblicabile: esito fail-safe, nessun fallback permissivo."""


class Database:
    def __init__(self, path: str | Path, *, read_only: bool = False):
        self.path = str(path)
        target = Path(path).resolve().as_uri() + "?mode=ro" if read_only else self.path
        self.connection = sqlite3.connect(target, uri=read_only)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys=ON")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self) -> None:
        self.connection.close()

    def initialize(self) -> None:
        """Crea schema v1 idempotente; richiede SQLite con FTS5. Nessun download."""
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            raise RuntimeError(f"Schema non supportato: {version}")
        self.connection.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    def _upsert(self, table: str, model, key: tuple[str, ...]) -> None:
        data = model.model_dump(mode="json")
        for field, value in model.model_dump().items():
            if isinstance(value, datetime):
                data[field] = timestamp(value)
        columns = list(data)
        updates = ",".join(f"{c}=excluded.{c}" for c in columns if c not in key)
        sql = (f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)}) "
               f"ON CONFLICT({','.join(key)}) DO UPDATE SET {updates}")
        with self.connection:
            self.connection.execute(sql, list(data.values()))

    def upsert_drug(self, drug: Drug) -> None:
        self._upsert("drugs", drug, ("aic",))

    def upsert_ingredient(self, ingredient: DrugIngredient) -> None:
        self._upsert("drug_ingredients", ingredient, ("drug_aic", "ingredient"))

    def upsert_seller(self, seller: Seller) -> None:
        self._upsert("sellers", seller, ("seller_id",))

    def upsert_raw_offer(self, offer: RawOffer) -> None:
        self._upsert("raw_offers", offer, ("offer_id",))

    def list_drugs(self) -> list[Drug]:
        return [Drug.model_validate(dict(r)) for r in self.connection.execute(
            "SELECT * FROM drugs ORDER BY commercial_name, aic")]

    def _context(self, offer_id: str) -> tuple[RawOffer, Drug, Seller, list[DrugIngredient]]:
        row = self.connection.execute("SELECT * FROM raw_offers WHERE offer_id=?", (offer_id,)).fetchone()
        if row is None:
            raise PublicationError("Offerta inesistente")
        offer = RawOffer.model_validate(dict(row))
        drug = Drug.model_validate(dict(self.connection.execute(
            "SELECT * FROM drugs WHERE aic=?", (offer.drug_aic,)).fetchone()))
        seller = Seller.model_validate(dict(self.connection.execute(
            "SELECT * FROM sellers WHERE seller_id=?", (offer.seller_id,)).fetchone()))
        ingredients = [DrugIngredient.model_validate(dict(r)) for r in self.connection.execute(
            "SELECT * FROM drug_ingredients WHERE drug_aic=? ORDER BY ingredient", (drug.aic,))]
        return offer, drug, seller, ingredients

    def subject_hash(self, offer_id: str) -> str:
        """Fingerprint di offerta, confezione, ingredienti e venditore correnti."""
        offer, drug, seller, ingredients = self._context(offer_id)
        payload = [m.model_dump(mode="json") for m in (offer, drug, seller, *ingredients)]
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def record_check(self, check: VerificationCheck) -> None:
        """Appende un esito; invalida qualsiasi pubblicazione precedente dell'offerta."""
        data = check.model_dump(mode="json")
        data["checked_at"] = timestamp(check.checked_at)
        data["valid_until"] = timestamp(check.valid_until)
        with self.connection:
            self.connection.execute(
                f"INSERT INTO verification_log ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",
                list(data.values()),
            )

    def _validated_offer(self, offer_id: str, now: datetime) -> VerifiedOffer:
        offer, drug, seller, ingredients = self._context(offer_id)
        if not (offer.is_simulated == drug.is_simulated == seller.is_simulated):
            raise PublicationError("Dati simulati e reali mescolati")
        if drug.online_sale_allowed is not True or seller.authorized is not True:
            raise PublicationError("Autorizzazione o vendibilità mancanti/negative")
        if not seller.authorization_reference or not seller.authorization_reference.strip():
            raise PublicationError("Riferimento autorizzazione mancante")
        if not ingredients:
            raise PublicationError("Principi attivi mancanti")
        if urlparse(offer.url).hostname != seller.domain:
            raise PublicationError("Dominio offerta diverso dal venditore")
        if offer.price_cents is None or offer.currency != "EUR" or offer.available is not True:
            raise PublicationError("Prezzo, valuta o disponibilità non validi")
        if any(t > now for t in (offer.captured_at, drug.source_retrieved_at, seller.source_retrieved_at)):
            raise PublicationError("Snapshot datato nel futuro")
        fingerprint = self.subject_hash(offer_id)
        # L'ultimo esito inserito per ogni controllo è autorevole, anche se negativo.
        rows = self.connection.execute("""
            SELECT v.* FROM verification_log v JOIN (
                SELECT check_name, max(id) AS latest FROM verification_log
                WHERE offer_id=? GROUP BY check_name
            ) x ON v.id=x.latest
        """, (offer_id,)).fetchall()
        checks = [VerificationCheck.model_validate({k: r[k] for k in r.keys() if k != "id"}) for r in rows]
        if {c.check_name for c in checks} != REQUIRED_CHECKS:
            raise PublicationError("Controlli obbligatori incompleti")
        for c in checks:
            if (c.status != CheckStatus.PASS or c.subject_hash != fingerprint
                    or c.is_simulated != offer.is_simulated or not c.checked_at <= now < c.valid_until):
                raise PublicationError(f"Controllo non valido: {c.check_name.value}")
        return VerifiedOffer(offer=offer, verified_at=now,
                             expires_at=min(c.valid_until for c in checks), subject_hash=fingerprint)

    def publish_offer(self, offer_id: str, *, now: datetime | None = None) -> VerifiedOffer:
        """Offline: valida e pubblica atomicamente; su errore rimuove l'offerta dall'indice."""
        now = now or utc_now()
        timestamp(now)
        # BEGIN IMMEDIATE impedisce modifiche concorrenti durante la verifica dello snapshot.
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self.connection.execute("DELETE FROM verified_index WHERE offer_id=?", (offer_id,))
            result = self._validated_offer(offer_id, now)
            self.connection.execute("INSERT INTO verified_index VALUES (?,?,?,?)", (
                offer_id, result.subject_hash, timestamp(now), timestamp(result.expires_at)))
        except Exception:
            self.connection.commit()  # mantiene l'eventuale revoca fail-safe
            raise
        else:
            self.connection.commit()
        return result

    def read_verified_offers(self, drug_aic: str, *, now: datetime | None = None) -> list[VerifiedOffer]:
        """Online: solo letture locali e filtro di validità; nessuna verifica web o scrittura.

        Ricontrolla l'integrità dei dati e degli esiti già memorizzati per non esporre record
        scaduti o incoerenti. Non acquisisce nuove evidenze e non pubblica offerte.
        """
        owns_transaction = not self.connection.in_transaction
        if owns_transaction:
            self.connection.execute("BEGIN")
        try:
            return self._read_verified_snapshot(drug_aic, now=now)
        finally:
            if owns_transaction:
                self.connection.rollback()  # chiude lo snapshot di sola lettura

    def _read_verified_snapshot(self, drug_aic: str, *, now: datetime | None) -> list[VerifiedOffer]:
        now = now or utc_now()
        timestamp(now)
        rows = self.connection.execute("""
            SELECT v.* FROM verified_index v JOIN raw_offers r USING(offer_id)
            WHERE r.drug_aic=? AND v.verified_at<=? AND v.expires_at>?
            ORDER BY r.price_cents, v.offer_id
        """, (drug_aic, timestamp(now), timestamp(now))).fetchall()
        result = []
        for row in rows:
            try:
                current = self._validated_offer(row["offer_id"], now)
                if current.subject_hash != row["subject_hash"]:
                    continue
                result.append(current.model_copy(update={
                    "verified_at": datetime.fromisoformat(row["verified_at"]),
                }))
            except (ValueError, TypeError):
                continue  # record incoerenti esclusi, mai fallback a raw_offers
        return result
