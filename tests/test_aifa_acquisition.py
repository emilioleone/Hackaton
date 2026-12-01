"""Unit test di trasporto/formato, isolati dagli snapshot ufficiali del report."""

import io
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from scripts.download_data import download_data
from scripts.inspect_aifa import inspect_aifa, relation_profile
from src.ingestion.aifa_files import InvalidCSV, SOURCES, read_csv_strings, sha256_file

# Piccoli payload di test del protocollo, mai usati come dati ufficiali o nel report.
ANAG_CSV = b"CODICE_AIC;DENOMINAZIONE;DESCRIZIONE;FORNITURA\n000000001;TEST;TEST;\n"
PA_CSV = b"CODICE_AIC;PRINCIPIO_ATTIVO;QUANTITA;UNITA_MISURA\n000000001;TEST;1;TEST\n"


def response(payload, status=200, content_type="text/csv"):
    result = requests.Response()
    result.status_code = status
    result.url = next(iter(SOURCES.values()))
    result.headers["Content-Type"] = content_type
    result.raw = io.BytesIO(payload)
    return result


def fake_session(*responses):
    return SimpleNamespace(get=Mock(side_effect=responses))


def test_download_manifest_and_original_bytes(tmp_path):
    session = fake_session(response(ANAG_CSV), response(PA_CSV))
    result = download_data(tmp_path, session=session, timeout=(2, 3))
    assert json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8")) == result
    assert result["is_simulated"] is False
    for (name, entry), original in zip(result["files"].items(), (ANAG_CSV, PA_CSV)):
        path = tmp_path / entry["path"]
        assert path.read_bytes() == original
        assert entry["sha256"] == sha256_file(path)
        assert entry["size_bytes"] == len(original)
        assert entry["source_url"] == SOURCES[name]
        assert entry["downloaded_at"].endswith("+00:00")
    assert session.get.call_args.kwargs["timeout"] == (2, 3)
    assert session.get.call_args.kwargs["stream"] is True


@pytest.mark.parametrize("failure", ["http", "timeout", "empty", "html", "wrong_type", "schema", "ragged", "header_only"])
def test_failed_second_file_preserves_entire_valid_snapshot(tmp_path, failure):
    first = download_data(tmp_path, session=fake_session(response(ANAG_CSV), response(PA_CSV)))
    original_manifest = (tmp_path / "manifest.json").read_bytes()
    failed = {
        "http": lambda: response(b"not found", status=404),
        "timeout": lambda: requests.Timeout("unit test timeout"),
        "empty": lambda: response(b""),
        "html": lambda: response(b"<!doctype html><html>error</html>"),
        "wrong_type": lambda: response(PA_CSV, content_type="text/html"),
        "schema": lambda: response(b"a;b\n1;2\n"),
        "ragged": lambda: response(PA_CSV + b"one;two\n"),
        "header_only": lambda: response(PA_CSV.splitlines()[0] + b"\n"),
    }[failure]()
    with pytest.raises((requests.RequestException, InvalidCSV)):
        download_data(tmp_path, session=fake_session(response(ANAG_CSV), failed))
    assert (tmp_path / "manifest.json").read_bytes() == original_manifest
    assert len(list((tmp_path / "snapshots").iterdir())) == 1
    assert not list(tmp_path.glob(".staging_*"))
    for entry in first["files"].values():
        assert sha256_file(tmp_path / entry["path"]) == entry["sha256"]


def test_empty_first_download_does_not_publish_manifest(tmp_path):
    with pytest.raises(InvalidCSV):
        download_data(tmp_path, session=fake_session(response(b"")))
    assert not (tmp_path / "manifest.json").exists()


def test_byte_limit_and_total_timeout(tmp_path, monkeypatch):
    with pytest.raises(InvalidCSV, match="limite"):
        download_data(tmp_path, session=fake_session(response(ANAG_CSV)), max_bytes=1)
    clock = iter((0, 2))
    monkeypatch.setattr("scripts.download_data.time.monotonic", lambda: next(clock))
    with pytest.raises(requests.Timeout):
        download_data(tmp_path, session=fake_session(response(ANAG_CSV)), total_timeout=1)
    assert not (tmp_path / "manifest.json").exists()


def test_preserves_leading_zeroes_na_tokens_whitespace(tmp_path):
    path = tmp_path / "strings.csv"
    path.write_bytes(b"AIC;VALUE\n001234567;NA\n000000002; 0.0\n000000003;\n")
    frame, fmt = read_csv_strings(path)
    assert frame.AIC.tolist() == ["001234567", "000000002", "000000003"]
    assert frame.VALUE.tolist() == ["NA", " 0.0", ""]
    assert fmt["ascii_only"] is True
    assert "non univocamente" in fmt["encoding_note"]
    assert fmt["delimiter"] == ";"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_decoding_without_replacement(tmp_path, encoding):
    path = tmp_path / "encoded.csv"
    path.write_bytes("ID;VALUE\n001;città €\n".encode(encoding))
    frame, fmt = read_csv_strings(path)
    assert frame.VALUE.iloc[0] == "città €"
    assert fmt["encoding"] == encoding


def test_analysis_refuses_tampered_snapshot(tmp_path):
    raw = tmp_path / "raw"
    manifest = download_data(raw, session=fake_session(response(ANAG_CSV), response(PA_CSV)))
    path = raw / manifest["files"]["PA_confezioni"]["path"]
    path.write_bytes(PA_CSV.replace(b";1;", b";9;"))  # stessa lunghezza, hash diverso
    with pytest.raises(ValueError, match="Integrità"):
        inspect_aifa(raw, tmp_path / "processed", tmp_path / "report.md")
    assert not (tmp_path / "report.md").exists()
    assert not (tmp_path / "processed").exists()


def test_analysis_preserves_raw_output_separation(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    with pytest.raises(ValueError, match="esterni"):
        inspect_aifa(raw, raw / "processed", tmp_path / "report.md")


def test_relation_counts_multiplicity_and_unmatched_keys():
    import pandas as pd

    left = pd.DataFrame({"CODICE_AIC": ["001", "002"]})
    right = pd.DataFrame({"CODICE_AIC": ["001", "001", "002", "003"]})
    result = relation_profile(left, right)
    assert result["cardinality_on_common_keys"] == "1:N"
    assert result["inner_join_rows"] == 3
    assert result["right_only_distinct_keys"] == 1
    assert result["left_only_distinct_keys"] == 0
