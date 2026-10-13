"""Pinned, non-extracting loader for the synthetic SAP IDES fraud tables."""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import pandas as pd
import requests


REPOSITORY = "https://github.com/JSch25/SAP-ERP-Fraud-Data"
COMMIT = "918444c65eeb220ccb512b0cf80615b6cb9e81b1"
RAW_BASE = f"https://raw.githubusercontent.com/JSch25/SAP-ERP-Fraud-Data/{COMMIT}"
LICENSE_NAME = "CC BY-NC 4.0"
ORIGIN = (
    "Synthetic SAP IDES business processes and fraud scenarios executed on SAP ECC 6.0 EHP7, "
    "then synthetically multiplied; not observed real-company fraud."
)

SOURCE_FILES: dict[str, dict[str, str]] = {
    "01_BKPF_BSEG_Data_Set.zip": {
        "sha256": "2e1791f7d1802fe764522a805249245099f22fae8e8945e475d2a5d262d3b5e8",
        "url": f"{RAW_BASE}/01_BKPF_BSEG_Data_Set.zip",
    },
    "02_CDHDR-CDPOS_Data_Set.zip": {
        "sha256": "eea2d331385f609332b50b74ddad3fa2d13b543d3e674e942d00d64d72bc7e14",
        "url": f"{RAW_BASE}/02_CDHDR-CDPOS_Data_Set.zip",
    },
    "LICENSE.txt": {
        "sha256": "c1985faf54d47ea6c747487356692aa93b1ef1822529cfc443cf56f86efd3eed",
        "url": f"{RAW_BASE}/LICENSE.txt",
    },
    "README.md": {
        "sha256": "52799c3271f89abbbb88652be0f4bbdc4066090f8df336e71a3b4e168d339cc0",
        "url": f"{RAW_BASE}/README.md",
    },
}

TABLES: dict[str, dict[str, str]] = {
    "accounting": {
        "archive": "01_BKPF_BSEG_Data_Set.zip",
        "member": "BKPF_BSEG.csv",
        "template_column": "Prozess_händisch",
        "instance_column": "Prozess",
    },
    "changes": {
        "archive": "02_CDHDR-CDPOS_Data_Set.zip",
        "member": "CDHDR-CDPOS.csv",
        "template_column": "Prozess",
        "instance_column": "",
    },
}

# These are observed counts for the pinned archive. `Fraud` denotes the full
# process/variant, while `Fraud (2. Label)` is positive only on fraud-indicating rows.
EXPECTED_COUNTS: dict[str, dict[str, int]] = {
    "accounting": {
        "rows": 48_160,
        "local_positives": 3_700,
        "process_positives": 4_420,
        "instances": 4_700,
    },
    "changes": {
        "rows": 50_320,
        "local_positives": 4_620,
        "process_positives": 6_700,
    },
}

LOCAL_LABEL_COLUMN = "Fraud (2. Label)"
PROCESS_LABEL_COLUMN = "Fraud"


