import hashlib
import json
from pathlib import Path

import pytest

from payment_benchmark import ingest


def _arff(rows, *, columns=None):
    columns = columns or ingest.DATA_COLUMNS
    declarations = []
    for column in columns:
        if column == "Class":
            declarations.append("@ATTRIBUTE Class {0,1}")
        else:
            declarations.append(f"@ATTRIBUTE {column} NUMERIC")
    body = [",".join(str(value) for value in row) for row in rows]
    return ("@RELATION creditcard\n" + "\n".join(declarations) + "\n@DATA\n" + "\n".join(body) + "\n").encode()


def _row(label=0, *, time=10, amount=2.5, other=0):
    return [time, *([other] * 28), amount, label]


def _metadata():
    return {
        "id": str(ingest.DATA_ID),
        "version": str(ingest.DATA_VERSION),
        "name": "creditcard",
        "licence": ingest.EXPECTED_LICENSE,
        "url": ingest.DATA_URL,
        "md5_checksum": ingest.EXPECTED_MD5,
    }


class _Response:
    def __init__(self, *, content=b"", payload=None, headers=None):
        self.content = content
        self.payload = payload
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload

    def iter_content(self, chunk_size):
        for offset in range(0, len(self.content), 7):
            yield self.content[offset : offset + 7]


def test_load_data_keeps_all_rows_and_features_and_uses_stable_row_id(tmp_path):
    source = _arff([_row(0, time=5, amount=1.25, other=-2), _row(1, time=9, amount=0, other=3)])
    path = tmp_path / "fixture.arff"
    path.write_bytes(source)

    frame = ingest.load_data(path, expected_rows=2, expected_positives=1)

    assert list(frame.columns) == ingest.DATA_COLUMNS
    assert frame.index.tolist() == [0, 1]
    assert frame.index.name == "row_id"
    assert frame["Class"].tolist() == [0, 1]
    assert frame["Time"].tolist() == [5, 9]
    assert frame["V1"].tolist() == [-2, 3]
    assert frame["Amount"].tolist() == [1.25, 0]


def test_load_data_rejects_schema_label_nonfinite_and_count_drift(tmp_path):
    path = tmp_path / "fixture.arff"
    path.write_bytes(_arff([_row(0), _row(1)]))
    with pytest.raises(ingest.PaymentDataIntegrityError, match="Row count mismatch"):
        ingest.load_data(path, expected_rows=3, expected_positives=1)
    with pytest.raises(ingest.PaymentDataIntegrityError, match="Positive count mismatch"):
        ingest.load_data(path, expected_rows=2, expected_positives=2)

    invalid_class = _arff([_row(2)]).replace(b"@ATTRIBUTE Class {0,1}", b"@ATTRIBUTE Class NUMERIC")
    path.write_bytes(invalid_class)
    with pytest.raises(ingest.PaymentDataIntegrityError, match="binary 0/1"):
        ingest.load_data(path, expected_rows=1, expected_positives=0)

    bad_schema = [*ingest.DATA_COLUMNS[:-1], "WrongClass"]
    path.write_bytes(_arff([_row(0)], columns=bad_schema))
    with pytest.raises(ingest.PaymentDataIntegrityError, match="Unexpected ARFF schema"):
        ingest.load_data(path, expected_rows=1, expected_positives=0)

    path.write_bytes(_arff([_row(0, time=float("nan"))]))
    with pytest.raises(ingest.PaymentDataIntegrityError, match="non-finite"):
        ingest.load_data(path, expected_rows=1, expected_positives=0)


def test_obtain_checks_official_metadata_and_writes_hash_provenance(tmp_path, monkeypatch):
    raw_bytes = _arff([_row()])
    md5 = hashlib.md5(raw_bytes, usedforsecurity=False).hexdigest()
    monkeypatch.setattr(ingest, "EXPECTED_MD5", md5)
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        return _Response(content=raw_bytes, headers={"Content-Length": str(len(raw_bytes))})

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    path = ingest.obtain(tmp_path)

    assert path == tmp_path / "data" / "card_payments" / "raw" / "creditcard.arff"
    assert path.read_bytes() == raw_bytes
    assert [url for url, _ in calls] == [ingest.METADATA_URL, ingest.DATA_URL]
    assert calls[1][1]["stream"] is True
    assert calls[1][1]["timeout"] == (20, 90)
    record = json.loads((path.parent / "source_metadata.json").read_text(encoding="utf-8"))
    assert record["md5"] == md5
    assert record["sha256"] == hashlib.sha256(raw_bytes).hexdigest()
    assert record["license"] == "Public"
    assert "not a legal interpretation" in record["license_note"]


