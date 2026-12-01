"""Ricerca locale per confezione e accesso ai risultati pubblicati."""

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from datetime import datetime

from rapidfuzz.fuzz import ratio

from src.database import Database, timestamp, utc_now
from src.models import REQUIRED_CHECKS, Drug, SearchResult, Seller, VerificationCheck


from src.search.query import (
    FORMS, UNITS, ParsedQuery, concentrations, measures, parse_query, tokens,
)


class SearchState(StrEnum):
    EXACT_MATCH = "EXACT_MATCH"
    AMBIGUOUS = "AMBIGUOUS"
    CONFIRM_MATCH = "CONFIRM_MATCH"
    NOT_FOUND = "NOT_FOUND"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    ELIGIBILITY_UNKNOWN = "ELIGIBILITY_UNKNOWN"
    NO_VERIFIED_OFFERS = "NO_VERIFIED_OFFERS"
    RESULTS_AVAILABLE = "RESULTS_AVAILABLE"


def resolution_state(result: SearchResult) -> SearchState:
    if result.needs_disambiguation:
        return SearchState.AMBIGUOUS
    if result.selected_drug is not None:
        return SearchState.EXACT_MATCH
    return SearchState.CONFIRM_MATCH if result.candidates else SearchState.NOT_FOUND


def search_state(result: SearchResult) -> SearchState:
    resolution = resolution_state(result)
    if resolution != SearchState.EXACT_MATCH:
        return resolution
    drug = result.selected_drug
    if drug.online_sale_allowed is False:
        return SearchState.NOT_ELIGIBLE
    if drug.online_sale_allowed is None:
        return SearchState.ELIGIBILITY_UNKNOWN
    return SearchState.RESULTS_AVAILABLE if result.offers else SearchState.NO_VERIFIED_OFFERS


@dataclass(frozen=True)
class IndexStats:
    medicines: int
    packages: int
    sellers: int
    analyzed: int
    admitted: int
    excluded: int
    unverifiable: int
    covered_packages: int
    latest_check: str | None
    reasons: Counter[str]
    acquired: int
    published: int
    expired: int
    expired_evidence: int
    outcomes: Counter[str]
    latest_acquisition: str | None


