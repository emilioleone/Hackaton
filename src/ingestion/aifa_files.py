"""Lettura e validazione degli snapshot CSV AIFA, senza normalizzazione distruttiva."""

import csv
import hashlib
import io
from pathlib import Path

import pandas as pd

SOURCES = {
    "confezioni_fornitura": "https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv",
    "PA_confezioni": "https://drive.aifa.gov.it/farmaci/PA_confezioni.csv",
}
REFERENCE_URL = "https://www.aifa.gov.it/liste-dei-farmaci"
REQUIRED_COLUMNS = {
    "confezioni_fornitura": {"CODICE_AIC", "DENOMINAZIONE", "DESCRIZIONE", "FORNITURA"},
    "PA_confezioni": {"CODICE_AIC", "PRINCIPIO_ATTIVO", "QUANTITA", "UNITA_MISURA"},
}


class InvalidCSV(ValueError):
    """La risposta non è uno snapshot tabellare CSV utilizzabile."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_format(path: Path) -> dict:
    """Valida tutto il file e rileva struttura e una decodifica lossless compatibile.

    Non può dimostrare l'encoding originale quando più codifiche sono compatibili.
    In particolare ASCII è indistinguibile da UTF-8/Windows-1252/ISO-8859-1.
    """
    payload = path.read_bytes()
    if not payload or not payload.strip():
        raise InvalidCSV("File vuoto")
    if b"\x00" in payload:
        raise InvalidCSV("Byte NUL: formato binario/UTF-16 non supportato")
    compatible = []
    for candidate in ("utf-8-sig", "cp1252", "iso-8859-1"):
        try:
            text = payload.decode(candidate, errors="strict")
        except UnicodeDecodeError:
            continue
        compatible.append(candidate)
    if not compatible:
        raise InvalidCSV("Nessuna decodifica supportata")
    encoding = compatible[0]
    text = payload.decode(encoding)
    prefix = text.lstrip()[:1024].lower()
    if prefix.startswith(("<", "{", "[")) or "<!doctype html" in prefix or "<html" in prefix:
        raise InvalidCSV("Risposta HTML/XML/JSON anziché CSV")
    try:
        dialect = csv.Sniffer().sniff(text[:131072], delimiters=";,\t|")
        reader = csv.reader(io.StringIO(text, newline=""), dialect, strict=True)
        header = next(reader)
        if len(header) < 2 or any(not h.strip() for h in header) or len(set(header)) != len(header):
            raise InvalidCSV("Intestazione CSV assente, duplicata o non tabellare")
        count = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise InvalidCSV(f"Riga CSV {reader.line_num}: {len(row)} campi, attesi {len(header)}")
            count += 1
        if count == 0:
            raise InvalidCSV("CSV senza record")
    except (csv.Error, StopIteration) as exc:
        raise InvalidCSV(f"CSV non valido: {exc}") from exc
    ascii_only = payload.isascii()
    return {
        "encoding": encoding,
        "encoding_compatible": compatible,
        "encoding_note": (
            "Solo byte ASCII: encoding originale non univocamente determinabile."
            if ascii_only else
            "Decodifica senza sostituzioni; compatibilità non dimostra l'encoding dichiarato dal produttore."
        ),
        "ascii_only": ascii_only,
        "utf8_bom": payload.startswith(b"\xef\xbb\xbf"),
        "delimiter": dialect.delimiter,
        "quotechar": dialect.quotechar,
        "doublequote": dialect.doublequote,
        "skipinitialspace": dialect.skipinitialspace,
        "rows": count,
        "columns": header,
        "column_count": len(header),
    }


def read_csv_strings(path: Path) -> tuple[pd.DataFrame, dict]:
    """Tutti i campi restano stringhe, inclusi AIC e token come NA/NULL."""
    metadata = inspect_format(path)
    frame = pd.read_csv(
        path, encoding=metadata["encoding"], sep=metadata["delimiter"], dtype=str,
        keep_default_na=False, na_filter=False, quotechar=metadata["quotechar"],
        doublequote=metadata["doublequote"], skipinitialspace=metadata["skipinitialspace"],
        on_bad_lines="error",
    )
    if list(frame.columns) != metadata["columns"] or len(frame) != metadata["rows"]:
        raise InvalidCSV("Parsing Pandas non coerente con la validazione CSV")
    return frame, metadata


def profile_frame(frame: pd.DataFrame) -> dict:
    """Statistiche grezze: vuoto/soli spazi = mancante; nessuna imputazione."""
    columns = {}
    for name in frame.columns:
        series = frame[name]
        missing = series.str.strip().eq("")
        counts = series[~missing].value_counts(dropna=False)
        columns[name] = {
            "missing": int(missing.sum()),
            "distinct_nonempty": int(len(counts)),
            "whitespace_values": int(series.ne(series.str.strip()).sum()),
            "candidate_primary_key": bool(not missing.any() and series.is_unique),
            "top_values": [{"value": str(v), "count": int(n)} for v, n in counts.head(10).items()],
        }
    return {
        "rows": len(frame), "column_count": len(frame.columns), "columns": columns,
        "exact_duplicate_rows": int(frame.duplicated().sum()),
        "all_duplicate_rows": int(frame.duplicated(keep=False).sum()),
        "candidate_primary_keys": [c for c, p in columns.items() if p["candidate_primary_key"]],
    }
