"""Inizializzazione offline dello schema, senza acquisizioni web."""

import argparse
import os
from pathlib import Path

from src.database import Database
from src.migrations import SCHEMA_VERSION


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=os.getenv("PHARMASAFE_DB", "data/processed/pharmasafe.sqlite3"))
    args = parser.parse_args()
    path = Path(args.db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with Database(path) as db:
        db.initialize()
    print(f"Schema SQLite v{SCHEMA_VERSION} pronto: {path}")


if __name__ == "__main__":
    main()
