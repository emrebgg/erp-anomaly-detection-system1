import hashlib
import json

import numpy as np
import pandas as pd
import pytest
import requests

from ieee_benchmark import ingest


def _frame(*, with_ids=True):
    frame = pd.DataFrame({
        "TransactionDT": [86400, 90000],
        "isFraud": pd.Categorical(["0.0", "1.0"]),
        "TransactionAmt": [1.25, 20.0],
        "ProductCD": pd.Categorical(["W", "C"]),
        "all_null_feature": [np.nan, np.nan],
    })
    if with_ids:
        frame.insert(0, "TransactionID", [2987000, 2987002])
    return frame


def _metadata():
    return {
        "id": str(ingest.DATA_ID), "version": str(ingest.DATA_VERSION),
        "name": "IEEE-CIS_Fraud_Detection", "format": "arff",
        "licence": ingest.EXPECTED_LICENSE, "url": ingest.ARFF_URL,
        "parquet_url": ingest.DATA_URL, "original_data_url": ingest.ORIGINAL_DATA_URL,
        "default_target_attribute": "isFraud", "md5_checksum": ingest.EXPECTED_ARFF_MD5,
    }


class _Response:
    def __init__(self, *, content=b"", payload=None, headers=None, stream_error=False):
        self.content, self.payload = content, payload
        self.headers = headers or {}
        self.stream_error = stream_error

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload

    def iter_content(self, chunk_size):
        if self.stream_error:
            yield self.content[:4]
            raise requests.ConnectionError("interrupted stream")
        for offset in range(0, len(self.content), 97):
            yield self.content[offset:offset + 97]


def _network_fixture(tmp_path, monkeypatch):
    source = tmp_path / "fixture.pq"
    _frame(with_ids=False).to_parquet(source, index=False)
    raw = source.read_bytes()
    monkeypatch.setattr(ingest, "EXPECTED_BYTES", len(raw))
    monkeypatch.setattr(ingest, "EXPECTED_ROWS", 2)
    monkeypatch.setattr(ingest, "EXPECTED_POSITIVES", 1)
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        assert url == ingest.DATA_URL
        return _Response(content=raw, headers={"Content-Length": str(len(raw))})

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    return raw, calls


def test_load_preserves_rows_missing_features_and_original_transaction_ids(tmp_path):
    path = tmp_path / "fixture.pq"
    _frame().to_parquet(path, index=False)
    frame = ingest.load_data(path, expected_rows=2, expected_positives=1)
    assert frame.index.name == "row_id"
    assert frame.index.tolist() == [2987000, 2987002]
    assert "TransactionID" not in frame
    assert frame.isFraud.tolist() == [0, 1]
    assert frame.isFraud.dtype == np.dtype("int8")
    assert frame.TransactionDT.tolist() == [86400, 90000]
    assert frame.all_null_feature.isna().all()
    assert frame.ProductCD.tolist() == ["W", "C"]
    assert frame.attrs["row_id_source"] == "TransactionID"


def test_load_absent_transaction_id_uses_source_ordinal_never_original_index(tmp_path):
    path = tmp_path / "fixture.pq"
    source = _frame(with_ids=False)
    source.index = [91, 7]
    source.to_parquet(path)
    frame = ingest.load_data(path, expected_rows=None, expected_positives=None)
    assert frame.index.tolist() == [0, 1]
    assert frame.attrs["row_id_source"] == "original_parquet_row_position"


@pytest.mark.parametrize("target", [[0, 0.5], [0, 2], [0, np.nan], [False, True], ["0", "bad"], ["0", " 1"]])
def test_load_rejects_invalid_target_before_conversion(tmp_path, target):
    path = tmp_path / "fixture.pq"
    frame = _frame()
    frame["isFraud"] = target
    frame.to_parquet(path, index=False)
    with pytest.raises(ingest.IEEEDataIntegrityError, match="binary numeric"):
        ingest.load_data(path, expected_rows=2, expected_positives=None)


@pytest.mark.parametrize("column,values,pattern", [
    ("TransactionDT", [0, np.inf], "non-finite"),
    ("TransactionDT", [0, -1], "nonnegative"),
    ("TransactionDT", ["0", "1"], "numeric source dtype"),
    ("TransactionID", [1, 1], "unique nonnegative integer"),
    ("TransactionID", [1, 1.2], "unique nonnegative integer"),
    ("TransactionID", [1, np.nan], "non-finite"),
])
def test_load_validates_timing_and_real_ids(tmp_path, column, values, pattern):
    path = tmp_path / "fixture.pq"
    frame = _frame()
    frame[column] = values
    frame.to_parquet(path, index=False)
    with pytest.raises(ingest.IEEEDataIntegrityError, match=pattern):
        ingest.load_data(path, expected_rows=2, expected_positives=1)


def test_load_checks_schema_row_and_positive_support(tmp_path):
    path = tmp_path / "fixture.pq"
    _frame().to_parquet(path, index=False)
    with pytest.raises(ingest.IEEEDataIntegrityError, match="Row count mismatch"):
        ingest.load_data(path, expected_rows=3)
    with pytest.raises(ingest.IEEEDataIntegrityError, match="Positive count mismatch"):
        ingest.load_data(path, expected_rows=2, expected_positives=2)
    _frame().drop(columns="isFraud").to_parquet(path, index=False)
    with pytest.raises(ingest.IEEEDataIntegrityError, match="schema requires"):
        ingest.load_data(path, expected_rows=2, expected_positives=1)


