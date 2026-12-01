"""Verifica in sola lettura un database esistente consegnato alla UI."""

import argparse
import os
import sqlite3
from pathlib import Path

from src.database import Database, utc_now
from src.models import REQUIRED_CHECKS
from src.search.engine import SearchEngine


def smoke_search(path: Path, *, mode: str, aic: str | None = None) -> str:
    if not path.is_file():
        raise ValueError("Database assente.")
    if mode not in {"real", "demo"}:
        raise ValueError("Modalità non riconosciuta.")
    with Database(path, read_only=True) as db:
        db.connection.execute("BEGIN")
        engine = SearchEngine(db, is_simulated=mode == "demo", now=utc_now())
        stats = engine.index_stats()
        if aic is None:
            row = db.connection.execute("SELECT aic FROM drugs ORDER BY aic LIMIT 1").fetchone()
            aic = row[0] if row else None
        if aic is not None:
            selected = engine.search(aic)
            if selected.selected_drug is None or selected.selected_drug.aic != aic:
                raise ValueError("AIC di prova assente o non risolto.")
            name_search = engine.search(selected.selected_drug.commercial_name)
            if aic not in {drug.aic for drug in name_search.candidates}:
                raise ValueError("Ricerca testuale incoerente con il catalogo.")
            for offer in selected.offers:
                engine.seller(offer.offer.seller_id)
                checks = engine.evidence(aic, offer.offer.offer_id)
                if {check.check_name for check in checks} != REQUIRED_CHECKS:
                    raise ValueError("Evidenze dell’offerta consultabile incomplete.")
        return (
            f"Modalità {mode}, {stats.packages} AIC, {stats.published} righe in indice, "
            f"{stats.admitted} offerte consultabili. "
            + (f"AIC di prova {aic}." if aic else "Catalogo vuoto.")
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=os.getenv("PHARMASAFE_DB"))
    parser.add_argument("--mode", choices=("demo", "real"), default=os.getenv("PHARMASAFE_MODE", "real"))
    parser.add_argument("--aic", help="AIC noto da usare per la ricerca di prova")
    args = parser.parse_args()
    if args.db is None:
        parser.error("Indica --db oppure imposta PHARMASAFE_DB.")
    try:
        print(smoke_search(args.db, mode=args.mode, aic=args.aic))
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Smoke test fallito: {error}\n")


if __name__ == "__main__":
    main()
