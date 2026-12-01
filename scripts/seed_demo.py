"""Genera un database dedicato con dati esclusivamente simulati."""

import argparse
import json
from pathlib import Path

from src.database import Database
from src.demo import seed_demo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/processed/demo.sqlite3")
    parser.add_argument("--extended", action="store_true", help="Aggiunge le fixture per il pitch")
    args = parser.parse_args()
    path = Path(args.db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with Database(path) as db:
        db.initialize()
        result = seed_demo(db, extended=args.extended)
    print("DATI SIMULATI — nessuna verifica reale")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
