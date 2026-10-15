"""Pinned OpenML IEEE-CIS source with an offline-verifiable local snapshot.

OpenML supplies an MD5 for its ARFF, not for the Parquet downloaded here.
The Parquet SHA256 records the first verified local acquisition; it is not
represented as an independently published checksum.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

DATA_ID = 46858
DATA_VERSION = 2
METADATA_URL = "https://www.openml.org/api/v1/json/data/46858"
DATA_URL = "https://data.openml.org/datasets/0004/46858/dataset_46858.pq"
ARFF_URL = "https://openml.org/data/v1/download/22124421/IEEE-CIS_Fraud_Detection.arff"
ORIGINAL_DATA_URL = "https://www.kaggle.com/competitions/ieee-fraud-detection/data"
EXPECTED_ARFF_MD5 = "c61486155714ac7b9975dcdb96a060b9"
EXPECTED_LICENSE = "Kaggle and IEEE CIS"
EXPECTED_BYTES = 78_250_805
EXPECTED_ROWS = 590_540
EXPECTED_POSITIVES = 20_663
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024
TARGET_COLUMN = "isFraud"
TIME_COLUMN = "TransactionDT"
ID_COLUMN = "TransactionID"
CHECKSUM_NOTE = (
    "Parquet SHA256 is a local acquisition snapshot, not a publisher-supplied checksum. "
    "OpenML md5_checksum describes the ARFF URL and was not used to verify Parquet bytes."
)
LICENSE_NOTE = (
    "OpenML metadata reports 'Kaggle and IEEE CIS'; this does not grant a separate "
    "redistribution license or replace the original competition terms."
)


class IEEEDataIntegrityError(RuntimeError):
    """Source identity, cached bytes, or publisher-label schema changed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _metadata(value: Any) -> dict[str, str]:
    expected = {
        "id": str(DATA_ID), "version": str(DATA_VERSION),
        "name": "IEEE-CIS_Fraud_Detection", "format": "arff",
        "licence": EXPECTED_LICENSE, "url": ARFF_URL,
        "parquet_url": DATA_URL, "original_data_url": ORIGINAL_DATA_URL,
        "default_target_attribute": TARGET_COLUMN,
        "md5_checksum": EXPECTED_ARFF_MD5,
    }
    if not isinstance(value, dict) or any(value.get(key) != item for key, item in expected.items()):
        raise IEEEDataIntegrityError("OpenML metadata differs from pinned IEEE-CIS source")
    return expected


def _fetch_metadata() -> dict[str, str]:
    try:
        response = requests.get(METADATA_URL, timeout=(20, 90))
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise IEEEDataIntegrityError(f"Could not retrieve OpenML metadata: {exc}") from exc
    if not isinstance(payload, dict):
        raise IEEEDataIntegrityError("OpenML metadata response must be an object")
    return _metadata(payload.get("data_set_description"))


def _numeric(series: pd.Series, name: str) -> np.ndarray:
    if (not pd.api.types.is_numeric_dtype(series.dtype)
            or pd.api.types.is_bool_dtype(series.dtype)):
        raise IEEEDataIntegrityError(f"{name} must have a numeric source dtype")
    try:
        values = series.to_numpy(dtype=np.float64, na_value=np.nan)
    except (TypeError, ValueError) as exc:
        raise IEEEDataIntegrityError(f"{name} is not numeric") from exc
    if not np.isfinite(values).all():
        raise IEEEDataIntegrityError(f"{name} contains missing or non-finite values")
    return values


def _binary_target(series: pd.Series) -> np.ndarray:
    # OpenML's Parquet encodes the binary ARFF target as categorical strings.
    # Accept only the publisher's exact 0/1 representations, never rounding or
    # coercing arbitrary strings/fractional values into a fraud label.
    result = []
    for value in series:
        if isinstance(value, str) and value in ("0", "1", "0.0", "1.0"):
            result.append(int(float(value)))
        elif (isinstance(value, (int, float, np.integer, np.floating))
                and not isinstance(value, (bool, np.bool_))
                and np.isfinite(value) and value in (0, 1)):
            result.append(int(value))
        else:
            raise IEEEDataIntegrityError("isFraud must contain only binary numeric 0/1 labels")
    return np.asarray(result, dtype=np.int8)