class LabeledERPIntegrityError(RuntimeError):
    """Raised when source bytes, CSV schema, labels, or pinned counts drift."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _raw_dir(root: Path) -> Path:
    return Path(root) / "data" / "sap_ides" / "raw"


def _verify_file(path: Path, expected: str) -> str:
    if not path.is_file():
        raise LabeledERPIntegrityError(f"Required pinned source file is missing: {path}")
    actual = sha256_file(path)
    if actual != expected:
        raise LabeledERPIntegrityError(
            f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}"
        )
    return actual


def _download_missing(path: Path, url: str, expected: str) -> str:
    """Fetch one small pinned source file; never replace an existing file."""
    response = requests.get(url, timeout=(20, 90))
    response.raise_for_status()
    content = response.content
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise LabeledERPIntegrityError(
            f"Downloaded SHA-256 mismatch for {path.name}: expected {expected}, got {actual}"
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        # A concurrent or pre-existing file is never overwritten.
        if path.exists():
            if sha256_file(path) != expected:
                raise LabeledERPIntegrityError(f"Refusing to overwrite changed source file: {path}")
            os.unlink(temporary)
        else:
            os.replace(temporary, path)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return _verify_file(path, expected)


def obtain(root: Path) -> dict[str, Any]:
    """Ensure only the accounting/change archives and source docs are present and verified."""
    raw = _raw_dir(Path(root))
    raw.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}
    for name, spec in SOURCE_FILES.items():
        path = raw / name
        digest = (
            _verify_file(path, spec["sha256"])
            if path.exists()
            else _download_missing(path, spec["url"], spec["sha256"])
        )
        files[name] = {
            "path": str(path.relative_to(Path(root))),
            "url": spec["url"],
            "bytes": path.stat().st_size,
            "sha256": digest,
        }

    # Include the locally supplied repository metadata when it exists, without
    # making its absence trigger a download of the third, large trace archive.
    metadata_path = raw / "repository_metadata.json"
    if metadata_path.is_file():
        files[metadata_path.name] = {
            "path": str(metadata_path.relative_to(Path(root))),
            "bytes": metadata_path.stat().st_size,
            "sha256": sha256_file(metadata_path),
        }

    return {
        "dataset": "JSch25/SAP-ERP-Fraud-Data (accounting and change tables)",
        "repository": REPOSITORY,
        "commit": COMMIT,
        "origin": ORIGIN,
        "license": LICENSE_NAME,
        "license_url": "https://creativecommons.org/licenses/by-nc/4.0/",
        "files": files,
        "published_split": None,
        "published_split_note": "The pinned repository provides source ZIPs, not train/test split artifacts.",
    }


def _safe_member(member: str) -> bool:
    path = PurePosixPath(member)
    return not path.is_absolute() and ".." not in path.parts and "\\" not in member


def _read_csv_from_archive(path: Path, expected_member: str) -> pd.DataFrame:
    if not zipfile.is_zipfile(path):
        raise LabeledERPIntegrityError(f"Source archive is not a valid ZIP: {path.name}")
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if any(not _safe_member(name) for name in names):
                raise LabeledERPIntegrityError(f"Unsafe ZIP member in {path.name}")
            if names != [expected_member]:
                raise LabeledERPIntegrityError(
                    f"Unexpected members in {path.name}: expected only {expected_member!r}, got {names!r}"
                )
            payload = archive.read(expected_member)
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise LabeledERPIntegrityError(f"Could not read source archive {path.name}: {exc}") from exc

    try:
        return pd.read_csv(
            io.BytesIO(payload),
            encoding="utf-8-sig",
            dtype=str,
            keep_default_na=False,
            low_memory=False,
        )
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as exc:
        raise LabeledERPIntegrityError(f"Could not parse {expected_member}: {exc}") from exc


def _strict_binary(series: pd.Series, label_name: str) -> pd.Series:
    parsed = pd.to_numeric(series, errors="coerce")
    if parsed.isna().any() or not parsed.map(lambda value: math.isfinite(float(value))).all():
        raise LabeledERPIntegrityError(f"{label_name} contains a missing or non-numeric label")
    values = set(parsed.unique().tolist())
    if not values.issubset({0, 1}):
        raise LabeledERPIntegrityError(f"{label_name} must contain only binary 0/1 values; found {values}")
    return parsed.astype("int8")


def _strict_integer(series: pd.Series, column: str) -> pd.Series:
    parsed = pd.to_numeric(series, errors="coerce")
    if parsed.isna().any() or not parsed.map(lambda value: math.isfinite(float(value)) and float(value).is_integer()).all():
        raise LabeledERPIntegrityError(f"{column} contains a missing or non-integer value")
    return parsed.astype("int64")


def _validate_counts(table: str, frame: pd.DataFrame, expected: dict[str, int] | None) -> None:
    if expected is None:
        return
    observed = {
        "rows": len(frame),
        "local_positives": int(frame["_label"].sum()),
        "process_positives": int(frame["_process_label"].sum()),
    }
    if "instances" in expected:
        observed["instances"] = int(frame["_instance_id"].nunique())
    mismatches = {
        key: (wanted, observed.get(key))
        for key, wanted in expected.items()
        if observed.get(key) != wanted
    }
    if mismatches:
        raise LabeledERPIntegrityError(f"{table} pinned count mismatch (expected, observed): {mismatches}")


def load_table(
    root: Path,
    table: str = "accounting",
    *,
    expected_counts: dict[str, int] | None = None,
) -> pd.DataFrame:
    """Read one pinned CSV directly from its ZIP and append canonical label/group fields.

    Raw source fields remain unchanged for evidence and auditability. Set
    ``expected_counts`` explicitly for small fixtures; otherwise the pinned
    archive's observed row/label counts are enforced.
    """
    if table not in TABLES:
        raise ValueError(f"Unknown table {table!r}; choose 'accounting' or 'changes'.")
    spec = TABLES[table]
    source = SOURCE_FILES[spec["archive"]]
    archive_path = _raw_dir(Path(root)) / spec["archive"]
    _verify_file(archive_path, source["sha256"])
    frame = _read_csv_from_archive(archive_path, spec["member"])

    required = {LOCAL_LABEL_COLUMN, PROCESS_LABEL_COLUMN, spec["template_column"]}
    if spec["instance_column"]:
        required.add(spec["instance_column"])
    missing = required.difference(frame.columns)
    if missing:
        raise LabeledERPIntegrityError(f"{table} source CSV is missing required columns: {sorted(missing)}")

    frame["_row_id"] = pd.Series(
        (f"{table}:row:{index}" for index in range(len(frame))), index=frame.index, dtype="string"
    )
    frame["_template_id"] = _strict_integer(frame[spec["template_column"]], spec["template_column"])
    frame["_label"] = _strict_binary(frame[LOCAL_LABEL_COLUMN], LOCAL_LABEL_COLUMN)
    frame["_process_label"] = _strict_binary(frame[PROCESS_LABEL_COLUMN], PROCESS_LABEL_COLUMN)
    if spec["instance_column"]:
        frame["_instance_id"] = frame[spec["instance_column"]].astype("string")
    else:
        frame["_instance_id"] = pd.Series(pd.NA, index=frame.index, dtype="string")

    _validate_counts(table, frame, EXPECTED_COUNTS[table] if expected_counts is None else expected_counts)
    return frame

