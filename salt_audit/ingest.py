"""Fetch, verify, and profile the SAP SALT tables from RelBench's pinned archive.

This module only prepares immutable source artifacts. It does not score orders or
assign anomaly/fraud labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ARCHIVE_URL = "https://relbench.stanford.edu/download/rel-salt/db.zip"
EXPECTED_ARCHIVE_SHA256 = "fca91ab7d9e37646dcf1cb0007cc4229e9b23ef3c85f3c9e578d0f3fcb167001"
EXPECTED_ARCHIVE_BYTES = 35_303_376

# Pinned upstream SAP sample-repository snapshot. The SAP dataset card itself
# remains gated; this snapshot documents origin/terms and records the declared
# RelBench integration without fetching gated Hugging Face files.
SAP_REPO_COMMIT = "b33064097d6356f3efb21932373b957dd6cc7f42"
SAP_README_URL = f"https://raw.githubusercontent.com/SAP-samples/salt/{SAP_REPO_COMMIT}/README.md"
SAP_README_SHA256 = "4e3fb06ce3ebd745e42299000c0a7815beec5109e8e78f78833c926da89a4282"
SAP_LICENSE_URL = f"https://raw.githubusercontent.com/SAP-samples/salt/{SAP_REPO_COMMIT}/LICENSES/CC-BY-NC-4.0.txt"
SAP_LICENSE_SHA256 = "3711f963c05d0be80d53e5923308a6dee31b203da23435c9cfb7c7b6e4dd5e19"
SAP_DATASET_CARD_URL = "https://huggingface.co/datasets/SAP/SALT"
SAP_PAPER_URL = "https://arxiv.org/abs/2501.03413"
RELBench_LOADER_URL = "https://github.com/stanford-star/relbench/blob/main/relbench/datasets/salt.py"

DATA_FILES = {
    "salesdocumentitem.parquet": {
        "bytes": 42_740_763,
        "sha256": "6f08a6c7f3658e2d99fdfc088f2e0bd53205a515f7119a7e91c73a4b647af404",
        "rows": 2_319_540,
    },
    "salesdocument.parquet": {
        "bytes": 8_756_256,
        "sha256": "07885007948b482d59a158ed9625be0f3df89e96699078768f765c7b05092146",
        "rows": 500_908,
    },
    "customer.parquet": {
        "bytes": 1_793_177,
        "sha256": "9c44e7366e6f9e04201e5b2cb75e2cfbac2cbefb9c69092aef84a26eb3c5526a",
        "rows": 139_607,
    },
    "address.parquet": {
        "bytes": 9_710_902,
        "sha256": "95a27bf303ac37d77abd90472390de1fcffeda4bafac09f3576d91d656873e7b",
        "rows": 1_788_887,
    },
}

EXPECTED_MEMBERS = {f"db/{name}" for name in DATA_FILES} | {"db"}
KEY_COLUMNS = {
    "SALESDOCUMENT", "SALESDOCUMENTITEM", "ID", "CUSTOMER", "ADDRESSID",
    "PRODUCT", "SOLDTOPARTY", "SHIPTOPARTY", "BILLTOPARTY", "PAYERPARTY",
}
SAFE_STRING_SAMPLES = {
    "COUNTRY", "REGION", "SALESDOCUMENTTYPE", "SALESORGANIZATION",
    "DISTRIBUTIONCHANNEL", "ORGANIZATIONDIVISION", "BILLINGCOMPANYCODE",
    "TRANSACTIONCURRENCY", "SALESDOCUMENTITEMCATEGORY",
}


class SaltIntegrityError(RuntimeError):
    """Raised when source bytes or archive structure differ from the pinned release."""


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch_verified(url: str, target: Path, expected_sha256: str) -> dict[str, Any]:
    import requests

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        actual = sha256_file(target)
        if actual != expected_sha256:
            raise SaltIntegrityError(f"Cached source differs from pinned SHA-256: {target}")
        return {"url": url, "path": target.name, "bytes": target.stat().st_size, "sha256": actual}

    digest = hashlib.sha256()
    with requests.get(url, stream=True, timeout=(30, 180)) as response:
        response.raise_for_status()
        fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as output:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        output.write(chunk)
                        digest.update(chunk)
            actual = digest.hexdigest()
            if actual != expected_sha256:
                raise SaltIntegrityError(f"Downloaded source SHA-256 mismatch for {url}")
            Path(temp_name).replace(target)
        except Exception:
            Path(temp_name).unlink(missing_ok=True)
            raise
    return {"url": url, "path": target.name, "bytes": target.stat().st_size, "sha256": actual}


def download_archive(cache_dir: Path) -> Path:
    """Download the public, publisher-endorsed RelBench snapshot and pin-check it."""
    cache_dir = Path(cache_dir)
    path = cache_dir / "db.zip"
    info = _fetch_verified(ARCHIVE_URL, path, EXPECTED_ARCHIVE_SHA256)
    if info["bytes"] != EXPECTED_ARCHIVE_BYTES:
        raise SaltIntegrityError("Pinned SALT archive has an unexpected byte length")
    return path


def _safe_member_name(name: str) -> str:
    if "\\" in name or name.startswith("/"):
        raise SaltIntegrityError(f"Unsafe ZIP member path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("..", "") for part in path.parts) or ":" in path.parts[0]:
        raise SaltIntegrityError(f"Unsafe ZIP member path: {name!r}")
    return path.as_posix()


def _validate_archive(archive_path: Path, expected_sha256: str = EXPECTED_ARCHIVE_SHA256) -> None:
    actual = sha256_file(archive_path)
    if actual != expected_sha256:
        raise SaltIntegrityError(f"Archive SHA-256 mismatch: expected {expected_sha256}, got {actual}")
    with zipfile.ZipFile(archive_path) as archive:
        names = set()
        for info in archive.infolist():
            name = _safe_member_name(info.filename)
            names.add(name)
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise SaltIntegrityError(f"ZIP symlinks are not allowed: {name}")
            if info.file_size > max(v["bytes"] for v in DATA_FILES.values()):
                raise SaltIntegrityError(f"Unexpectedly large ZIP member: {name}")
        if names != EXPECTED_MEMBERS:
            raise SaltIntegrityError(f"Unexpected SALT archive members: {sorted(names)}")
        for name, spec in DATA_FILES.items():
            info = archive.getinfo(f"db/{name}")
            if info.file_size != spec["bytes"]:
                raise SaltIntegrityError(f"Unexpected size for db/{name}")


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def profile_table(path: Path) -> dict[str, Any]:
    """Return row/schema/null/time/numeric metadata with safe categorical examples only."""
    table = pq.read_table(path)
    columns: dict[str, Any] = {}
    for field in table.schema:
        arr = table[field.name].combine_chunks()
        details: dict[str, Any] = {"type": str(field.type), "null_count": arr.null_count}
        if pa.types.is_string(field.type) or pa.types.is_large_string(field.type):
            details["blank_count"] = pc.sum(pc.equal(arr, "")).as_py() or 0
            if field.name in SAFE_STRING_SAMPLES:
                vals = arr.drop_null().to_pylist()
                details["example_values"] = sorted(set(vals))[:5]
        elif pa.types.is_integer(field.type) and field.name not in KEY_COLUMNS:
            details["min"] = _json_value(pc.min(arr).as_py())
            details["max"] = _json_value(pc.max(arr).as_py())
            details["distinct_count"] = int(pc.count_distinct(arr).as_py())
            details["zero_count"] = int(pc.sum(pc.equal(arr, 0)).as_py() or 0)
        elif pa.types.is_timestamp(field.type) or pa.types.is_date(field.type):
            details["min"] = _json_value(pc.min(arr).as_py())
            details["max"] = _json_value(pc.max(arr).as_py())
        columns[field.name] = details
    return {"rows": table.num_rows, "columns": columns}


def _verify_publisher_documents(out_dir: Path) -> dict[str, Any]:
    readme = _fetch_verified(SAP_README_URL, out_dir / "SAP_SALT_README.md", SAP_README_SHA256)
    license_info = _fetch_verified(SAP_LICENSE_URL, out_dir / "SAP_SALT_LICENSE.txt", SAP_LICENSE_SHA256)
    return {"readme": readme, "license_text": license_info}


def _key_and_foreign_key_checks(output_dir: Path) -> dict[str, Any]:
    tables = {name.removesuffix(".parquet"): pq.read_table(output_dir / name) for name in DATA_FILES}
    primary_keys = {
        "salesdocument.SALESDOCUMENT": (tables["salesdocument"], "SALESDOCUMENT"),
        "salesdocumentitem.ID": (tables["salesdocumentitem"], "ID"),
        "customer.CUSTOMER": (tables["customer"], "CUSTOMER"),
        "address.ADDRESSID": (tables["address"], "ADDRESSID"),
    }
    pk_results = {}
    for key, (table, column) in primary_keys.items():
        distinct = int(pc.count_distinct(table[column]).as_py())
        pk_results[key] = {"rows": table.num_rows, "distinct_count": distinct, "unique": distinct == table.num_rows}

    relations = [
        ("salesdocumentitem.SALESDOCUMENT", tables["salesdocumentitem"], "SALESDOCUMENT", tables["salesdocument"], "SALESDOCUMENT"),
        ("customer.ADDRESSID", tables["customer"], "ADDRESSID", tables["address"], "ADDRESSID"),
        *((f"salesdocumentitem.{role}", tables["salesdocumentitem"], role, tables["customer"], "CUSTOMER")
          for role in ("SOLDTOPARTY", "SHIPTOPARTY", "BILLTOPARTY", "PAYERPARTY")),
    ]
    fk_results = {}
    for name, source, source_col, target, target_col in relations:
        matched = pc.is_in(source[source_col], value_set=target[target_col])
        matched_count = int(pc.sum(matched).as_py() or 0)
        fk_results[name] = {
            "rows": source.num_rows,
            "matched_count": matched_count,
            "missing_count": source.num_rows - matched_count,
        }
    return {"primary_keys": pk_results, "foreign_keys": fk_results}


def ingest_archive(
    archive_path: Path,
    output_dir: Path,
    *,
    expected_archive_sha256: str = EXPECTED_ARCHIVE_SHA256,
    fetch_publisher_docs: bool = True,
    repo_root: Path | None = None,
    manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Verify and extract the four original relational tables; write a provenance manifest.

    `expected_archive_sha256` exists for isolated tests. Production callers should
    use its pinned default and never override it.
    """
    archive_path, output_dir = Path(archive_path), Path(output_dir)
    _validate_archive(archive_path, expected_archive_sha256)
    output_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(archive_path) as archive, tempfile.TemporaryDirectory(dir=output_dir) as tmp:
        staging = Path(tmp)
        file_records: dict[str, Any] = {}
        for name, spec in DATA_FILES.items():
            member = f"db/{name}"
            target = staging / name
            with archive.open(member) as source, target.open("wb") as dest:
                shutil.copyfileobj(source, dest, length=1024 * 1024)
            actual_hash = sha256_file(target)
            if expected_archive_sha256 == EXPECTED_ARCHIVE_SHA256 and actual_hash != spec["sha256"]:
                raise SaltIntegrityError(f"Extracted table SHA-256 mismatch: {name}")
            actual_size = target.stat().st_size
            if actual_size != spec["bytes"]:
                raise SaltIntegrityError(f"Extracted table size mismatch: {name}")
            stats = profile_table(target)
            if stats["rows"] != spec["rows"]:
                raise SaltIntegrityError(f"Extracted table row-count mismatch: {name}")
            file_records[name] = {"bytes": actual_size, "sha256": actual_hash, **stats}

        # Check every pre-existing destination first so a conflict cannot leave a
        # partially refreshed table set behind.
        for name in DATA_FILES:
            target = output_dir / name
            if target.exists():
                if sha256_file(target) != file_records[name]["sha256"]:
                    raise SaltIntegrityError(f"Refusing to overwrite existing table with different bytes: {target}")
        for name in DATA_FILES:
            source, target = staging / name, output_dir / name
            if target.exists():
                source.unlink()  # Keep an already-verified immutable table in place.
            else:
                source.replace(target)

    metadata_dir = Path(manifest_path).parent if manifest_path else output_dir.parent
    docs = _verify_publisher_documents(metadata_dir) if fetch_publisher_docs else {
        "readme": {"url": SAP_README_URL, "sha256": SAP_README_SHA256, "path": "SAP_SALT_README.md"},
        "license_text": {"url": SAP_LICENSE_URL, "sha256": SAP_LICENSE_SHA256, "path": "SAP_SALT_LICENSE.txt"},
    }
    for name, record in file_records.items():
        artifact_path = output_dir / name
        if repo_root is not None:
            record["path"] = artifact_path.resolve().relative_to(Path(repo_root).resolve()).as_posix()
        else:
            record["path"] = artifact_path.as_posix()
    integrity = _key_and_foreign_key_checks(output_dir)
    analysis = {
        "ingest_code_sha256": sha256_file(Path(__file__)),
        "source": "SAP SALT via publisher-endorsed RelBench public archive",
        "archive_sha256": sha256_file(archive_path),
        "archive": {
            "url": ARCHIVE_URL,
            "sha256": sha256_file(archive_path),
            "bytes": archive_path.stat().st_size,
        },
        "publisher_metadata": docs,
        "provenance": {
            "publisher": "SAP SE",
            "sap_repository_commit": SAP_REPO_COMMIT,
            "dataset_card": SAP_DATASET_CARD_URL,
            "paper": SAP_PAPER_URL,
            "relbench_loader": RELBench_LOADER_URL,
            "scope": "Authentic ERP sales-order headers, items, customers, and addresses; one anonymized enterprise.",
            "license": "CC BY-NC-SA 4.0 (conservative dataset-card terms; non-commercial research/education only).",
            "license_metadata_note": (
                "The SAP dataset card states CC BY-NC-SA 4.0; the SAP samples README SPDX header and included "
                "license text identify CC BY-NC 4.0. This manifest conservatively records the more restrictive "
                "dataset-card terms. Confirm rights with SAP for any use outside non-commercial research/education."
            ),
            "labels": "No anomaly, fraud, or confirmed error labels are provided; no such labels are generated here.",
        },
        "tables": file_records,
        "relational_integrity": integrity,
        "total_rows_across_distinct_tables": sum(v["rows"] for v in file_records.values()),
        "time_bounds": {
            "salesdocumentitem.parquet": [
                file_records["salesdocumentitem.parquet"]["columns"]["CREATIONTIMESTAMP"]["min"],
                file_records["salesdocumentitem.parquet"]["columns"]["CREATIONTIMESTAMP"]["max"],
            ],
            "salesdocument.parquet": [
                file_records["salesdocument.parquet"]["columns"]["CREATIONTIMESTAMP"]["min"],
                file_records["salesdocument.parquet"]["columns"]["CREATIONTIMESTAMP"]["max"],
            ],
        },
        "notes": [
            "The RelBench archive has four source tables only; no flattened joined-table duplicate was included.",
            "The SAP paper reports 2,319,944 sales order items, while this pinned RelBench processed archive contains 2,319,540; all manifest counts refer to verified archive bytes.",
            "Integer zero and blank strings are preserved as source values; without a data dictionary they are not reinterpreted as missing.",
            "Integer IDs are anonymized identifiers; profile output omits identifier examples.",
        ],
    }
    # A content-derived identifier makes exact artifacts and metadata addressable.
    analysis_payload = json.dumps(analysis, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    analysis_id = hashlib.sha256(analysis_payload).hexdigest()
    manifest = {"analysis_id": analysis_id, **analysis}
    manifest_path = Path(manifest_path) if manifest_path else metadata_dir / "source_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["manifest_sha256"] = sha256_file(manifest_path)
    manifest_path.with_suffix(manifest_path.suffix + ".sha256").write_text(
        manifest["manifest_sha256"] + "  " + manifest_path.name + "\n", encoding="ascii"
    )
    return manifest


def ingest(cache_dir: Path, output_dir: Path) -> dict[str, Any]:
    archive_path = download_archive(cache_dir)
    return ingest_archive(archive_path, output_dir)


def obtain(root: Path) -> dict[str, Any]:
    """Ensure the pinned source is cached and return the root-relative source manifest."""
    root = Path(root).resolve()
    base = root / "outputs" / "salt_audit"
    archive_path = download_archive(base)
    return ingest_archive(
        archive_path,
        base / "tables",
        repo_root=root,
        manifest_path=base / "source_manifest.json",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=Path("outputs/salt_audit"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/salt_audit/tables"))
    args = parser.parse_args()
    archive = download_archive(args.cache_dir)
    manifest = ingest_archive(archive, args.output_dir)
    print(json.dumps({
        "analysis_id": manifest["analysis_id"],
        "total_rows_across_distinct_tables": manifest["total_rows_across_distinct_tables"],
        "time_bounds": manifest["time_bounds"],
        "manifest_sha256": manifest["manifest_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