def test_obtain_streams_preflights_and_records_local_not_publisher_checksum(tmp_path, monkeypatch):
    raw, calls = _network_fixture(tmp_path, monkeypatch)
    path = ingest.obtain(tmp_path)
    assert path == tmp_path / "data/ieee_cis/raw/dataset_46858.pq"
    assert path.read_bytes() == raw
    assert [call[0] for call in calls] == [ingest.METADATA_URL, ingest.DATA_URL]
    assert calls[1][1] == {"stream": True, "timeout": (20, 90)}
    record = json.loads(path.with_name("source_metadata.json").read_text())
    assert record["sha256"] == hashlib.sha256(raw).hexdigest()
    assert record["bytes"] == len(raw)
    assert "not a publisher-supplied checksum" in record["checksum_note"]
    assert record["arff_md5_not_parquet"] == ingest.EXPECTED_ARFF_MD5
    assert record["preflight"]["rows"] == 2
    assert record["preflight"]["positive_rows"] == 1
    assert record["preflight"]["row_id_source"] == "original_parquet_row_position"
    assert "all_null_feature" in record["preflight"]["columns"]


def test_obtain_warm_cache_is_offline_and_never_rewrites(tmp_path, monkeypatch):
    raw, _ = _network_fixture(tmp_path, monkeypatch)
    path = ingest.obtain(tmp_path)
    snapshot = path.with_name("source_metadata.json")
    before = snapshot.read_bytes()

    def offline(*_args, **_kwargs):
        raise AssertionError("warm cache must not contact network")

    monkeypatch.setattr(ingest.requests, "get", offline)
    assert ingest.obtain(tmp_path) == path
    assert path.read_bytes() == raw
    assert snapshot.read_bytes() == before


@pytest.mark.parametrize("changed", ["raw", "hash", "license", "metadata", "support"])
def test_obtain_rejects_altered_raw_or_metadata_and_preserves_it(tmp_path, monkeypatch, changed):
    _, _ = _network_fixture(tmp_path, monkeypatch)
    path = ingest.obtain(tmp_path)
    snapshot = path.with_name("source_metadata.json")
    record = json.loads(snapshot.read_text())
    if changed == "raw":
        payload = path.read_bytes()
        path.write_bytes(b"X" + payload[1:])
    elif changed == "hash":
        record["sha256"] = "0" * 64
    elif changed == "license":
        record["license"] = "invented license"
    elif changed == "metadata":
        record["metadata"]["id"] = "1"
    else:
        record["preflight"]["positive_rows"] = 2
    if changed != "raw":
        snapshot.write_text(json.dumps(record))
    raw_before, meta_before = path.read_bytes(), snapshot.read_bytes()

    def offline(*_args, **_kwargs):
        raise AssertionError("changed snapshot must fail before network")

    monkeypatch.setattr(ingest.requests, "get", offline)
    with pytest.raises(ingest.IEEEDataIntegrityError, match="differs from pinned"):
        ingest.obtain(tmp_path)
    assert path.read_bytes() == raw_before
    assert snapshot.read_bytes() == meta_before


def test_obtain_rejects_wrong_metadata_before_download(tmp_path, monkeypatch):
    _, _ = _network_fixture(tmp_path, monkeypatch)
    changed = _metadata()
    changed["parquet_url"] = "https://example.com/wrong"
    monkeypatch.setattr(ingest.requests, "get", lambda *_a, **_k: _Response(payload={"data_set_description": changed}))
    with pytest.raises(ingest.IEEEDataIntegrityError, match="metadata differs"):
        ingest.obtain(tmp_path)
    assert not list((tmp_path / "data/ieee_cis/raw").iterdir())


@pytest.mark.parametrize("mode", ["truncated", "declared", "oversized", "html", "interrupted"])
def test_download_failure_leaves_no_published_source_or_temporary(tmp_path, monkeypatch, mode):
    raw, _ = _network_fixture(tmp_path, monkeypatch)

    def fake_get(url, **_kwargs):
        if url == ingest.METADATA_URL:
            return _Response(payload={"data_set_description": _metadata()})
        payload = raw[:-1] if mode == "truncated" else raw
        if mode == "html":
            payload = b"<html>" + b"x" * (len(raw) - 6)
        if mode == "oversized":
            payload = raw + b"extra"
        headers = {"Content-Length": "1"} if mode == "declared" else {}
        return _Response(content=payload, headers=headers, stream_error=mode == "interrupted")

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    with pytest.raises(ingest.IEEEDataIntegrityError):
        ingest.obtain(tmp_path)
    assert not list((tmp_path / "data/ieee_cis/raw").iterdir())


def test_publish_once_never_replaces_existing_bytes(tmp_path):
    existing, temporary = tmp_path / "existing", tmp_path / "temporary"
    existing.write_bytes(b"preserve")
    temporary.write_bytes(b"new")
    with pytest.raises(ingest.IEEEDataIntegrityError, match="refusing to overwrite"):
        ingest._publish_once(temporary, existing)
    assert existing.read_bytes() == b"preserve"
    assert temporary.read_bytes() == b"new"
