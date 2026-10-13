import json

import pytest

from anomaly_recognition.integrity import sha256
from labeled_erp import diagnostic_service
from labeled_erp.diagnostics import _hash_json


@pytest.fixture
def bound_diagnostics(tmp_path, monkeypatch):
    root = tmp_path
    parent_output = root / "outputs" / "sap_ides_labeled_v1"
    parent_output.mkdir(parents=True)
    (parent_output / "freeze.json").write_text("{}", encoding="utf-8")
    source_dir = root / "labeled_erp"
    source_dir.mkdir()
    code_path = source_dir / "diagnostics.py"
    code_path.write_text("frozen diagnostics code\n", encoding="utf-8")
    diagnostics_dir = root / "outputs" / "sap_ides_labeled_v1_diagnostics"
    diagnostics_dir.mkdir()
    report_path = diagnostics_dir / "report.json"

    parent = {
        "analysis_id": "parent-v1",
        "tables": [{
            "table": "accounting",
            "selected_model": "model-a",
            "model_metrics": {"model-a": {"records": 10, "fp": 2, "fn": 3}},
        }],
    }
    input_hashes = {"source.csv": "source-hash"}
    monkeypatch.setattr(diagnostic_service, "verify", lambda _root, _output: {"analysis_id": "parent-v1"})
    monkeypatch.setattr(diagnostic_service, "_input_hashes", lambda *_args: input_hashes)

    def write_report(**overrides):
        report = {
            "parent_analysis_id": "parent-v1",
            "diagnostics_code_sha256": sha256(code_path),
            "input_sha256": input_hashes,
            "tables": [{
                "table": "accounting",
                "selected_model": "model-a",
                "test_rows": 10,
                "false_positive_rows": 2,
                "false_negative_rows": 3,
            }],
            **overrides,
        }
        report["analysis_id"] = _hash_json(report)
        report_path.write_text(json.dumps(report), encoding="utf-8")
        return report_path

    write_report()
    return root, parent_output, parent, report_path, write_report, code_path


def test_read_diagnostics_accepts_intact_bound_report(bound_diagnostics):
    root, parent_output, parent, report_path, *_ = bound_diagnostics

    report = diagnostic_service.read_diagnostics(root, parent_output, parent)

    assert report["parent_analysis_id"] == parent["analysis_id"]
    assert report["tables"][0]["test_rows"] == 10


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("content", "identity"),
        ("parent", "another study"),
        ("code", "code changed"),
        ("input", "inputs changed"),
        ("count", "confusion counts"),
    ],
)
def test_read_diagnostics_rejects_tampered_binding(bound_diagnostics, tamper, message):
    root, parent_output, parent, report_path, write_report, code_path = bound_diagnostics
    if tamper == "content":
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["tables"][0]["test_rows"] = 11
        report_path.write_text(json.dumps(report), encoding="utf-8")
    elif tamper == "parent":
        write_report(parent_analysis_id="different-parent")
    elif tamper == "code":
        write_report(diagnostics_code_sha256="different-code-hash")
    elif tamper == "input":
        write_report(input_sha256={"source.csv": "different-source-hash"})
    else:
        write_report(tables=[{
            "table": "accounting",
            "selected_model": "model-a",
            "test_rows": 9,
            "false_positive_rows": 2,
            "false_negative_rows": 3,
        }])

    with pytest.raises(ValueError, match=message):
        diagnostic_service.read_diagnostics(root, parent_output, parent)


def test_read_diagnostics_rejects_current_parent_identity_change(bound_diagnostics, monkeypatch):
    root, parent_output, parent, *_ = bound_diagnostics
    monkeypatch.setattr(diagnostic_service, "verify", lambda *_args: {"analysis_id": "new-parent"})

    with pytest.raises(ValueError, match="cached study"):
        diagnostic_service.read_diagnostics(root, parent_output, parent)
