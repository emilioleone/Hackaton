"""Download offline atomico degli originali AIFA con manifest e hash SHA-256."""

import argparse
import json
import os
import shutil
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

from src.ingestion.aifa_files import REFERENCE_URL, REQUIRED_COLUMNS, SOURCES, InvalidCSV, inspect_format, sha256_file


def download_data(destination: Path, *, session=None, timeout=(10, 60),
                  total_timeout: float = 300, max_bytes: int = 200 * 1024 * 1024) -> dict:
    """Pubblica manifest.json solo se entrambi i CSV sono stati scaricati e validati.

    I file originali sono immutabili in snapshots/<id>/<nome>.csv. Il vecchio
    manifest e i vecchi snapshot restano intatti su errore HTTP/formato/rete.
    Il chiamante può iniettare una Session per test senza rete.
    """
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "_" + uuid.uuid4().hex[:8]
    staging = destination / (".staging_" + run_id)
    staging.mkdir()
    snapshot = destination / "snapshots" / run_id
    manifest_tmp = destination / (".manifest_" + run_id + ".tmp")
    owned_session = session is None
    session = session or requests.Session()
    files = {}
    try:
        for name, url in SOURCES.items():
            path = staging / (name + ".csv")
            started_at = datetime.now(timezone.utc).isoformat()
            started = time.monotonic()
            with session.get(url, timeout=timeout, stream=True,
                             headers={"User-Agent": "PharmaSafe-DataPipeline/0.1 (offline research)",
                                      "Accept": "text/csv, text/plain;q=0.9, application/octet-stream;q=0.8"}) as response:
                response.raise_for_status()
                if response.status_code != 200:
                    raise InvalidCSV(f"HTTP {response.status_code}: atteso un download completo 200")
                content_type = response.headers.get("Content-Type", "")
                if any(t in content_type.lower() for t in ("html", "json", "xml", "image/", "application/pdf")):
                    raise InvalidCSV(f"Content-Type inatteso: {content_type}")
                size = 0
                with path.open("wb") as stream:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if time.monotonic() - started > total_timeout:
                            raise requests.Timeout(f"Superato timeout totale {total_timeout}s per {name}")
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > max_bytes:
                            raise InvalidCSV(f"File oltre il limite {max_bytes} byte")
                        stream.write(chunk)
                    stream.flush()
                    os.fsync(stream.fileno())
                format_info = inspect_format(path)
                if not REQUIRED_COLUMNS[name] <= set(format_info["columns"]):
                    raise InvalidCSV(f"Colonne identificative mancanti per {name}")
                files[name] = {
                    "filename": name + ".csv",
                    "path": str(Path("snapshots") / run_id / (name + ".csv")).replace("\\", "/"),
                    "source_url": url, "effective_url": response.url,
                    "download_started_at": started_at,
                    "downloaded_at": datetime.now(timezone.utc).isoformat(),
                    "size_bytes": size, "sha256": sha256_file(path),
                    "http_status": response.status_code, "content_type": content_type,
                    "last_modified": response.headers.get("Last-Modified"),
                    "etag": response.headers.get("ETag"), "format": format_info,
                }
        manifest = {
            "schema_version": 1, "snapshot_id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "reference_url": REFERENCE_URL, "is_simulated": False, "files": files,
        }
        snapshot.parent.mkdir(exist_ok=True)
        staging.rename(snapshot)
        with manifest_tmp.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        manifest_tmp.replace(destination / "manifest.json")
        return manifest
    finally:
        # Rimuove soltanto la directory temporanea di questa esecuzione.
        if staging.is_dir():
            if staging.resolve().parent != destination:
                raise RuntimeError("Pulizia temporanei fuori dalla destinazione prevista")
            shutil.rmtree(staging)
        manifest_tmp.unlink(missing_ok=True)
        if owned_session:
            session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/aifa"))
    parser.add_argument("--connect-timeout", type=float, default=10)
    parser.add_argument("--read-timeout", type=float, default=60)
    parser.add_argument("--total-timeout", type=float, default=300)
    args = parser.parse_args()
    if min(args.connect_timeout, args.read_timeout, args.total_timeout) <= 0:
        parser.error("I timeout devono essere positivi")
    try:
        manifest = download_data(args.output_dir,
                                 timeout=(args.connect_timeout, args.read_timeout),
                                 total_timeout=args.total_timeout)
    except (requests.RequestException, OSError, ValueError) as exc:
        print(f"Download AIFA fallito; snapshot precedente preservato: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    for name, entry in manifest["files"].items():
        print(f"{name}: {entry['size_bytes']} byte, {entry['format']['rows']} righe, SHA-256 {entry['sha256']}")
    print(f"Manifest: {args.output_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
