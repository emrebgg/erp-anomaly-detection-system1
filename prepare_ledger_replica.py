"""Reproduce the publisher's synthetic ledger with a pre-frozen new seed.

This is a same-generator random replication, not a new-company or real-world
blind evaluation. The publisher notebook is hash-pinned and only its vetted
generation cells are executed. Label-like markings are written to a separate
sidecar so the feature CSV can be used without exposing outcomes.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "outputs" / "ledger_replica"
NOTEBOOK_NAME = "synthetic_data_4203.ipynb"
NOTEBOOK_URL = (
    "https://zenodo.org/api/records/22014653/files/"
    "synthetic_data_4203.ipynb/content"
)
ZENODO_RECORD_URL = "https://zenodo.org/records/22014653"
PAPER_DOI_URL = "https://doi.org/10.1016/j.dib.2026.113257"
LICENSE = "CC BY 4.0"
SEED = 20261010
ID_NAMESPACE = "replica20261010:"
EXPECTED_NOTEBOOK_SHA256 = "d7dd44f2faa6e04a0c58ec8a518a812af8a4e6fc8f9c9e6dc1202987826b127c"
EXPECTED_NOTEBOOK_MD5 = "d81de981c725f9d6bed5a535e7ad3509"

# These cells were manually inspected in the published notebook. They define
# the generator, generate the ledger, inject its published synthetic markings,
# and add the publisher's rule-population flags. Exploratory, plotting,
# clipboard, analysis, and verification cells are deliberately excluded.
EXECUTED_CELLS = (
    1, 3, 5, 7, 9, 11, 13, 14, 15, 16, 18, 20, 22, 24, 27, 29, 30, 34,
    40, 43, 45, 47, 49, 50, 54, 55, 61, 64, 65, 67, 68, 76, 81, 82, 83,
)

IDENTITY_COLUMNS = ("posting_id",)
LABEL_COLUMNS = (
    "label", "marking", "promptly", "weekend", "nwh", "top_n", "high_cash",
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical_json_hash(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256_bytes(encoded.encode("utf-8"))


def _download_pinned_notebook(path: Path) -> None:
    request = urllib.request.Request(
        NOTEBOOK_URL,
        headers={"User-Agent": "ledger-replica-preparation/1.0"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read()
    if sha256_bytes(content) != EXPECTED_NOTEBOOK_SHA256:
        raise ValueError("Downloaded publisher notebook did not match the pinned SHA-256")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def load_pinned_notebook(path: Path) -> tuple[dict[str, Any], bytes]:
    if not path.exists():
        _download_pinned_notebook(path)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_NOTEBOOK_SHA256:
        raise ValueError("Publisher notebook SHA-256 differs from the reviewed source")
    if hashlib.md5(raw).hexdigest() != EXPECTED_NOTEBOOK_MD5:
        raise ValueError("Publisher notebook MD5 differs from the Zenodo record checksum")
    notebook = json.loads(raw.decode("utf-8"))
    return notebook, raw


def vetted_cell_sources(notebook: dict[str, Any], seed: int = SEED) -> list[tuple[int, str]]:
    cells = notebook.get("cells", [])
    if any(index >= len(cells) for index in EXECUTED_CELLS):
        raise ValueError("Pinned notebook is missing a vetted generation cell")
    result: list[tuple[int, str]] = []
    for index in EXECUTED_CELLS:
        cell = cells[index]
        if cell.get("cell_type") != "code":
            raise ValueError(f"Expected code cell at notebook index {index}")
        source = "".join(cell.get("source", []))
        if index == 1:
            source, replacements = re.subn(r"(?m)^SEED\s*=\s*42\s*$", f"SEED = {seed}", source)
            if replacements != 1:
                raise ValueError("Could not uniquely replace the publisher's seed declaration")
        result.append((index, source))
    return result


def split_features_and_labels(frame):
    """Return raw input columns and outcome/marking columns with shared IDs."""
    missing = set(IDENTITY_COLUMNS + LABEL_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Generator output is missing expected label columns: {sorted(missing)}")
    labels = frame.loc[:, [*IDENTITY_COLUMNS, *LABEL_COLUMNS]].copy()
    features = frame.drop(columns=list(LABEL_COLUMNS)).copy()
    leaked = set(LABEL_COLUMNS) & set(features.columns)
    if leaked:
        raise AssertionError(f"Label fields leaked into features: {sorted(leaked)}")
    if len(features) != len(labels) or not features["posting_id"].equals(labels["posting_id"]):
        raise AssertionError("Feature and label rows are not aligned by posting_id")
    return features, labels


def namespace_posting_ids(frame, prefix: str = ID_NAMESPACE):
    """Isolate generated IDs and links from the seed-42 ledger history."""
    if not prefix or not prefix.endswith(":"):
        raise ValueError("ID namespace must be a nonempty prefix ending in ':'")
    result = frame.copy()

    def namespaced(value):
        if pd.isna(value):
            return value
        value = str(value).strip()
        if value in {"", "0", "nan", "NaN", "None", "<NA>"}:
            return "0" if value == "0" else value
        return value if value.startswith(prefix) else prefix + value

    import pandas as pd

    result["posting_id"] = result["posting_id"].map(namespaced)
    if "ref_id" in result.columns:
        result["ref_id"] = result["ref_id"].map(namespaced)
    return result


def _freeze_record(notebook_bytes: bytes, cells: list[tuple[int, str]], seed: int) -> dict[str, Any]:
    code_material = "\n\n".join(f"# notebook cell {i}\n{source}" for i, source in cells)
    runner_sha256 = sha256_bytes(Path(__file__).read_bytes())
    config = {
        "seed": seed,
        "years": [2023, 2024],
        "publisher_notebook": NOTEBOOK_NAME,
        "executed_cells": list(EXECUTED_CELLS),
        "feature_identity_columns": list(IDENTITY_COLUMNS),
        "label_columns": list(LABEL_COLUMNS),
        "id_namespace": f"replica{seed}:",
        "history_policy": "isolated generated ledger; all posting_id and nonzero ref_id values use the replica namespace",
        "feature_csv": f"journal_entries_{seed}_features.csv",
        "label_csv": f"journal_entries_{seed}_labels.csv",
        "separator": ";",
    }
    return {
        "status": "frozen_before_generation",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "same-generator seed replication for robustness; not a company-transfer or real-blind claim",
        "freeze_scope": "data protocol, generator code, seed, and output schema only; final model and threshold must be frozen separately before using this replica for evaluation",
        "seed": seed,
        "source": {
            "title": "DIB General Ledger Data",
            "record_url": ZENODO_RECORD_URL,
            "doi": "10.5281/zenodo.22014653",
            "article_doi_url": PAPER_DOI_URL,
            "license": LICENSE,
            "attribution": "Gronewald, Jan; Stephan, Sebastian; Rombach, Alexander; Fettke, Peter. DIB General Ledger Data. Zenodo, 2026. CC BY 4.0.",
            "notebook_file": NOTEBOOK_NAME,
            "notebook_sha256": sha256_bytes(notebook_bytes),
            "notebook_md5_record_checksum": EXPECTED_NOTEBOOK_MD5,
        },
        "generator": {
            "executed_notebook_cells": list(EXECUTED_CELLS),
            "executed_cell_count": len(cells),
            "review": "Whitelisted production cells only; no network, shell, subprocess, notebook magic, plotting, clipboard, PCA, or exploratory metric cells are executed.",
            "code_sha256": sha256_bytes(code_material.encode("utf-8")),
            "runner_script_sha256": runner_sha256,
        },
        "configuration": config,
        "configuration_sha256": canonical_json_hash(config),
        "environment": {
            "python": sys.version.split()[0],
            "packages": {
                name: importlib.metadata.version(name)
                for name in ("numpy", "pandas", "scipy")
            },
        },
    }


def freeze_replica_protocol(
    notebook_path: Path | None = None,
    output_dir: Path | None = None,
    seed: int = SEED,
) -> dict[str, Any]:
    """Persist the reviewed data protocol without executing the generator."""
    if not 0 <= seed < 2**32 or seed == 42:
        raise ValueError('Replication requires a valid seed distinct from training seed 42')
    output_dir = output_dir or (OUT_DIR if seed == SEED else ROOT / 'outputs' / f'ledger_replica_{seed}')
    notebook_path = notebook_path or (output_dir / NOTEBOOK_NAME)
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook, notebook_bytes = load_pinned_notebook(notebook_path)
    cells = vetted_cell_sources(notebook, seed)
    freeze = _freeze_record(notebook_bytes, cells, seed)
    (output_dir / "replica_manifest.json").write_text(
        json.dumps(freeze, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return freeze


def prepare_replica(notebook_path: Path | None = None, output_dir: Path | None = None, seed: int = SEED) -> dict[str, Any]:
    if not 0 <= seed < 2**32 or seed == 42:
        raise ValueError('Replication requires a valid seed distinct from training seed 42')
    output_dir = output_dir or (OUT_DIR if seed == SEED else ROOT / 'outputs' / f'ledger_replica_{seed}')
    notebook_path = notebook_path or (output_dir / NOTEBOOK_NAME)
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook, notebook_bytes = load_pinned_notebook(notebook_path)
    cells = vetted_cell_sources(notebook, seed)
    freeze = _freeze_record(notebook_bytes, cells, seed)
    manifest_path = output_dir / "replica_manifest.json"
    # Persist the protocol/code/config freeze before executing the generator.
    manifest_path.write_text(json.dumps(freeze, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    namespace: dict[str, Any] = {"__name__": "__ledger_replica__"}
    prior_cwd = Path.cwd()
    try:
        os.chdir(output_dir)
        for index, source in cells:
            exec(compile(source, f"{NOTEBOOK_NAME}:cell-{index}", "exec"), namespace, namespace)
    finally:
        os.chdir(prior_cwd)

    raw = namespace_posting_ids(namespace["journal_entries2"],prefix=f'replica{seed}:')
    features, labels = split_features_and_labels(raw)
    feature_path = output_dir / f"journal_entries_{seed}_features.csv"
    label_path = output_dir / f"journal_entries_{seed}_labels.csv"
    features.to_csv(feature_path, sep=";", index=False)
    labels.to_csv(label_path, sep=";", index=False)

    # Counts are structural only; outcome values and prediction metrics are not read.
    result = dict(freeze)
    result["status"] = "generated"
    result["outputs"] = {
        "features": {
            "path": str(feature_path.relative_to(ROOT)),
            "sha256": sha256_bytes(feature_path.read_bytes()),
            "rows": int(len(features)),
            "documents": int(features["posting_id"].nunique()),
            "columns": int(len(features.columns)),
        },
        "labels": {
            "path": str(label_path.relative_to(ROOT)),
            "sha256": sha256_bytes(label_path.read_bytes()),
            "rows": int(len(labels)),
            "columns": int(len(labels.columns)),
        },
    }
    result["checks"] = {
        "feature_label_rows_aligned": True,
        "label_columns_absent_from_features": True,
        "outcome_performance_metrics_computed": False,
    }
    manifest_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, default=None, help="Reviewed publisher notebook; fetched from Zenodo if missing")
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--freeze-only", action="store_true", help="Record source/code/seed/schema hashes without generating data")
    args = parser.parse_args()
    manifest = (
        freeze_replica_protocol(args.notebook, args.output_dir, args.seed)
        if args.freeze_only else prepare_replica(args.notebook, args.output_dir, args.seed)
    )
    print(json.dumps({"status": manifest["status"], "seed": manifest["seed"], "outputs": manifest.get("outputs")}, indent=2))


if __name__ == "__main__":
    main()
