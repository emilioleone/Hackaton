"""Migrazione transazionale del contratto SQLite condiviso v1 → v2."""

import re
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 2


def initialize_schema(connection: sqlite3.Connection) -> None:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1, SCHEMA_VERSION):
        raise RuntimeError(f"Schema non supportato: {version}")
    if connection.in_transaction:
        raise RuntimeError("Inizializzazione schema richiede una connessione fuori transazione")
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    migration = ""
    if version == 1:
        names = set(re.findall(r"CREATE TRIGGER IF NOT EXISTS (\w+)", schema))
        existing = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        if existing - names:
            raise RuntimeError(f"Trigger non condivisi: migrazione da concordare: {sorted(existing-names)}")
        migration += "\n".join(f'DROP TRIGGER IF EXISTS "{name}";' for name in sorted(names))
        for table, columns in (
            ("drugs", "aic,commercial_name,dosage,formulation,package,online_sale_allowed,source_url,source_retrieved_at,is_simulated"),
            ("drug_ingredients", "drug_aic,ingredient,strength"),
        ):
            match = re.search(rf"CREATE TABLE IF NOT EXISTS {table} \(.*?\n\);", schema, re.S)
            if match is None:
                raise RuntimeError(f"DDL mancante per {table}")
            ddl = match.group().replace(f"IF NOT EXISTS {table}", f"{table}_v2", 1)
            migration += (f"\n{ddl}\nINSERT INTO {table}_v2 ({columns}) SELECT {columns} FROM {table};"
                          f"\nDROP TABLE {table};\nALTER TABLE {table}_v2 RENAME TO {table};")
        migration += "\nDELETE FROM verified_index;\n"
    connection.execute("PRAGMA foreign_keys=OFF")
    try:
        connection.executescript("BEGIN IMMEDIATE;\n" + migration + "\n" + schema)
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"Violazioni FK durante migrazione: {violations[:5]}")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys=ON")
