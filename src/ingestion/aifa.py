"""Import reale AIFA in SQLite v2; nessuna acquisizione venditori o creazione offerte."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

from src.ingestion.aifa_files import SOURCES, read_csv_strings, sha256_file
from src.ingestion.normalization import (
    normalize_administrative_status, normalize_name, normalize_supply,
    null_if_blank, parse_description, preliminary_eligibility,
)

IMPORTER_VERSION = "2.0.0"
DRUG_COLUMNS = (
    "CODICE_AIC", "COD_FARMACO", "COD_CONFEZIONE", "DENOMINAZIONE", "DESCRIZIONE",
    "CODICE_DITTA", "RAGIONE_SOCIALE", "STATO_AMMINISTRATIVO", "TIPO_PROCEDURA", "FORMA",
    "CODICE_ATC", "PA_ASSOCIATI", "FORNITURA", "LINK_FI", "LINK_RCP",
)
PA_COLUMNS = ("CODICE_AIC", "PRINCIPIO_ATTIVO", "QUANTITA", "UNITA_MISURA")


@dataclass
class AifaSources:
    manifest: dict
    files: dict
    drugs: pd.DataFrame
    ingredients: pd.DataFrame


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def raw_text_or_null(value: str) -> str | None:
    return value if value.strip() else None


def code_hash() -> str:
    root = Path(__file__).resolve().parents[2]
    names = ("src/schema.sql", "src/migrations.py", "src/models.py", "src/database.py",
             "src/ingestion/aifa.py", "src/ingestion/aifa_files.py", "src/ingestion/normalization.py",
             "scripts/build_database.py")
    digest = hashlib.sha256()
    for name in names:
        digest.update(name.encode())
        digest.update((root / name).read_bytes())
    return digest.hexdigest()


def validate_downloads(raw_dir: Path) -> tuple[dict, dict]:
    """Manifest ufficiale, percorsi locali, dimensioni e hash verificati realmente."""
    raw_dir = raw_dir.resolve()
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("is_simulated") is not False or manifest.get("schema_version") != 1:
        raise ValueError("Manifest ufficiale v1 richiesto")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", manifest["snapshot_id"]):
        raise ValueError("Identificativo snapshot non valido")
    files = {}
    for name, url in SOURCES.items():
        entry = manifest["files"][name]
        if entry["source_url"] != url:
            raise ValueError(f"Fonte non ufficiale per {name}")
        path = (raw_dir / entry["path"]).resolve()
        if raw_dir not in path.parents:
            raise ValueError("Percorso sorgente esterno alla directory raw")
        stat = path.stat()
        digest = sha256_file(path)
        if stat.st_size <= 0 or stat.st_size != entry["size_bytes"] or digest != entry["sha256"]:
            raise ValueError(f"Integrità dello snapshot non valida: {name}")
        files[name] = {
            "absolute_path": str(path), "size_bytes": stat.st_size,
            "mtime_utc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            "sha256": digest, "matches_manifest": True,
            "direct_path_exists": (raw_dir / (name + ".csv")).is_file(),
        }
    stat = manifest_path.stat()
    files["manifest"] = {
        "absolute_path": str(manifest_path), "size_bytes": stat.st_size,
        "mtime_utc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        "sha256": sha256_file(manifest_path),
    }
    return manifest, files


def load_sources(raw_dir: Path) -> AifaSources:
    manifest, files = validate_downloads(raw_dir)
    drugs, _ = read_csv_strings(Path(files["confezioni_fornitura"]["absolute_path"]))
    ingredients, _ = read_csv_strings(Path(files["PA_confezioni"]["absolute_path"]))
    for name, frame, required in (("confezioni_fornitura", drugs, DRUG_COLUMNS), ("PA_confezioni", ingredients, PA_COLUMNS)):
        if not set(required) <= set(frame.columns):
            raise ValueError(f"Colonne ufficiali richieste mancanti in {name}")
        if not frame.CODICE_AIC.str.fullmatch(r"[0-9]{9}").all():
            raise ValueError(f"AIC non conformi a 9 cifre in {name}: nessuna correzione automatica")
    if not drugs.CODICE_AIC.is_unique:
        raise ValueError("AIC duplicati nell'anagrafica: import interrotto")
    if drugs.DENOMINAZIONE.str.strip().eq("").any():
        raise ValueError("Denominazioni mancanti: contratto Drug non soddisfatto")
    return AifaSources(manifest, files, drugs, ingredients)


def batches(values: Iterable[tuple], size=5000):
    batch = []
    for value in values:
        batch.append(value)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def input_metrics(sources: AifaSources) -> dict:
    left, right = sources.drugs, sources.ingredients
    left_keys, right_keys = set(left.CODICE_AIC), set(right.CODICE_AIC)
    matched = right.CODICE_AIC.isin(left_keys)
    pairs = right.groupby(["CODICE_AIC", "PRINCIPIO_ATTIVO"], dropna=False).size()
    return {
        "drugs": len(left), "drug_aic_distinct": len(left_keys), "pa_rows": len(right),
        "pa_distinct_aic": len(right_keys), "matched_pa_rows": int(matched.sum()),
        "unmatched_pa_rows": int((~matched).sum()), "common_aic": len(left_keys & right_keys),
        "pa_only_aic": len(right_keys-left_keys), "drugs_without_pa": len(left_keys-right_keys),
        "duplicate_ingredient_groups_all_pa": int(pairs.gt(1).sum()),
        "duplicate_ingredient_excess_all_pa": int((pairs-1).clip(lower=0).sum()),
        "exact_duplicate_drug_rows": int(left.duplicated().sum()),
        "exact_duplicate_pa_rows": int(right.duplicated().sum()),
    }


def import_sources(connection, sources: AifaSources, *, build_code_hash: str, built_at: str) -> dict:
    """Import transazionale sulla copia temporanea, con INSERT di ogni riga PA."""
    snapshot = sources.manifest["snapshot_id"]
    metrics = input_metrics(sources)
    left, right = sources.drugs, sources.ingredients
    matched_aic = set(left.CODICE_AIC)
    pa_names = {}
    for aic, ingredient in right[["CODICE_AIC", "PRINCIPIO_ATTIVO"]].itertuples(index=False, name=None):
        if aic in matched_aic and normalize_name(ingredient) not in (None, "n.d.", "non nota"):
            pa_names.setdefault(aic, set()).add(normalize_name(ingredient))
    multi_aic = {aic for aic, names in pa_names.items() if len(names) > 1 or any("/" in s for s in names)}
    trigger_names = ("drugs_fts_insert", "drugs_fts_update", "drugs_fts_delete",
                     "ingredient_insert", "ingredient_update", "ingredient_delete")
    trigger_definitions = [r[0] for r in connection.execute(
        f"SELECT sql FROM sqlite_master WHERE type='trigger' AND name IN ({','.join('?' for _ in trigger_names)})",
        trigger_names)]
    connection.execute("BEGIN IMMEDIATE")
    try:
        for name in trigger_names:
            connection.execute(f"DROP TRIGGER IF EXISTS {name}")
        manifest_json = json.dumps(sources.manifest, ensure_ascii=False, sort_keys=True)
        previous = connection.execute("SELECT download_manifest_json FROM aifa_snapshots WHERE snapshot_id=?", (snapshot,)).fetchone()
        if previous and previous[0] != manifest_json:
            raise ValueError("Stesso snapshot_id con manifest diverso: collisione di provenienza")
        connection.execute("INSERT OR IGNORE INTO aifa_snapshots VALUES (?,?,?,?,?)",
                           (snapshot, manifest_json, built_at, IMPORTER_VERSION, build_code_hash))
        connection.execute("CREATE TEMP TABLE current_aifa(aic TEXT PRIMARY KEY)")
        connection.executemany("INSERT INTO current_aifa VALUES (?)", ((aic,) for aic in left.CODICE_AIC))
        # Tutto il catalogo viene aggiornato o archiviato: i vecchi esiti non certificano il nuovo snapshot.
        revoked = connection.execute("SELECT count(*) FROM verified_index").fetchone()[0]
        connection.execute("DELETE FROM verified_index")
        connection.execute("""UPDATE drugs SET catalog_active=0, online_sale_allowed=0,
            online_eligibility='NOT_ELIGIBLE', administrative_status='UNKNOWN'
            WHERE aic NOT IN (SELECT aic FROM current_aifa)""")
        connection.execute("DELETE FROM drug_ingredients WHERE drug_aic IN (SELECT aic FROM current_aifa)")
        source_entry = sources.manifest["files"]["confezioni_fornitura"]
        drug_fields = (
            "aic", "commercial_name", "dosage", "formulation", "package", "online_sale_allowed",
            "source_url", "source_retrieved_at", "is_simulated", "normalized_name",
            "dosage_text", "dosage_value", "dosage_unit", "pharmaceutical_form", "package_size", "package_unit",
            "parsing_status", "parsing_notes", "supply_regime_raw", "supply_regime", "administrative_status_raw",
            "administrative_status", "online_eligibility", "source_snapshot_id", "source_row", "catalog_active",
        )
        sql = (f"INSERT INTO drugs({','.join(drug_fields)}) VALUES({','.join('?' for _ in drug_fields)}) "
               "ON CONFLICT(aic) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in drug_fields if c != "aic"))
        def drug_rows():
            for row_number, values in enumerate(left.itertuples(index=False, name=None), 1):
                row = dict(zip(left.columns, values))
                aic = row["CODICE_AIC"]
                parsed = parse_description(row["DESCRIZIONE"], row["FORMA"], multi_ingredient=aic in multi_aic)
                status = normalize_administrative_status(row["STATO_AMMINISTRATIVO"])
                supply = normalize_supply(row["FORNITURA"])
                eligibility = preliminary_eligibility(status, supply)
                yield (
                    aic, row["DENOMINAZIONE"], parsed["dosage_text"], raw_text_or_null(row["FORMA"]),
                    raw_text_or_null(row["DESCRIZIONE"]), {"ELIGIBLE": 1, "NOT_ELIGIBLE": 0, "UNKNOWN": None}[eligibility],
                    source_entry["source_url"], source_entry["downloaded_at"], 0, normalize_name(row["DENOMINAZIONE"]),
                    parsed["dosage_text"], parsed["dosage_value"], parsed["dosage_unit"], parsed["pharmaceutical_form"],
                    parsed["package_size"], parsed["package_unit"], parsed["parsing_status"],
                    json.dumps(parsed["parsing_notes"], ensure_ascii=False), raw_text_or_null(row["FORNITURA"]), supply,
                    raw_text_or_null(row["STATO_AMMINISTRATIVO"]), status, eligibility, snapshot, row_number, 1,
                )
        for batch in batches(drug_rows()):
            connection.executemany(sql, batch)
        def raw_drug_rows():
            for row_number, values in enumerate(left.itertuples(index=False, name=None), 1):
                row = dict(zip(left.columns, values))
                yield snapshot, row_number, row["CODICE_AIC"], json.dumps(row, ensure_ascii=False)
        for batch in batches(raw_drug_rows()):
            connection.executemany("INSERT OR IGNORE INTO aifa_drugs_raw VALUES (?,?,?,?)", batch)

        raw_batch, ingredient_batch = [], []
        for row_number, values in enumerate(right.itertuples(index=False, name=None), 1):
            row = dict(zip(right.columns, values))
            aic, ingredient = row["CODICE_AIC"], row["PRINCIPIO_ATTIVO"]
            quantity, unit = null_if_blank(row["QUANTITA"]), null_if_blank(row["UNITA_MISURA"])
            matched = aic in matched_aic
            raw_batch.append((snapshot, row_number, aic, ingredient if ingredient.strip() else None,
                              quantity, unit, int(matched), json.dumps(row, ensure_ascii=False)))
            if matched:
                if not ingredient.strip():
                    raise ValueError(f"Ingrediente mancante alla riga PA {row_number}: conservare snapshot, rivedere contratto")
                strength = f"{quantity} {unit}" if quantity and unit and unit != "N.D." else None
                ingredient_batch.append((aic, ingredient, strength, normalize_name(ingredient), quantity, unit, snapshot, row_number))
            if len(raw_batch) >= 5000:
                _insert_pa_batches(connection, raw_batch, ingredient_batch)
                raw_batch, ingredient_batch = [], []
        _insert_pa_batches(connection, raw_batch, ingredient_batch)
        # Stesso indice del Computer 2: un'unica costruzione batch, non un motore alternativo.
        connection.execute("DELETE FROM drugs_fts")
        connection.execute("""INSERT INTO drugs_fts
            SELECT d.aic,d.commercial_name,d.dosage,d.formulation,d.package,coalesce(i.names,'')
            FROM drugs d LEFT JOIN (
                SELECT drug_aic,group_concat(ingredient,' ') AS names FROM drug_ingredients GROUP BY drug_aic
            ) i ON i.drug_aic=d.aic WHERE d.catalog_active=1""")
        for sql_trigger in trigger_definitions:
            connection.execute(sql_trigger)
        connection.execute("DROP TABLE current_aifa")
        connection.execute("""INSERT INTO aifa_build VALUES (1,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET snapshot_id=excluded.snapshot_id,built_at=excluded.built_at,
            importer_version=excluded.importer_version,code_hash=excluded.code_hash,summary_json=excluded.summary_json""",
                           (snapshot, built_at, IMPORTER_VERSION, build_code_hash, json.dumps(metrics, sort_keys=True)))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {**metrics, "revoked_verified_offers": revoked}


def _insert_pa_batches(connection, raw_batch, ingredient_batch):
    connection.executemany("INSERT OR IGNORE INTO aifa_pa_raw VALUES (?,?,?,?,?,?,?,?)", raw_batch)
    connection.executemany("""INSERT INTO drug_ingredients
        (drug_aic,ingredient,strength,ingredient_normalized,quantity,unit,source_snapshot_id,source_row)
        VALUES (?,?,?,?,?,?,?,?)""", ingredient_batch)


def validate_database(connection, sources: AifaSources) -> dict:
    """Conteggi, identità riga per riga, collisioni, FK, FTS e query reali."""
    snapshot = sources.manifest["snapshot_id"]
    expected = input_metrics(sources)
    def scalar(sql, args=()):
        return connection.execute(sql, args).fetchone()[0]
    counts = {
        "drugs": scalar("SELECT count(*) FROM drugs WHERE catalog_active=1"),
        "drug_aic_distinct": scalar("SELECT count(DISTINCT aic) FROM drugs WHERE catalog_active=1"),
        "pa_rows": scalar("SELECT count(*) FROM aifa_pa_raw WHERE snapshot_id=?", (snapshot,)),
        "matched_pa_rows": scalar("SELECT count(*) FROM drug_ingredients WHERE source_snapshot_id=?", (snapshot,)),
        "unmatched_pa_rows": scalar("SELECT count(*) FROM aifa_pa_raw WHERE snapshot_id=? AND matched=0", (snapshot,)),
    }
    for key, actual in counts.items():
        if actual != expected[key]:
            raise ValueError(f"Riconciliazione {key}: {actual}, atteso {expected[key]}")
    wrong_rows = scalar("""SELECT count(*) FROM aifa_pa_raw r LEFT JOIN drug_ingredients i
        ON i.source_snapshot_id=r.snapshot_id AND i.source_row=r.source_row
        WHERE r.snapshot_id=? AND r.matched=1 AND
        (i.id IS NULL OR i.drug_aic IS NOT r.aic OR i.ingredient IS NOT r.ingredient
         OR i.quantity IS NOT r.quantity OR i.unit IS NOT r.unit)""", (snapshot,))
    if wrong_rows:
        raise ValueError(f"Righe PA non preservate: {wrong_rows}")
    raw_drugs = scalar("SELECT count(*) FROM aifa_drugs_raw WHERE snapshot_id=?", (snapshot,))
    if raw_drugs != expected["drugs"]:
        raise ValueError("Staging anagrafica incompleto")
    collision_mismatch = scalar("""SELECT count(*) FROM (
        SELECT aic,ingredient,count(*) AS n FROM aifa_pa_raw WHERE snapshot_id=? AND matched=1 GROUP BY aic,ingredient
        EXCEPT SELECT drug_aic,ingredient,count(*) FROM drug_ingredients WHERE source_snapshot_id=? GROUP BY drug_aic,ingredient
    )""", (snapshot, snapshot))
    if collision_mismatch:
        raise ValueError("Granularità AIC/ingrediente non preservata")
    foreign_keys = [tuple(r) for r in connection.execute("PRAGMA foreign_key_check")]
    integrity = [r[0] for r in connection.execute("PRAGMA integrity_check")]
    if foreign_keys or integrity != ["ok"]:
        raise ValueError(f"Integrità DB fallita: {integrity}, FK: {foreign_keys[:5]}")
    if scalar("SELECT count(*) FROM drugs_fts") != expected["drugs"]:
        raise ValueError("Indice FTS incompleto")
    invalid_block = scalar("""SELECT count(*) FROM drugs WHERE catalog_active=1 AND
        ((administrative_status='Sospesa' AND online_eligibility!='NOT_ELIGIBLE') OR
         (online_eligibility='ELIGIBLE' AND (administrative_status!='Autorizzata' OR supply_regime NOT IN ('OTC','SOP'))))""")
    if invalid_block:
        raise ValueError("Stati di ammissibilità incoerenti")
    def distributions(column):
        return [{"value": r[0], "count": r[1]} for r in connection.execute(
            f"SELECT {column},count(*) FROM drugs WHERE catalog_active=1 GROUP BY {column} ORDER BY count(*) DESC")]
    summary = {**expected, **counts, "raw_drugs": raw_drugs,
               "foreign_key_violations": foreign_keys, "integrity_check": integrity,
               "pa_row_mismatches": wrong_rows, "ingredient_group_mismatches": collision_mismatch,
               "distributions": {c: distributions(c) for c in (
                   "administrative_status_raw", "administrative_status", "supply_regime_raw", "supply_regime", "online_eligibility", "parsing_status")}}
    parsed = scalar("SELECT count(*) FROM drugs WHERE catalog_active=1 AND dosage_value IS NOT NULL")
    summary["dosage_extraction"] = {"parsed": parsed, "not_determinable": counts["drugs"]-parsed,
                                    "parsed_percent": 100 * parsed / counts["drugs"],
                                    "not_determinable_percent": 100 * (counts["drugs"]-parsed) / counts["drugs"]}
    summary["dosage_reasons"] = dict(Counter(
        json.loads(r[0])["dosage_reason"] for r in connection.execute("SELECT parsing_notes FROM drugs WHERE catalog_active=1")))
    summary["commercial_tables"] = {table: scalar(f"SELECT count(*) FROM {table}")
                                    for table in ("sellers", "raw_offers", "verification_log", "verified_index")}
    summary["archived_drugs"] = scalar("SELECT count(*) FROM drugs WHERE catalog_active=0")
    summary["examples"] = [dict(r) for r in connection.execute("""SELECT aic,commercial_name,dosage,formulation,package,
        dosage_value,dosage_unit,pharmaceutical_form,package_size,package_unit,supply_regime_raw,supply_regime,
        administrative_status,online_eligibility FROM drugs WHERE aic IN ('012745028','012745143') ORDER BY aic""")]
    summary["tachipirina_search_count"] = scalar("SELECT count(*) FROM drugs_fts WHERE drugs_fts MATCH 'tachipirina*'")
    summary["paracetamolo_search_aic_count"] = scalar("""SELECT count(DISTINCT i.drug_aic) FROM drug_ingredients i
        JOIN drugs d ON d.aic=i.drug_aic WHERE i.ingredient_normalized='paracetamolo' AND d.catalog_active=1""")
    return summary
