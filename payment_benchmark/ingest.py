"""Pinned ingestion for the independent OpenML credit-card fraud benchmark."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
from scipy.io import arff


DATA_ID = 1597
DATA_VERSION = 1
METADATA_URL = "https://www.openml.org/api/v1/json/data/1597"
DATA_URL = "https://openml.org/data/v1/download/1673544/creditcard.arff"
EXPECTED_MD5 = "178bcf9bb1f31a3dfe12d0e577884add"
EXPECTED_LICENSE = "Public"
MAX_DOWNLOAD_BYTES = 300 * 1024 * 1024
EXPECTED_ROWS = 284_807
EXPECTED_POSITIVES = 492
FEATURE_COLUMNS = ["Time", *(f"V{i}" for i in range(1, 29)), "Amount"]
CLASS_COLUMN = "Class"
DATA_COLUMNS = [*FEATURE_COLUMNS, CLASS_COLUMN]


class PaymentDataIntegrityError(RuntimeError):
    """Raised when OpenML metadata, source bytes, or parsed data drift."""


def _raw_dir(root: Path) -> Path:
    return Path(root) / "data" / "card_payments" / "raw"


def _md5_file(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _description(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data_set_description"), dict):
        raise PaymentDataIntegrityError("OpenML response is not a data-set description")
    return payload["data_set_description"]


def _validate_metadata(description: dict[str, Any]) -> dict[str, Any]:
    expected = {
        "id": str(DATA_ID),
        "version": str(DATA_VERSION),
        "name": "creditcard",
        "licence": EXPECTED_LICENSE,
        "url": DATA_URL,
        "md5_checksum": EXPECTED_MD5,
    }
    mismatches = {
        key: (wanted, description.get(key))
        for key, wanted in expected.items()
        if str(description.get(key, "")) != wanted
    }
    if mismatches:
        raise PaymentDataIntegrityError(f"OpenML metadata differs from pinned source: {mismatches}")
    return {key: description[key] for key in expected}


def _fetch_metadata() -> dict[str, Any]:
    try:
        response = requests.get(METADATA_URL, timeout=(20, 90))
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentDataIntegrityError(f"Could not retrieve OpenML data metadata: {exc}") from exc
    return _validate_metadata(_description(payload))


def _verify_existing(path: Path) -> None:
    if not path.is_file():
        raise PaymentDataIntegrityError(f"Required source file is missing: {path}")
    actual = _md5_file(path)
    if actual != EXPECTED_MD5:
        raise PaymentDataIntegrityError(
            f"MD5 mismatch for {path.name}: expected {EXPECTED_MD5}, got {actual}; refusing to overwrite"
        )


def _verify_cached_snapshot(path: Path, manifest_path: Path) -> None:
    """Validate a complete cached source snapshot without contacting OpenML."""
    _verify_existing(path)
    try:
        record = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PaymentDataIntegrityError(f"Could not read cached source metadata: {exc}") from exc
    if not isinstance(record, dict):
        raise PaymentDataIntegrityError("Cached source metadata must be a JSON object")

    expected = {
        "dataset_id": DATA_ID,
        "version": DATA_VERSION,
        "metadata_url": METADATA_URL,
        "download_url": DATA_URL,
        "license": EXPECTED_LICENSE,
        "license_note": "OpenML metadata reports 'Public'; this records the source value, not a legal interpretation.",
        "md5": EXPECTED_MD5,
        "raw_file": path.name,
        "bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
    }
    mismatches = {
        key: (value, record.get(key))
        for key, value in expected.items()
        if record.get(key) != value
    }
    try:
        cached_metadata = _validate_metadata(record.get("metadata"))
    except PaymentDataIntegrityError as exc:
        raise PaymentDataIntegrityError(f"Cached OpenML metadata is invalid: {exc}") from exc
    if mismatches:
        raise PaymentDataIntegrityError(f"Cached source metadata differs from pinned snapshot: {mismatches}")
    if record.get("metadata") != cached_metadata:
        raise PaymentDataIntegrityError("Cached OpenML metadata contains unexpected fields")


def _download(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: str | None = None
    try:
        with requests.get(DATA_URL, stream=True, timeout=(20, 90)) as response:
            response.raise_for_status()
            content_length = response.headers.get("Content-Length")
            if content_length is not None:
                try:
                    declared_size = int(content_length)
                except ValueError as exc:
                    raise PaymentDataIntegrityError("Download has an invalid Content-Length") from exc
                if declared_size < 0 or declared_size > MAX_DOWNLOAD_BYTES:
                    raise PaymentDataIntegrityError("Download exceeds the 300 MB source limit")

            fd, temporary = tempfile.mkstemp(
                prefix=f".{path.name}.", suffix=".part", dir=path.parent
            )
            digest = hashlib.md5(usedforsecurity=False)
            total = 0
            with os.fdopen(fd, "wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise PaymentDataIntegrityError("Download exceeds the 300 MB source limit")
                    digest.update(chunk)
                    output.write(chunk)
            actual = digest.hexdigest()
            if actual != EXPECTED_MD5:
                raise PaymentDataIntegrityError(
                    f"Downloaded MD5 mismatch: expected {EXPECTED_MD5}, got {actual}"
                )
            if content_length is not None and total != int(content_length):
                raise PaymentDataIntegrityError(
                    f"Download size mismatch: expected {content_length} bytes, got {total}"
                )

        # A concurrent or pre-existing file is never replaced without first
        # confirming that it is the same pinned source.
        if path.exists():
            _verify_existing(path)
            os.unlink(temporary)
        else:
            os.replace(temporary, path)
        temporary = None
    except requests.RequestException as exc:
        raise PaymentDataIntegrityError(f"Could not download OpenML source: {exc}") from exc
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)


def obtain(root: Path) -> Path:
    """Fetch and verify the pinned source, recording its provenance beside it."""
    root = Path(root)
    raw = _raw_dir(root)
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / "creditcard.arff"
    manifest_path = raw / "source_metadata.json"
    has_data = path.exists()
    has_manifest = manifest_path.exists()
    if has_data or has_manifest:
        if has_data:
            _verify_existing(path)
        if not has_data or not has_manifest:
            raise PaymentDataIntegrityError(
                "Incomplete cached source snapshot: creditcard.arff and source_metadata.json must both exist"
            )
        # Check source bytes before doing anything that could require network
        # access, then validate the paired snapshot and leave it unchanged.
        _verify_existing(path)
        _verify_cached_snapshot(path, manifest_path)
        return path

    metadata = _fetch_metadata()
    _download(path)

    source_record = {
        "dataset_id": DATA_ID,
        "version": DATA_VERSION,
        "metadata_url": METADATA_URL,
        "download_url": DATA_URL,
        "metadata": metadata,
        "license": EXPECTED_LICENSE,
        "license_note": "OpenML metadata reports 'Public'; this records the source value, not a legal interpretation.",
        "md5": EXPECTED_MD5,
        "sha256": _sha256_file(path),
        "bytes": path.stat().st_size,
        "raw_file": path.name,
    }
    fd, temporary = tempfile.mkstemp(prefix=f".{manifest_path.name}.", suffix=".part", dir=raw)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(source_record, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temporary, manifest_path)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return path


def _decode_label(value: Any) -> int:
    if isinstance(value, bytes):
        try:
            value = value.decode("ascii")
        except UnicodeDecodeError as exc:
            raise PaymentDataIntegrityError("Class contains a non-ASCII value") from exc
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise PaymentDataIntegrityError(f"Class contains an invalid label: {value!r}") from exc
    if not math.isfinite(parsed) or parsed not in (0.0, 1.0):
        raise PaymentDataIntegrityError(f"Class must contain only binary 0/1 labels; found {value!r}")
    return int(parsed)


def load_data(
    path: Path,
    expected_rows: int | None = EXPECTED_ROWS,
    expected_positives: int | None = EXPECTED_POSITIVES,
) -> pd.DataFrame:
    """Read source rows without feature changes; row_id is the stable source position."""
    try:
        records, attributes = arff.loadarff(Path(path))
    except (OSError, ValueError, EOFError) as exc:
        raise PaymentDataIntegrityError(f"Could not parse credit-card ARFF: {exc}") from exc

    source_columns = list(attributes.names())
    if source_columns != DATA_COLUMNS:
        raise PaymentDataIntegrityError(
            f"Unexpected ARFF schema: expected {DATA_COLUMNS}, got {source_columns}"
        )
    frame = pd.DataFrame.from_records(records, columns=DATA_COLUMNS)
    if expected_rows is not None and len(frame) != expected_rows:
        raise PaymentDataIntegrityError(
            f"Row count mismatch: expected {expected_rows}, got {len(frame)}"
        )

    frame[CLASS_COLUMN] = pd.Series(
        [_decode_label(value) for value in frame[CLASS_COLUMN]], index=frame.index, dtype="int8"
    )
    features = frame[FEATURE_COLUMNS].to_numpy(dtype=np.float64, copy=False)
    if not np.isfinite(features).all():
        raise PaymentDataIntegrityError("Features contain missing or non-finite values")
    if (frame["Time"] < 0).any() or (frame["Amount"] < 0).any():
        raise PaymentDataIntegrityError("Time and Amount must be nonnegative")

    positives = int(frame[CLASS_COLUMN].sum())
    if expected_positives is not None and positives != expected_positives:
        raise PaymentDataIntegrityError(
            f"Positive count mismatch: expected {expected_positives}, got {positives}"
        )
    frame.index = pd.RangeIndex(start=0, stop=len(frame), name="row_id")
    return frame
