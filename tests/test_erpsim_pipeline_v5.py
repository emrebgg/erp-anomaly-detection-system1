import json

import pandas as pd
import pytest

from erpsim_context import pipeline_v5


def _scores(**overrides):
    base = {
        name: {"both_90_targets_met": False, "f1": 0.4, "average_precision": 0.3, "precision": 0.5}
        for name in pipeline_v5.CANDIDATES
    }
    base.update(overrides)
    return base


def test_select_requires_complete_fixed_candidate_set():
    results = _scores()
    del results[pipeline_v5.CANDIDATES[0]]
    with pytest.raises(ValueError, match="Every fixed v5 candidate"):
        pipeline_v5.select(results)
    results[pipeline_v5.CANDIDATES[0]] = {
        "both_90_targets_met": False, "f1": 0.4, "average_precision": 0.3, "precision": 0.5,
    }
    results["unregistered"] = dict(results[pipeline_v5.CANDIDATES[0]])
    with pytest.raises(ValueError, match="Every fixed v5 candidate"):
        pipeline_v5.select(results)


def test_select_orders_both90_then_f1_ap_precision_and_name():
    names = pipeline_v5.CANDIDATES
    results = _scores(
        **{
            names[0]: {"both_90_targets_met": False, "f1": 0.99, "average_precision": 0.99, "precision": 0.99},
            names[1]: {"both_90_targets_met": True, "f1": 0.1, "average_precision": 0.1, "precision": 0.1},
            names[2]: {"both_90_targets_met": True, "f1": 0.2, "average_precision": 0.1, "precision": 0.1},
            names[3]: {"both_90_targets_met": True, "f1": 0.2, "average_precision": 0.3, "precision": 0.1},
            names[4]: {"both_90_targets_met": True, "f1": 0.2, "average_precision": 0.3, "precision": 0.4},
        }
    )
    assert pipeline_v5.select(results) == names[4]

    # Exact metric ties are resolved by the candidate name (lexicographically greatest).
    tied = _scores()
    tied[names[0]] = {"both_90_targets_met": True, "f1": 0.5, "average_precision": 0.5, "precision": 0.5}
    tied[names[1]] = dict(tied[names[0]])
    assert pipeline_v5.select(tied) == max(names[:2])


class _FakeSourceContext:
    def __init__(self, *, columns=None, schema=None):
        self.columns = columns or ["src_vendor", "src_amount"]
        self.document_schema = schema or {"categorical": ["src_vendor"], "numeric": ["src_amount"]}

    def document_inputs(self, frame):
        return frame[self.columns]

    def schema(self):
        return {"document": self.document_schema}


def test_document_inputs_aligns_complete_ids_and_checks_frozen_schema():
    frame = pd.DataFrame({"src_vendor": ["A", "B"], "src_amount": [1.0, 2.0]}, index=["d2", "d1"])
    result = pipeline_v5.document_inputs(_FakeSourceContext(), frame, pd.Index(["d1", "d2"]))
    assert list(result.columns) == ["src_vendor", "src_amount"]
    assert list(result.index) == ["d1", "d2"]
    assert result.loc["d1", "src_vendor"] == "B"

    dropped = _FakeSourceContext()
    dropped.document_inputs = lambda _frame: frame.iloc[:1][dropped.columns]
    with pytest.raises(ValueError, match="cover every unique document"):
        pipeline_v5.document_inputs(dropped, frame, pd.Index(["d1", "d2"]))

    extra = _FakeSourceContext(columns=["src_vendor", "src_amount", "extra"])
    extra_frame = frame.assign(extra=0)
    with pytest.raises(ValueError, match="Frozen source document schema changed"):
        pipeline_v5.document_inputs(extra, extra_frame, pd.Index(["d1", "d2"]))

    changed = _FakeSourceContext(schema={"categorical": ["src_amount"], "numeric": ["src_vendor"]})
    with pytest.raises(ValueError, match="Frozen source document schema changed"):
        pipeline_v5.document_inputs(changed, frame, pd.Index(["d1", "d2"]))


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_parent_binding_flattens_and_registers_verified_parent_dependencies(tmp_path, monkeypatch):
    output = tmp_path / pipeline_v5.PARENT
    source_hashes = {"data/source.csv": "source-digest", "shared.py": "shared-digest"}
    code_hashes = {"model.py": "model-digest", "shared.py": "shared-digest"}
    _write_json(output / "freeze.json", {"source_sha256": source_hashes, "code_sha256": code_hashes})
    _write_json(output / "manifest.json", {"files": ["report.json", "freeze.json"]})
    _write_json(output / "manifest.sha256", {})
    monkeypatch.setattr(pipeline_v5, "verify", lambda _root, _output: {"version": "erpsim_source_v3", "analysis_id": "parent-id"})

    parents, sources = pipeline_v5.parent_binding(tmp_path)
    assert parents == {
        "v3": {"analysis_id": "parent-id", "output": pipeline_v5.PARENT,
               "dependencies_sha256": {**source_hashes, "model.py": "model-digest", "shared.py": "shared-digest"}}
    }
    assert sources == sorted(set([
        pipeline_v5.PARENT + "/report.json", pipeline_v5.PARENT + "/freeze.json",
        pipeline_v5.PARENT + "/manifest.json", pipeline_v5.PARENT + "/manifest.sha256",
        "data/source.csv", "shared.py", "model.py",
    ]))


def test_parent_binding_rejects_conflicting_source_and_code_hash(tmp_path, monkeypatch):
    output = tmp_path / pipeline_v5.PARENT
    _write_json(output / "freeze.json", {
        "source_sha256": {"same.py": "source-digest"},
        "code_sha256": {"same.py": "different-code-digest"},
    })
    _write_json(output / "manifest.json", {"files": []})
    monkeypatch.setattr(pipeline_v5, "verify", lambda _root, _output: {"version": "erpsim_source_v3", "analysis_id": "id"})
    with pytest.raises(ValueError, match="Parent dependency hashes disagree"):
        pipeline_v5.parent_binding(tmp_path)
