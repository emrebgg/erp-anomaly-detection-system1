import hashlib
import json

import pytest

from anomaly_recognition.integrity import begin_bundle, bind_files, finish_bundle, json_bytes, verify_bundle, write_json


def bundle(tmp_path):
    (tmp_path / "rules.py").write_text("VERSION=1\n")
    (tmp_path / "source.csv").write_text("id\n0\n")
    output = tmp_path / "outputs" / "recognition"
    plan = {"version": "unit-v1", "code_sha256": bind_files(tmp_path, ["rules.py"]),
            "source_sha256": bind_files(tmp_path, ["source.csv"])}
    assert begin_bundle(tmp_path, output, plan) is None
    report = {"version": "unit-v1", "evaluation_kind": "controlled_record_interventions", "real_precision": None, "real_recall": None}
    write_json(output / "examples.json", [])
    finished = finish_bundle(tmp_path, output, report, ["examples.json"])
    return output, plan, finished


def test_completed_reentry_preserves_all_file_bytes(tmp_path):
    output, plan, report = bundle(tmp_path)
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    assert begin_bundle(tmp_path, output, plan) == report
    assert {path.name: path.read_bytes() for path in output.iterdir()} == before


@pytest.mark.parametrize("filename", ["source.csv", "rules.py", "outputs/recognition/examples.json"])
def test_input_or_output_change_stops_serving(tmp_path, filename):
    output, _, _ = bundle(tmp_path)
    path = tmp_path / filename
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="changed"):
        verify_bundle(tmp_path, output)


def test_partial_bundle_and_changed_plan_cannot_be_overwritten(tmp_path):
    output, plan, _ = bundle(tmp_path)
    with pytest.raises(ValueError, match="plan differs"):
        begin_bundle(tmp_path, output, {**plan, "seed": 2})
    partial = tmp_path / "partial"
    partial.mkdir()
    (partial / "freeze.json").write_text("{}")
    with pytest.raises(ValueError, match="Incomplete"):
        begin_bundle(tmp_path, partial, plan)


def test_report_cannot_turn_controlled_metrics_into_real_metrics(tmp_path):
    output, _, _ = bundle(tmp_path)
    report = json.loads((output / "report.json").read_text())
    report["real_precision"] = 1.0
    write_json(output / "report.json", report)
    # Even with a regenerated untrusted manifest, provenance invariants are checked.
    manifest = json.loads((output / "manifest.json").read_text())
    manifest["files"].update(bind_files(output, ["report.json"]))
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(hashlib.sha256(json_bytes(manifest)).hexdigest())
    with pytest.raises(ValueError, match="unsupported real accuracy"):
        verify_bundle(tmp_path, output)
