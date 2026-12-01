"""Costruisce e pubblica il database AIFA reale solo dopo riconciliazione e integrità."""

import argparse
import json
import os
import shutil
import sqlite3
import sys
import uuid
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path

from src.database import Database
from src.ingestion.aifa import (
    IMPORTER_VERSION, code_hash, import_sources, load_sources, now_utc,
    validate_database, validate_downloads,
)
from src.ingestion.aifa_files import sha256_file
from src.ingestion.normalization import POLICY_SOURCES, SUPPLY_MAPPING
from src.migrations import SCHEMA_VERSION

CORE_TABLES = ("drugs", "drug_ingredients", "sellers", "raw_offers", "verification_log", "verified_index")


def file_signature(path: Path) -> dict:
    return {str(p): sha256_file(p) for p in (path, Path(str(path) + "-wal")) if p.is_file()}


def reject_demo(connection) -> None:
    tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in ("drugs", "sellers", "raw_offers", "verification_log"):
        if table in tables and connection.execute(f"SELECT 1 FROM {table} WHERE is_simulated=1 LIMIT 1").fetchone():
            raise ValueError(f"Database contiene dati simulati in {table}: build reale rifiutata")


def compare_previous_profile(sources, raw_dir: Path) -> dict:
    from src.ingestion.aifa import input_metrics

    path = raw_dir.resolve().parents[1] / "processed" / "aifa" / sources.manifest["snapshot_id"] / "profile.json"
    if not path.is_file():
        return {"status": "not_available", "path": str(path)}
    prior = json.loads(path.read_text(encoding="utf-8"))
    old_inputs = prior["download_manifest"]["files"]
    if any(old_inputs[name]["sha256"] != entry["sha256"] for name, entry in sources.manifest["files"].items()):
        return {"status": "different_input_hashes", "path": str(path)}
    actual = input_metrics(sources)
    old = {
        "drugs": prior["datasets"]["confezioni_fornitura"]["rows"],
        "pa_rows": prior["datasets"]["PA_confezioni"]["rows"],
        "pa_distinct_aic": prior["relation"]["right_distinct_keys"],
        "matched_pa_rows": prior["relation"]["inner_join_rows"],
        "pa_only_aic": prior["relation"]["right_only_distinct_keys"],
        "duplicate_ingredient_groups_all_pa": prior["relation"]["ingredient_pair_duplicate_groups"],
    }
    mismatches = {k: {"previous": v, "actual": actual[k]} for k, v in old.items() if actual[k] != v}
    for column in ("FORNITURA", "STATO_AMMINISTRATIVO"):
        previous_distribution = {d["value"]: d["count"] for d in prior["distributions"][column]}
        current_distribution = {str(v): int(n) for v, n in sources.drugs[column].value_counts(dropna=False).items()}
        if previous_distribution != current_distribution:
            mismatches[column] = {"previous": previous_distribution, "actual": current_distribution}
    if mismatches:
        raise ValueError(f"Profiling precedente incoerente con gli stessi input: {mismatches}")
    return {"status": "all_compared_metrics_match", "path": str(path), "compared": old,
            "original_distributions_match": ["FORNITURA", "STATO_AMMINISTRATIVO"]}


