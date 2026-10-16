import json

import pytest

from sales_invoices import integrity_v3
from sales_invoices.ingest import sha256


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _v3_run(tmp_path, monkeypatch):
    root = tmp_path / "root"
    parent_output = root / "outputs" / "sales_invoices_v2"
    parent_output.mkdir(parents=True)
    (parent_output / "manifest.json").write_text('{"parent":"fixture"}', encoding="utf-8")
    parent = {
        "analysis_id": "parent-v2-id",
        "source": {"sha256": "source-fixture-hash"},
        "artifacts": {"model.joblib": "base-model-hash", "guardrails.joblib": "base-guardrails-hash",
                      "lines.parquet": "parent-lines-hash"},
    }
    monkeypatch.setattr(integrity_v3, "verify_parent", lambda root_arg, output_arg: parent)

    for relative, content in (("model.joblib", b"base model"),
                              ("guardrails.joblib", b"base guardrails"),
                              ("price_models.joblib", b"price models")):
        (parent_output / relative).write_bytes(content)
    parent["artifacts"]["model.joblib"] = sha256(parent_output / "model.joblib")
    parent["artifacts"]["guardrails.joblib"] = sha256(parent_output / "guardrails.joblib")

    output = root / "outputs" / "sales_invoices_v3"
    output.mkdir(parents=True)
    for relative in integrity_v3.REQUIRED:
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture artifact")
    for relative in ("model.joblib", "guardrails.joblib"):
        (output / relative).write_bytes((parent_output / relative).read_bytes())
    code = {}
    for index, relative in enumerate(integrity_v3.CODE):
        path = integrity_v3.inside(root, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"v3 fixture source {index}", encoding="utf-8")
        code[relative] = sha256(path)

    policy = {"conditional_price_threshold": 0.995, "primary_budget": 0.01}
    _write_json(output / "report.json", {
        "version": "v3", "parent_analysis_id": parent["analysis_id"],
        "evaluation_kind": "reused_sales_invoice_development_v3", "prior_test_seen": True,
        "independent_test": False, "real_precision": None, "real_recall": None, "policy": policy,
    })
    _write_json(output / "controlled_report.json", {
        "version": "v3", "target_definition": "injected_change_present", "prior_test_seen": True,
        "independent_test": False, "real_precision": None, "real_recall": None,
    })
    frozen = {
        "code": code, "policy": policy, "parent_analysis_id": parent["analysis_id"],
        "model.joblib_sha256": sha256(output / "model.joblib"),
        "guardrails.joblib_sha256": sha256(output / "guardrails.joblib"),
        "price_models.joblib_sha256": sha256(output / "price_models.joblib"),
        "prior_test_seen": True, "independent_test": False, "base_model_refitted": False,
        "price_models_fit_training_only": True, "thresholds_calibration_only": True,
        "model_selected_using_test": False, "primary_budget": 0.01, "primary_model": "supported_levels",
    }
    _write_json(output / "freeze.json", frozen)
    integrity_v3.register(root, output, parent_output, parent)
    return root, output, parent


def test_v3_integrity_fixture_registers_complete_parent_bound_run(tmp_path, monkeypatch):
    root, output, parent = _v3_run(tmp_path, monkeypatch)
    manifest = integrity_v3.verify_run(root, output)
    assert manifest["parent"]["analysis_id"] == parent["analysis_id"]
    assert set(integrity_v3.CODE) == set(manifest["code"])
    assert set(integrity_v3.REQUIRED).issubset(manifest["artifacts"])
    assert manifest["artifacts"]["model.joblib"] == parent["artifacts"]["model.joblib"]
    assert manifest["artifacts"]["guardrails.joblib"] == parent["artifacts"]["guardrails.joblib"]


@pytest.mark.parametrize("target", ["artifact", "code", "inherited_model"])
def test_v3_integrity_rejects_changed_binding(tmp_path, monkeypatch, target):
    root, output, _ = _v3_run(tmp_path, monkeypatch)
    if target == "artifact":
        path = output / "price_scores_supported_levels.parquet"
    elif target == "code":
        path = root / integrity_v3.CODE[0]
    else:
        path = output / "model.joblib"
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(ValueError):
        integrity_v3.verify_run(root, output)


@pytest.mark.parametrize("key,value", [
    ("prior_test_seen", False), ("independent_test", True), ("base_model_refitted", True),
    ("price_models_fit_training_only", False), ("thresholds_calibration_only", False),
    ("model_selected_using_test", True), ("primary_budget", 0.02),
    ("primary_model", "conditional_quantiles"),
])
def test_v3_integrity_rejects_changed_frozen_evaluation_scope(tmp_path, monkeypatch, key, value):
    root, output, _ = _v3_run(tmp_path, monkeypatch)
    frozen_path = output / "freeze.json"
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    frozen[key] = value
    _write_json(frozen_path, frozen)
    integrity_v3.register(root, output, root / "outputs" / "sales_invoices_v2", {
        "analysis_id": "parent-v2-id", "source": {"sha256": "source-fixture-hash"},
        "artifacts": {"model.joblib": sha256(output / "model.joblib"),
                      "guardrails.joblib": sha256(output / "guardrails.joblib")},
    })
    with pytest.raises(ValueError, match="evaluation scope"):
        integrity_v3.verify_run(root, output)