def test_obtain_rejects_changed_existing_file_without_overwriting(tmp_path, monkeypatch):
    raw = tmp_path / "data" / "card_payments" / "raw"
    raw.mkdir(parents=True)
    path = raw / "creditcard.arff"
    path.write_bytes(b"local altered data")
    before = path.read_bytes()
    def offline(*_args, **_kwargs):
        raise AssertionError("existing corrupt source must fail before any network call")

    monkeypatch.setattr(ingest.requests, "get", offline)

    with pytest.raises(ingest.PaymentDataIntegrityError, match="refusing to overwrite"):
        ingest.obtain(tmp_path)

    assert path.read_bytes() == before


def test_obtain_reuses_verified_warm_cache_offline_without_rewriting(tmp_path, monkeypatch):
    raw_bytes = _arff([_row()])
    md5 = hashlib.md5(raw_bytes, usedforsecurity=False).hexdigest()
    monkeypatch.setattr(ingest, "EXPECTED_MD5", md5)

    def initial_get(url, **_kwargs):
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        return _Response(content=raw_bytes, headers={"Content-Length": str(len(raw_bytes))})

    monkeypatch.setattr(ingest.requests, "get", initial_get)
    path = ingest.obtain(tmp_path)
    manifest_path = path.with_name("source_metadata.json")
    before = manifest_path.read_bytes()

    def offline(*_args, **_kwargs):
        raise AssertionError("verified warm cache should not access the network")

    monkeypatch.setattr(ingest.requests, "get", offline)
    assert ingest.obtain(tmp_path) == path
    assert manifest_path.read_bytes() == before


def test_obtain_rejects_corrupt_cached_metadata_without_rewriting(tmp_path, monkeypatch):
    raw_bytes = _arff([_row()])
    md5 = hashlib.md5(raw_bytes, usedforsecurity=False).hexdigest()
    monkeypatch.setattr(ingest, "EXPECTED_MD5", md5)

    def initial_get(url, **_kwargs):
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        return _Response(content=raw_bytes, headers={"Content-Length": str(len(raw_bytes))})

    monkeypatch.setattr(ingest.requests, "get", initial_get)
    path = ingest.obtain(tmp_path)
    manifest_path = path.with_name("source_metadata.json")
    record = json.loads(manifest_path.read_text(encoding="utf-8"))
    record["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(record), encoding="utf-8")
    corrupted_snapshot = manifest_path.read_bytes()

    def offline(*_args, **_kwargs):
        raise AssertionError("corrupt cached metadata must be rejected before any network call")

    monkeypatch.setattr(ingest.requests, "get", offline)
    with pytest.raises(ingest.PaymentDataIntegrityError, match="differs from pinned snapshot"):
        ingest.obtain(tmp_path)

    assert path.read_bytes() == raw_bytes
    assert manifest_path.read_bytes() == corrupted_snapshot


def test_downloaded_html_or_wrong_bytes_fail_md5_and_leave_no_raw_file(tmp_path, monkeypatch):
    expected = b"@RELATION creditcard\n"
    monkeypatch.setattr(ingest, "EXPECTED_MD5", hashlib.md5(expected, usedforsecurity=False).hexdigest())
    html = b"<html><body>Not found</body></html>"

    def fake_get(url, **kwargs):
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        return _Response(content=html, headers={"Content-Length": str(len(html))})

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    target = tmp_path / "data" / "card_payments" / "raw" / "creditcard.arff"
    with pytest.raises(ingest.PaymentDataIntegrityError, match="Downloaded MD5 mismatch"):
        ingest.obtain(tmp_path)

    assert not target.exists()
    assert not list(target.parent.glob("*.part"))


def test_openml_metadata_must_match_pinned_identity(tmp_path, monkeypatch):
    changed = _metadata()
    changed["id"] = "999"

    def fake_get(_url, **_kwargs):
        return _Response(payload={"data_set_description": changed})

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    with pytest.raises(ingest.PaymentDataIntegrityError, match="metadata differs"):
        ingest.obtain(tmp_path)