def read_test_results(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {"status": "not_provided", "command": "python -m pytest -q --junitxml=data/processed/aifa_tests.xml"}
    root = ET.parse(path).getroot()
    suites = list(root.iter("testsuite"))
    totals = {key: sum(int(s.get(key, "0")) for s in suites) for key in ("tests", "failures", "errors", "skipped")}
    return {"status": "passed" if totals["failures"] + totals["errors"] == 0 else "failed",
            **totals, "passed": totals["tests"]-totals["failures"]-totals["errors"]-totals["skipped"],
            "path": str(path.resolve()), "sha256": sha256_file(path),
            "suite_timestamps": [s.get("timestamp") for s in suites]}


def build_database(raw_dir: Path, output: Path, *, report: Path = Path("reports/aifa_database_report.md"),
                   tests_result: Path | None = None, allow_test_excerpt: bool = False) -> dict:
    """Nessuna rete. Riuso identico snapshot/codice; altrimenti backup, transazione e replace.

    L'applicazione deve fermare i writer durante questa operazione offline. Il lock
    di build e la firma sorgente rilevano i normali conflitti tra scrittori/build.
    """
    raw_dir, output = raw_dir.resolve(), output.resolve()
    if output.name.casefold().startswith("demo"):
        raise ValueError("Il database demo non può essere destinazione della build reale")
    if raw_dir in output.parents:
        raise ValueError("Il database elaborato non può essere salvato nella directory raw")
    sources = load_sources(raw_dir)
    if sources.manifest.get("test_only_excerpt") and not allow_test_excerpt:
        raise ValueError("Gli estratti dei test non sono uno snapshot completo da pubblicare")
    comparison = compare_previous_profile(sources, raw_dir)
    build_hash = code_hash()
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name(output.name + ".build.lock")
    lock_fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    stage = output.with_name("." + output.name + ".building_" + uuid.uuid4().hex + ".db")
    guard = None
    reused, source_signature, backup = False, {}, None
    try:
        os.write(lock_fd, f"pid={os.getpid()}\nstarted={now_utc()}\n".encode())
        if output.exists():
            guard = sqlite3.connect(output, timeout=10)
            guard.execute("BEGIN IMMEDIATE")
            source_signature = file_signature(output)
            with Database(output, read_only=True) as existing:
                reject_demo(existing.connection)
                if existing.connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
                    record = existing.connection.execute("SELECT * FROM aifa_build WHERE id=1").fetchone()
                    if record and record["snapshot_id"] == sources.manifest["snapshot_id"] and record["code_hash"] == build_hash:
                        stored = existing.connection.execute("SELECT download_manifest_json FROM aifa_snapshots WHERE snapshot_id=?",
                                                             (record["snapshot_id"],)).fetchone()[0]
                        if stored != json.dumps(sources.manifest, sort_keys=True, ensure_ascii=False):
                            raise ValueError("Manifest dello snapshot differente da quello già importato")
                        summary = validate_database(existing.connection, sources)
                        built_at = record["built_at"]
                        reused = True
                if not reused:
                    with closing(sqlite3.connect(stage)) as clone:
                        existing.connection.backup(clone)
                        clone.execute("PRAGMA journal_mode=DELETE")
            if not reused:
                backup_dir = output.parent / "backups"
                backup_dir.mkdir(exist_ok=True)
                backup = backup_dir / (output.stem + "_" + uuid.uuid4().hex + ".db")
                shutil.copy2(stage, backup)
        if not reused:
            built_at = now_utc()
            with Database(stage) as db:
                db.connection.execute("PRAGMA journal_mode=DELETE")
                reject_demo(db.connection)
                db.initialize()
                imported = import_sources(db.connection, sources, build_code_hash=build_hash, built_at=built_at)
                summary = validate_database(db.connection, sources)
                summary["revoked_verified_offers"] = imported["revoked_verified_offers"]
                db.connection.execute("INSERT INTO drugs_fts(drugs_fts) VALUES ('integrity-check')")
                db.connection.commit()
                db.connection.execute("PRAGMA optimize")
                db.connection.commit()
        # Conferma che gli originali non siano stati alterati durante il parsing.
        final_sources, _ = validate_downloads(raw_dir)
        if final_sources != sources.manifest:
            raise ValueError("Sorgenti cambiate durante la build")
        if source_signature and file_signature(output) != source_signature:
            raise RuntimeError("Database reale cambiato durante la build; nessuna pubblicazione")
        if guard:
            guard.rollback()
            guard.close()
            guard = None
        if source_signature and file_signature(output) != source_signature:
            raise RuntimeError("Database reale cambiato prima del replace; build annullata")
        if not source_signature and output.exists():
            raise RuntimeError("La destinazione è stata creata da un altro processo")
        if not reused:
            with stage.open("r+b") as stream:
                os.fsync(stream.fileno())
            stage.replace(output)
        with Database(output, read_only=True) as verified:
            schema = {table: [dict(r) for r in verified.connection.execute(f"PRAGMA table_info({table})")]
                      for table in (*CORE_TABLES, "aifa_snapshots", "aifa_drugs_raw", "aifa_pa_raw", "aifa_build", "drugs_fts")}
        result = {
            "manifest_version": 1, "schema_version": SCHEMA_VERSION, "importer_version": IMPORTER_VERSION,
            "code_hash": build_hash, "built_at": built_at, "verified_at": now_utc(),
            "database_path": str(output), "size_bytes": output.stat().st_size, "sha256": sha256_file(output),
            "snapshot_id": sources.manifest["snapshot_id"], "is_simulated": False,
            "reused_existing_database": reused, "previous_database_backup": str(backup) if backup else None,
            "source_files": sources.files, "download_manifest": sources.manifest,
            "previous_profile_comparison": comparison, "summary": summary, "schema": schema,
            "policy_sources": list(POLICY_SOURCES), "test_results": read_test_results(tests_result),
        }
        manifest_path = output.with_suffix(output.suffix + ".manifest.json")
        temporary = manifest_path.with_name(manifest_path.name + ".tmp")
        temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(manifest_path)
        write_reports(result, report)
        return result
    finally:
        if guard:
            guard.rollback()
            guard.close()
        os.close(lock_fd)
        lock.unlink(missing_ok=True)
        for suffix in ("", "-wal", "-shm", "-journal"):
            Path(str(stage) + suffix).unlink(missing_ok=True)


def table(headers, rows):
    def cell(value):
        return str(value if value is not None else "NULL").replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(map(cell, headers)) + " |",
                      "| " + " | ".join("---" for _ in headers) + " |",
                      *("| " + " | ".join(map(cell, row)) + " |" for row in rows)])