def load_data(
    path: Path,
    expected_rows: int | None = EXPECTED_ROWS,
    expected_positives: int | None = EXPECTED_POSITIVES,
) -> pd.DataFrame:
    """Keep source order and fields; labels are strict binary publisher targets.

    OpenML version 2 documents removal of TransactionID. If it is absent, the
    stable row_id is the original Parquet row position, never a customer ID.
    """
    try:
        frame = pd.read_parquet(Path(path))
    except (OSError, ValueError, TypeError) as exc:
        raise IEEEDataIntegrityError(f"Could not parse IEEE-CIS Parquet: {exc}") from exc
    if (not isinstance(frame, pd.DataFrame) or isinstance(frame.columns, pd.MultiIndex)
            or frame.columns.has_duplicates or not all(isinstance(c, str) for c in frame.columns)):
        raise IEEEDataIntegrityError("IEEE-CIS columns must be unique strings")
    if not {TARGET_COLUMN, TIME_COLUMN}.issubset(frame.columns):
        raise IEEEDataIntegrityError("IEEE-CIS schema requires isFraud and TransactionDT")
    if expected_rows is not None and len(frame) != expected_rows:
        raise IEEEDataIntegrityError(f"Row count mismatch: expected {expected_rows}, got {len(frame)}")
    target_source_dtype = str(frame[TARGET_COLUMN].dtype)
    target = _binary_target(frame[TARGET_COLUMN])
    timing = _numeric(frame[TIME_COLUMN], TIME_COLUMN)
    if (timing < 0).any():
        raise IEEEDataIntegrityError("TransactionDT must be nonnegative")
    positives = int(target.sum())
    if expected_positives is not None and positives != expected_positives:
        raise IEEEDataIntegrityError(
            f"Positive count mismatch: expected {expected_positives}, got {positives}")
    if ID_COLUMN in frame:
        ids = _numeric(frame[ID_COLUMN], ID_COLUMN)
        limit = np.iinfo(np.int64)
        if ((ids != np.floor(ids)).any() or (ids < 0).any()
                or (ids >= limit.max).any() or pd.Series(ids).duplicated().any()):
            raise IEEEDataIntegrityError("TransactionID must contain unique nonnegative integer IDs")
        index = pd.Index(ids.astype(np.int64), name="row_id")
        frame = frame.drop(columns=ID_COLUMN)
        id_source = "TransactionID"
    else:
        index = pd.RangeIndex(len(frame), name="row_id")
        id_source = "original_parquet_row_position"
    frame.index = index
    frame[TARGET_COLUMN] = target.astype(np.int8)
    frame.attrs["row_id_source"] = id_source
    frame.attrs["target_source_dtype"] = target_source_dtype
    return frame


def _preflight(path: Path) -> dict[str, Any]:
    frame = load_data(path, expected_rows=EXPECTED_ROWS, expected_positives=EXPECTED_POSITIVES)
    return {
        "rows": len(frame), "positive_rows": int(frame[TARGET_COLUMN].sum()),
        "columns": list(frame.columns),
        "dtypes": {name: str(dtype) for name, dtype in frame.dtypes.items()},
        "row_id_source": frame.attrs["row_id_source"],
        "target_source_dtype": frame.attrs["target_source_dtype"],
        "time_min": float(frame[TIME_COLUMN].min()), "time_max": float(frame[TIME_COLUMN].max()),
    }


def _publish_once(temporary: Path, path: Path) -> None:
    """Publish a completed file atomically without replacing an existing file."""
    try:
        if os.name == "nt":
            # Unlike POSIX rename, Windows rename fails if the destination
            # exists. It also avoids requiring Windows hardlink permissions.
            os.rename(temporary, path)
        else:
            os.link(temporary, path)
            temporary.unlink()
    except FileExistsError as exc:
        raise IEEEDataIntegrityError(f"Preserve existing file; refusing to overwrite {path.name}") from exc


