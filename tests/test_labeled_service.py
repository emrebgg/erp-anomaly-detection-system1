import json
import os
import shutil
from pathlib import Path

import pandas as pd
import pytest

from anomaly_recognition.integrity import bind_files, sha256, write_json
from labeled_erp.integrity import finish, verify
from labeled_erp.service import LabeledReview


def _complete_bundle(root: Path, output: Path, version: str) -> dict:
    code = root / "labeled_erp" / "pipeline.py"
    source = root / "data" / "sap_ides" / "raw" / "source.csv"
    code.parent.mkdir(parents=True, exist_ok=True)
    source.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("stable source code\n", encoding="utf-8")
    source.write_text("stable publisher source\n", encoding="utf-8")
    output.mkdir(parents=True, exist_ok=True)
    (output / "model.bin").write_bytes(b"fixed model")
    (output / "accounting_predictions.parquet").write_bytes(b"fixed predictions")
    write_json(output / "plan.json", {"version": version})
    freeze = {
        "version": version,
        "code_sha256": bind_files(root, ["labeled_erp/pipeline.py"]),
        "source_sha256": bind_files(root, ["data/sap_ides/raw/source.csv"]),
        "model_sha256": {"model.bin": sha256(output / "model.bin")},
    }
    write_json(output / "freeze.json", freeze)
    return finish(
        root,
        output,
        {
            "version": version,
            "evaluation_kind": "external_publisher_labels_synthetic_sap",
            "real_company_precision": None,
            "real_company_recall": None,
        },
        ["model.bin", "accounting_predictions.parquet"],
    )


def _review(root: Path, output: Path) -> LabeledReview:
    review = LabeledReview.__new__(LabeledReview)
    review.root = root
    review.output = output
    review.report = verify(root, output)
    row_id = "accounting:row:0"
    review.evaluations = {
        "accounting": pd.DataFrame(
            [{"row_id": row_id, "template_id": 1, "label": True, "predicted": False,
              "score": 0.2, "outcome": "fn"}]
        ).set_index("row_id", drop=False),
        "changes": pd.DataFrame(
            [{"row_id": "changes:row:0", "template_id": 1, "label": False, "predicted": False,
              "score": 0.1, "outcome": "tn"}]
        ).set_index("row_id", drop=False),
    }
    review.frames = {
        "accounting": pd.DataFrame(
            [{"_row_id": row_id, "_process_label": 1, "BELNR": "doc-1"}]
        ).set_index("_row_id", drop=False),
        "changes": pd.DataFrame(
            [{"_row_id": "changes:row:0", "_process_label": 0, "CHANGENR": "change-1"}]
        ).set_index("_row_id", drop=False),
    }
    review.features = {
        "accounting": pd.DataFrame([{"safe_feature": 3.0}], index=[row_id]),
        "changes": pd.DataFrame([{"safe_feature": 1.0}], index=["changes:row:0"]),
    }
    review.models = {
        table: {"selected_model": "catboost_d4", "thresholds": {"catboost_d4": 0.5}}
        for table in ("accounting", "changes")
    }
    return review


def _call(review: LabeledReview, surface: str):
    if surface == "report":
        return review.report_payload()
    if surface == "examples":
        return review.examples("accounting", "fn")
    return review.evidence("accounting", "accounting:row:0")


@pytest.mark.parametrize("surface", ["report", "examples", "evidence"])
def test_same_size_prediction_rewrite_with_restored_mtime_is_rejected(tmp_path, surface):
    root = tmp_path / "workspace"
    output = root / "outputs" / "sap_ides_labeled_v1"
    _complete_bundle(root, output, "fixture-v1")
    review = _review(root, output)
    target = output / "accounting_predictions.parquet"
    before = target.stat()
    payload = target.read_bytes()
    target.write_bytes(bytes([payload[0] ^ 1]) + payload[1:])
    assert target.stat().st_size == before.st_size
    os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert target.stat().st_mtime_ns == before.st_mtime_ns

    with pytest.raises(ValueError):
        _call(review, surface)


@pytest.mark.parametrize("surface", ["report", "examples", "evidence"])
def test_valid_replacement_bundle_cannot_reuse_stale_service_identity(tmp_path, surface):
    root = tmp_path / "workspace"
    output = root / "outputs" / "sap_ides_labeled_v1"
    alternate = root / "outputs" / "alternate"
    first = _complete_bundle(root, output, "fixture-v1")
    review = _review(root, output)
    old_stats = {name: Path(name).stat() for name in _fingerprinted_paths(review)}
    second = _complete_bundle(root, alternate, "fixture-v2")
    assert first["analysis_id"] != second["analysis_id"]

    for source in alternate.iterdir():
        target = output / source.name
        shutil.copyfile(source, target)
        assert target.stat().st_size == old_stats[str(target)].st_size
        stat = old_stats[str(target)]
        os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns))

    # The replacement is internally valid under its new identity, so a stale
    # service must detect the identity change in addition to verifying hashes.
    assert verify(root, output)["analysis_id"] == second["analysis_id"]
    with pytest.raises(ValueError):
        _call(review, surface)


def _fingerprinted_paths(review: LabeledReview) -> list[str]:
    freeze = json.loads((review.output / "freeze.json").read_text(encoding="utf-8"))
    manifest = json.loads((review.output / "manifest.json").read_text(encoding="utf-8"))
    paths = [review.root / name for section in ("code_sha256", "source_sha256") for name in freeze[section]]
    paths.extend(review.output / name for name in manifest["files"])
    paths.extend([review.output / "manifest.json", review.output / "manifest.sha256"])
    return [str(path) for path in paths]


def test_evidence_keeps_publisher_truth_separate_from_model_features(tmp_path):
    root = tmp_path / "workspace"
    output = root / "outputs" / "sap_ides_labeled_v1"
    _complete_bundle(root, output, "fixture-v1")
    review = _review(root, output)

    evidence = review.evidence("accounting", "accounting:row:0")

    assert evidence["features"] == {"safe_feature": 3.0}
    assert evidence["truth"] == {
        "label": True,
        "label_name": "Fraud (2. Label)",
        "process_label": True,
    }
    assert "Fraud" not in evidence["features"]
    assert "_label" not in evidence["features"]


def test_examples_sort_and_paginate_when_row_id_is_also_index_name(tmp_path):
    root = tmp_path / "workspace"
    output = root / "outputs" / "sap_ides_labeled_v1"
    _complete_bundle(root, output, "fixture-v1")
    review = _review(root, output)
    result = review.examples("accounting", "fn", page=1, page_size=1)
    assert result["total"] == 1
    assert result["items"] == [{"row_id": "accounting:row:0", "template_id": 1,
                                "label": True, "predicted": False, "score": 0.2, "outcome": "fn"}]
    assert review.examples("accounting", "fn", page=2, page_size=1)["items"] == []
    assert review.examples("accounting", "fp")["total"] == 0