def write_reports(result: dict, report: Path) -> None:
    summary = result["summary"]
    sections = [
        "# PharmaSafe — database AIFA reale",
        f"Costruzione UTC: `{result['built_at']}`. Verifica UTC: `{result['verified_at']}`. Snapshot: `{result['snapshot_id']}`.",
        f"Percorso assoluto: `{result['database_path']}`. Dimensione: **{result['size_bytes']} byte**. SHA-256: `{result['sha256']}`.",
        f"SQLite user_version **{result['schema_version']}**; importer `{result['importer_version']}`. Codice: `{result['code_hash']}`. DB preesistente riutilizzato senza riscrittura: `{result['reused_existing_database']}`.",
        "## Verifica fisica e provenienza degli originali",
        "I percorsi diretti data/raw/aifa/<nome>.csv non sono usati: la fase 1 salva gli originali immutabili in snapshots/<id>/. Sono state riutilizzate le copie valide indicate dal manifest, senza nuovi download o dati sintetici.",
        table(["File", "Percorso assoluto", "Byte", "Modifica UTC", "SHA-256"],
              [(name, d["absolute_path"], d["size_bytes"], d["mtime_utc"], d["sha256"]) for name, d in result["source_files"].items()]),
        "Dimensioni e hash dei CSV corrispondono al manifest. Hash verificati nuovamente prima della pubblicazione del DB. I valori vengono letti come stringhe, preservando gli zeri degli AIC.",
        "Confronto con profiling precedente: " + json.dumps(result["previous_profile_comparison"], ensure_ascii=False) + ".",
        "## Conteggi reali e controlli SQL",
        table(["Metrica", "Risultato"], [(k, v) for k, v in summary.items() if isinstance(v, (int, float, str))]),
        f"Foreign key check: `{summary['foreign_key_violations']}`. Integrity check: `{summary['integrity_check']}`. Tutte le righe PA associate sono confrontate per snapshot/numero riga, AIC, nome, quantità e unità; i conteggi per gruppo AIC/ingrediente coincidono con lo staging. FTS5 sottoposto a integrity-check.",
        "Le righe PA senza match sono conservate in aifa_pa_raw con matched=0. Non generano medicinali, venditori o offerte; il loro stato amministrativo non viene dedotto.",
    ]
    for column, counts in summary["distributions"].items():
        sections.extend([f"## Distribuzione {column}", table(["Valore", "Record"], [(d["value"], d["count"]) for d in counts])])
    dose = summary["dosage_extraction"]
    sections.extend([
        "## Estrazione deterministica dei dati farmaceutici",
        f"Dosaggio scalare estratto: **{dose['parsed']} ({dose['parsed_percent']:.2f}%)**. Non determinabile come singolo valore: **{dose['not_determinable']} ({dose['not_determinable_percent']:.2f}%)**. È una misura di copertura delle regole, non una percentuale di accuratezza validata sull'intero dataset: manca un gold standard annotato. I test verificano esempi positivi, negativi e ambigui.",
        table(["Motivazione dosaggio", "Record"], summary["dosage_reasons"].items()),
        "Le concentrazioni conservano il denominatore nell'unità (es. mg/5 ml); non vengono convertite in dosi da somministrare. Il volume di confezione è separato. Per composizioni multiple e dosi ambigue gli scalari rimangono NULL; descrizione originale, candidati e motivazione restano disponibili. Il parsing di multipack non calcola totali per deduzione.",
        "## Esempi reali richiesti, letti dal database",
    ])
    for example in summary["examples"]:
        sections.extend([f"### AIC {example['aic']}", table(["Campo", "Valore"], example.items())])
    sections.extend([
        f"Ricerca FTS `tachipirina*`: **{summary['tachipirina_search_count']} confezioni**. Ricerca esatta ingrediente normalizzato `paracetamolo`: **{summary['paracetamolo_search_aic_count']} AIC distinti**.",
        "## Regole di ammissibilità preliminare",
        "Le categorie derivano dal dizionario di uguaglianza delle descrizioni complete, non da sottostringhe. ELIGIBLE richiede Autorizzata e OTC/SOP; Sospesa o regime con blocco esplicito produce NOT_ELIGIBLE; evidenze incomplete senza blocco producono UNKNOWN. Il bool legacy online_sale_allowed è la proiezione 1/0/NULL. Nessuna offerta viene pubblicata da questa classificazione.",
        table(["Descrizione originale riconosciuta", "Categoria"], SUPPLY_MAPPING.items()),
        "Riferimenti istituzionali: [AIFA regimi](" + POLICY_SOURCES[0] + ") e [Ministero vendita online](" + POLICY_SOURCES[1] + "). Consultati il 1 dicembre 2026; per la pagina ministeriale protetta è stato consultato il risultato indicizzato della medesima pagina.",
        "## Schema effettivo e compatibilità",
        "Contratto e query: docs/database_contract.md. Nessun campo pubblico rinominato. drug_ingredients ha ora PK id; univocità di snapshot/riga e vecchia coppia limitata ai record manuali. dosage/formulation/package accettano NULL. Database proietta i campi dei modelli, senza passare le estensioni SQL a Pydantic. Indice drugs_fts invariato.",
    ])
    for name, columns in result["schema"].items():
        sections.extend([f"### {name}", table(["Colonna", "Tipo", "NOT NULL", "PK", "Default"],
                         [(c["name"], c["type"], c["notnull"], c["pk"], c["dflt_value"]) for c in columns])])
    sections.extend([
        "## Riproducibilità, transazioni e dati commerciali",
        "L'import avviene in transazione con inserimenti batch. File temporaneo controllato prima del replace; snapshot/codice identici riutilizzano il file senza modificarne l'hash. In presenza di un DB reale si clona il contenuto SQLite e si conserva una copia di backup prima della migrazione; righe sellers/raw_offers/verification_log non sono cancellate. Un nuovo catalogo revoca le pubblicazioni pregresse. Confezioni assenti vengono archiviate e bloccate, non eliminate.",
        "Tabelle commerciali: " + json.dumps(summary["commercial_tables"]) + ". Backup precedente: " + str(result["previous_database_backup"]) + ".",
        "## Test",
        json.dumps(result["test_results"], ensure_ascii=False, indent=2),
        "## Criticità e limiti",
        "- I valori derivati NULL sono intenzionali: il parser non copre tutte le formulazioni e non sostituisce le evidenze ufficiali. Nessuna misura di accuratezza globale viene inventata.",
        "- L'anagrafica amministrativa non attesta disponibilità commerciale o autorizzazione di venditori; il DB reale non contiene offerte inventate.",
        "- I client SQL che assumevano unicità della coppia AIC/ingrediente devono usare id o l'API manuale compatibile; i consumer devono gestire i campi nullable. La migrazione è documentata e il DB demo non è modificato.",
        "- Eseguire la build con writer commerciali fermi. Lock e confronto del DB/WAL rilevano modifiche durante l'import; la sostituzione del file richiede riapertura delle connessioni. Manifest esterno e DB sono file distinti: controllare l'hash; provenienza e versione sono anche incorporate nel DB.",
        "- Gli originali rimangono nelle sottocartelle dello snapshot, non nei percorsi diretti richiesti come esempio. Le 19 colonne originali sono preservate integralmente nei JSON raw, inclusi spazi e vuoti; nelle colonne tipizzate i mancanti sono NULL.",
    ])
    report.parent.mkdir(parents=True, exist_ok=True)
    temporary = report.with_suffix(report.suffix + ".tmp")
    temporary.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    temporary.replace(report)