def _download(path: Path) -> dict[str, Any]:
    temporary: Path | None = None
    try:
        with requests.get(DATA_URL, stream=True, timeout=(20, 90)) as response:
            response.raise_for_status()
            declared = response.headers.get("Content-Length")
            if declared is not None:
                try:
                    size = int(declared)
                except (TypeError, ValueError) as exc:
                    raise IEEEDataIntegrityError("Invalid Parquet Content-Length") from exc
                if size != EXPECTED_BYTES or size > MAX_DOWNLOAD_BYTES:
                    raise IEEEDataIntegrityError("Parquet declared size differs from pinned source")
            fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
            temporary = Path(name)
            total = 0
            with os.fdopen(fd, "wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES or total > EXPECTED_BYTES:
                        raise IEEEDataIntegrityError("Parquet exceeds pinned byte size or 200 MB limit")
                    output.write(chunk)
            if total != EXPECTED_BYTES:
                raise IEEEDataIntegrityError("Downloaded Parquet size differs from pinned source")
        preflight = _preflight(temporary)
        _publish_once(temporary, path)
        temporary = None
        return preflight
    except requests.RequestException as exc:
        raise IEEEDataIntegrityError(f"Could not download IEEE-CIS source: {exc}") from exc
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _verify_cache(path: Path, snapshot: Path) -> None:
    try:
        record = json.loads(snapshot.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IEEEDataIntegrityError(f"Could not read cached source metadata: {exc}") from exc
    if not isinstance(record, dict):
        raise IEEEDataIntegrityError("Cached source metadata must be an object")
    expected = {
        "dataset_id": DATA_ID, "version": DATA_VERSION, "metadata_url": METADATA_URL,
        "download_url": DATA_URL, "original_data_url": ORIGINAL_DATA_URL,
        "license": EXPECTED_LICENSE, "license_note": LICENSE_NOTE,
        "checksum_note": CHECKSUM_NOTE, "arff_md5_not_parquet": EXPECTED_ARFF_MD5,
        "raw_file": path.name, "bytes": EXPECTED_BYTES, "sha256": _sha256(path),
    }
    if path.stat().st_size != EXPECTED_BYTES or any(record.get(k) != v for k, v in expected.items()):
        raise IEEEDataIntegrityError("Cached Parquet or metadata differs from pinned snapshot; refusing to overwrite")
    metadata = _metadata(record.get("metadata"))
    preflight = record.get("preflight")
    if (record.get("metadata") != metadata or not isinstance(preflight, dict)
            or preflight.get("rows") != EXPECTED_ROWS
            or preflight.get("positive_rows") != EXPECTED_POSITIVES
            or not isinstance(preflight.get("columns"), list)
            or not {TARGET_COLUMN, TIME_COLUMN}.issubset(preflight["columns"])
            or preflight.get("row_id_source") not in ("TransactionID", "original_parquet_row_position")):
        raise IEEEDataIntegrityError("Cached OpenML identity or preflight differs from pinned snapshot")


def obtain(root: Path) -> Path:
    """Acquire the official Parquet once; warm cache is checked without network."""
    raw = Path(root) / "data" / "ieee_cis" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    path, snapshot = raw / "dataset_46858.pq", raw / "source_metadata.json"
    if path.exists() or snapshot.exists():
        if not path.is_file() or not snapshot.is_file():
            raise IEEEDataIntegrityError("Incomplete cached source snapshot; preserve existing files")
        _verify_cache(path, snapshot)
        return path
    metadata = _fetch_metadata()
    preflight = _download(path)
    record = {
        "dataset_id": DATA_ID, "version": DATA_VERSION, "metadata_url": METADATA_URL,
        "download_url": DATA_URL, "original_data_url": ORIGINAL_DATA_URL,
        "metadata": metadata, "license": EXPECTED_LICENSE, "license_note": LICENSE_NOTE,
        "checksum_note": CHECKSUM_NOTE, "arff_md5_not_parquet": EXPECTED_ARFF_MD5,
        "raw_file": path.name, "bytes": path.stat().st_size,
        "sha256": _sha256(path), "preflight": preflight,
    }
    fd, name = tempfile.mkstemp(prefix=f".{snapshot.name}.", suffix=".part", dir=raw)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
        _publish_once(temporary, snapshot)
    finally:
        if temporary.exists():
            temporary.unlink()
    return path