class SearchEngine:
    """Usare con un database in sola lettura e una transazione per richiesta."""

    def __init__(self, db: Database, *, is_simulated: bool, now: datetime | None = None):
        self.db = db
        self.mode = is_simulated
        self._now = now
        self.schema_version = db.connection.execute("PRAGMA user_version").fetchone()[0]
        if self.schema_version not in ({1, 2} if self.mode else {2}):
            raise ValueError("Versione del database incompatibile.")
        for table in ("drugs", "sellers", "raw_offers", "verification_log"):
            if db.connection.execute(
                f"SELECT 1 FROM {table} WHERE is_simulated != ? LIMIT 1", (self.mode,)
            ).fetchone():
                raise ValueError("Il database contiene dati incompatibili con la modalità configurata.")

    @property
    def now(self) -> datetime:
        return self._now or utc_now()

    def ingredients(self, aic: str) -> tuple[str, ...]:
        return tuple(row[0] for row in self.db.connection.execute(
            "SELECT DISTINCT ingredient FROM drug_ingredients WHERE drug_aic=? AND ingredient IS NOT NULL ORDER BY ingredient", (aic,)
        ))

    def _catalog_by_aic(self, aics) -> list[Drug]:
        aics = sorted(set(aics))
        fields = ",".join(f"d.{name}" for name in Drug.model_fields)
        active = " AND d.catalog_active=1" if self.schema_version == 2 else ""
        result = []
        for offset in range(0, len(aics), 500):
            chunk = aics[offset:offset + 500]
            rows = self.db.connection.execute(
                f"SELECT {fields} FROM drugs d WHERE d.aic IN ({','.join('?' for _ in chunk)}){active}", chunk
            )
            result.extend(Drug.model_validate(dict(row)) for row in rows)
        return result

    def _ingredient_tokens(self, aics) -> dict:
        result = {}
        aics = sorted(set(aics))
        for offset in range(0, len(aics), 500):
            chunk = aics[offset:offset + 500]
            for row in self.db.connection.execute(
                f"SELECT DISTINCT drug_aic,ingredient FROM drug_ingredients WHERE drug_aic IN ({','.join('?' for _ in chunk)})",
                chunk,
            ):
                result.setdefault(row["drug_aic"], []).append(tokens(row["ingredient"]))
        return result

    def _fuzzy_aics(self, parsed: ParsedQuery) -> set[str]:
        needle = " ".join(parsed.identity)
        if len(needle) < 4:
            return set()
        active = " WHERE catalog_active=1" if self.schema_version == 2 else ""
        fuzzy_aics = set()
        for column, table in (("commercial_name", "drugs"), ("ingredient", "drug_ingredients")):
            values = self.db.connection.execute(f"SELECT DISTINCT {column} FROM {table}" + (active if table == "drugs" else ""))
            matched = []
            for row in values:
                identity = tokens(row[0])
                identities = [identity]
                if self.mode:
                    identities.append(tuple(word for word in identity if word != "simulato"))
                if max(ratio(needle, " ".join(value)) for value in identities) >= 82:
                    matched.append(row[0])
            key = "aic" if table == "drugs" else "drug_aic"
            for offset in range(0, len(matched), 500):
                chunk = matched[offset:offset + 500]
                fuzzy_aics.update(row[0] for row in self.db.connection.execute(
                    f"SELECT DISTINCT {key} FROM {table} WHERE {column} IN ({','.join('?' for _ in chunk)})", chunk
                ))
        return fuzzy_aics

    def _candidates(self, parsed: ParsedQuery) -> tuple[tuple[Drug, ...], bool]:
        if parsed.invalid_aic or not (parsed.aic or parsed.identity):
            return (), False
        fts = {}
        if parsed.aic:
            catalog = self._catalog_by_aic([parsed.aic])
            if not parsed.words:
                return tuple(catalog), False
        else:
            expression = " AND ".join('"' + word + '"*' for word in parsed.identity)
            fts = dict.fromkeys(row[0] for row in self.db.connection.execute(
                "SELECT aic FROM drugs_fts WHERE drugs_fts MATCH ? ORDER BY rank,aic", (expression,)
            ))
            fts = {aic: index for index, aic in enumerate(fts)}
            catalog = self._catalog_by_aic(fts)
        requested = set(parsed.words)

        def rank(catalog, *, exact):
            ingredients = self._ingredient_tokens(drug.aic for drug in catalog)
            matches, fuzzy = [], []
            for drug in catalog:
                name = tokens(drug.commercial_name)
                names = [name]
                if drug.is_simulated:
                    names.append(tuple(word for word in name if word != "simulato"))
                active = ingredients.get(drug.aic, ())
                identities = [*names, *active]
                dosage, form, package = map(tokens, (drug.dosage, drug.formulation, drug.package))
                qualifiers = set(dosage) | set(form) | set(package)
                if (not parsed.strengths_or_volumes <= (measures(dosage, UNITS) | measures(package, UNITS))
                        or not parsed.package_size <= measures(package, FORMS)
                        or not parsed.pharmaceutical_form <= qualifiers
                        or not parsed.concentrations <= (concentrations(drug.dosage) | concentrations(drug.package))):
                    continue
                remaining = tuple(word for word in parsed.words if word not in qualifiers)
                if exact and (requested <= qualifiers.union(*identities) or drug.aic in fts):
                    priority = 0 if remaining in names else 1 if remaining in active else 2
                    matches.append((priority, fts.get(drug.aic, len(fts)), drug.aic, drug))
                    continue
                if parsed.aic or any(word[0].isdigit() or word in UNITS | FORMS for word in remaining):
                    continue
                needle = " ".join(remaining)
                if len(needle) >= 4:
                    score = max(ratio(needle, " ".join(identity)) for identity in identities)
                    if score >= 82:
                        fuzzy.append((score, drug))
            return matches, fuzzy

        matches, _ = rank(catalog, exact=True)
        if matches:
            return tuple(match[-1] for match in sorted(matches)), False
        if parsed.aic:
            return (), False
        _, fuzzy = rank(self._catalog_by_aic(self._fuzzy_aics(parsed)), exact=False)
        fuzzy.sort(key=lambda item: (-item[0], item[1].aic))
        return tuple(drug for score, drug in fuzzy if score >= fuzzy[0][0] - 4), bool(fuzzy)

    def search(self, query: str, *, selected_aic: str | None = None) -> SearchResult:
        query = query.strip() or "Ricerca vuota"
        candidates, approximate = self._candidates(parse_query(query)) if len(query) <= 160 else ((), False)
        selected = next((drug for drug in candidates if drug.aic == selected_aic), None)
        if selected is None:
            if len(candidates) != 1 or approximate:
                return SearchResult(query=query, candidates=candidates, needs_disambiguation=len(candidates) > 1)
            selected = candidates[0]
        offers = ()
        if selected.online_sale_allowed is True:
            offers = tuple(sorted(self.db.read_verified_offers(selected.aic, now=self.now),
                                  key=lambda item: (item.offer.seller_id, item.offer.offer_id)))
        return SearchResult(query=query, candidates=candidates, selected_drug=selected, offers=offers)

    def latest_index_update(self) -> str | None:
        return self.db.connection.execute("SELECT max(verified_at) FROM verified_index").fetchone()[0]

    def block_reason(self, aic: str) -> str | None:
        if self.schema_version != 2 or self.mode:
            return None
        row = self.db.connection.execute(
            "SELECT administrative_status,supply_regime,supply_regime_raw FROM drugs WHERE aic=?", (aic,)
        ).fetchone()
        if not row:
            return None
        if row["administrative_status"] == "Sospesa":
            return "Stato amministrativo AIFA: Sospesa."
        if row["supply_regime"] not in {"OTC", "SOP", "UNKNOWN"}:
            return f"Regime AIFA {row['supply_regime']}: {row['supply_regime_raw']}"
        return None

    def examples(self) -> tuple[str, ...]:
        rows = self.db.connection.execute(
            "SELECT DISTINCT commercial_name FROM drugs ORDER BY commercial_name LIMIT 3"
        )
        names = [row[0].removesuffix(" SIMULATO") if self.mode else row[0] for row in rows]
        return tuple(names)

    def seller(self, seller_id: str) -> Seller:
        row = self.db.connection.execute(
            "SELECT * FROM sellers WHERE seller_id=? AND is_simulated=?", (seller_id, self.mode)
        ).fetchone()
        return Seller.model_validate(dict(row))

    def evidence(self, drug_aic: str, offer_id: str) -> tuple[VerificationCheck, ...]:
        """Espone gli esiti dello snapshot pubblicato e ancora valido."""
        offer = next(
            (offer for offer in self.db.read_verified_offers(drug_aic, now=self.now)
             if offer.offer.offer_id == offer_id),
            None,
        )
        if offer is None:
            return ()
        rows = self.db.connection.execute("""
            SELECT v.* FROM verification_log v JOIN (
                SELECT max(id) AS latest FROM verification_log
                WHERE offer_id=? GROUP BY check_name
            ) x ON v.id=x.latest
            WHERE v.subject_hash=? AND v.is_simulated=?
            ORDER BY v.check_name
        """, (offer_id, offer.subject_hash, self.mode))
        return tuple(
            VerificationCheck.model_validate({key: row[key] for key in row.keys() if key != "id"})
            for row in rows
        )

    def index_counts(self) -> tuple[int, int, int]:
        stats = self.index_stats()
        return stats.analyzed, stats.admitted, stats.excluded

    def index_stats(self) -> IndexStats:
        now = self.now
        now_sql = timestamp(now)
        connection = self.db.connection
        medicines, packages = connection.execute(
            "SELECT count(DISTINCT commercial_name), count(*) FROM drugs"
        ).fetchone()
        published, expired = connection.execute(
            "SELECT count(*), count(CASE WHEN expires_at<=? THEN 1 END) FROM verified_index",
            (now_sql,),
        ).fetchone()
        aics = connection.execute(
            "SELECT DISTINCT r.drug_aic FROM verified_index v JOIN raw_offers r USING(offer_id) "
            "WHERE v.verified_at<=? AND v.expires_at>?",
            (now_sql, now_sql),
        ).fetchall()
        offers = [offer.offer for row in aics
                  for offer in self.db.read_verified_offers(row[0], now=now)]
        admitted = {offer.offer_id for offer in offers}
        latest = {}
        last_check = None
        outcomes = Counter()
        for row in connection.execute(
            "SELECT offer_id, status, checked_at, valid_until FROM verification_log "
            "WHERE id IN (SELECT max(id) FROM verification_log GROUP BY offer_id, check_name)"
        ):
            latest.setdefault(row["offer_id"], []).append(row)
            last_check = max(last_check or row["checked_at"], row["checked_at"])
            outcomes[row["status"]] += 1
        reasons = Counter()
        for offer_id, checks in latest.items():
            if offer_id in admitted:
                continue
            statuses = {check["status"] for check in checks}
            if "fail" in statuses:
                reasons["Controllo negativo"] += 1
            elif "uncertain" in statuses or len(checks) < len(REQUIRED_CHECKS):
                reasons["Esiti incerti o incompleti"] += 1
            elif any(not datetime.fromisoformat(check["checked_at"]) <= now
                     < datetime.fromisoformat(check["valid_until"]) for check in checks):
                reasons["Controlli fuori validità"] += 1
            else:
                reasons["Offerta fuori indice"] += 1
        acquired, latest_acquisition = connection.execute(
            "SELECT count(*), max(captured_at) FROM raw_offers"
        ).fetchone()
        expired_evidence = sum(
            any(check["valid_until"] <= now_sql for check in checks)
            for checks in latest.values()
        )
        pending = acquired - len(latest)
        return IndexStats(
            medicines, packages, len({offer.seller_id for offer in offers}), len(latest),
            len(admitted), len(latest) - len(admitted),
            reasons["Esiti incerti o incompleti"] + pending,
            len({offer.drug_aic for offer in offers}), last_check, reasons,
            acquired, published, expired, expired_evidence, outcomes, latest_acquisition,
        )