def write_coordination_note(result: dict, note: Path) -> None:
    summary = result["summary"]
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "# Nota tecnica per Computer 2\n\n"
        f"DB reale: `{result['database_path']}` ({result['size_bytes']} byte). SHA-256 `{result['sha256']}`.\n\n"
        "Impostare `PHARMASAFE_DB=data/processed/pharmasafe.db` e aprire in sola lettura. "
        "Schema SQLite v2; dettagli, FK, tipi e query in `docs/database_contract.md`. "
        "Le sei tabelle condivise e le sei colonne FTS5 mantengono i nomi precedenti.\n\n"
        "Cambiamenti: PK `drug_ingredients.id` per preservare righe PA distinte; "
        "`dosage/formulation/package` nullable; estensioni normalizzate e staging con provenienza. "
        "Gestire NULL e relazioni 1:N; non deduplicare per nome ingrediente.\n\n"
        "Accesso: `Database.get_drug`, `list_drugs`, `read_verified_offers`; per campi aggiuntivi usare SQL documentato. "
        "Ricerca su AIC TEXT, commercial_name, normalized_name, ingredient, ingredient_normalized, "
        "dosage/formulation/package e FTS5. Filtrare catalog_active=1.\n\n"
        "Regimi: OTC, SOP, RR, RNR, RMR, RRL, RNRL, OSP, USPL, UNKNOWN. "
        "Stati: Autorizzata, Sospesa, UNKNOWN. Ammissibilità: ELIGIBLE, NOT_ELIGIBLE, UNKNOWN. "
        "Il bool online_sale_allowed è un prerequisito del medicinale, mai una verifica di venditore/offerta.\n\n"
        f"Confezioni attive {summary['drugs']}; righe ingredienti associate {summary['matched_pa_rows']}; "
        f"PA non riconciliati {summary['unmatched_pa_rows']}. Tabelle commerciali: {json.dumps(summary['commercial_tables'])}.\n\n"
        "Il file demo rimane separato. Parsing conservativo: scalari NULL per ambiguità/composizioni multiple; "
        "riaprire le connessioni dopo una ricostruzione offline. Nessun Search Engine/frontend aggiuntivo implementato.\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/aifa"))
    parser.add_argument("--db", type=Path, default=Path("data/processed/pharmasafe.db"))
    parser.add_argument("--report", type=Path, default=Path("reports/aifa_database_report.md"))
    parser.add_argument("--test-results", type=Path)
    parser.add_argument("--coordination-note", type=Path, default=Path("docs/computer2_data_pipeline_note.md"))
    parser.add_argument("--no-download", action="store_true", help="Interrompe se gli originali mancano/non sono integri")
    args = parser.parse_args()
    try:
        try:
            validate_downloads(args.raw_dir)
        except (OSError, ValueError, KeyError):
            if args.no_download:
                raise
            from scripts.download_data import download_data
            print("Originali mancanti/non integri: acquisizione ufficiale AIFA.")
            download_data(args.raw_dir)
            validate_downloads(args.raw_dir)
        result = build_database(args.raw_dir, args.db, report=args.report, tests_result=args.test_results)
        write_coordination_note(result, args.coordination_note)
    except Exception as exc:
        print(f"Build AIFA non completata: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps({key: result[key] for key in ("database_path", "size_bytes", "sha256", "schema_version", "reused_existing_database")}, ensure_ascii=False, indent=2))
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print(f"Report: {args.report}")


if __name__ == "__main__":
    main()
