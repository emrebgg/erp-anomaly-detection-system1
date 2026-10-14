"""Synthetic review/evidence checks for ERPsim fusion v4."""

from types import SimpleNamespace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from erpsim_context import fusion_service_v4 as service
from erpsim_context import fusion_v4 as fusion


DOCS = pd.Index(["fraud_3:synthetic:1", "fraud_3:synthetic:2"], name="document_id")


def _components():
    return pd.DataFrame({
        fusion.MEMBERS[0]: [0.15, 0.25],
        fusion.MEMBERS[1]: [0.80, 0.35],
        fusion.MEMBERS[2]: [0.25, 0.80],
        fusion.MEMBERS[3]: [0.80, 0.45],
        fusion.MEMBERS[4]: [0.55, 0.15],
    }, index=DOCS)


class _ParentReview:
    def __init__(self, version, components, mismatch=False):
        self.version = version
        self.report = {"analysis_id": ("a" if version == "v2" else "b") * 64}
        self.source = pd.DataFrame({
            "document_id": [DOCS[0], DOCS[0], DOCS[1]],
            "source_row": [1, 2, 1],
            "record_id": [f"{version}-r1", f"{version}-r2", f"{version}-r3"],
            "Label": ["SyntheticScenario", "NonFraud", "NonFraud"],
        })
        self.predictions = pd.DataFrame(index=DOCS)
        for member in fusion.MEMBERS:
            member_version, model = member.split("::", 1)
            if member_version == version:
                self.predictions[model + "_score"] = components[member]
        if mismatch and version == "v2":
            self.report["analysis_id"] = "x" * 64
        self.component_lookup = components

    def evidence(self, document_id, model):
        member = next(key for key in fusion.MEMBERS if key.endswith("::" + model))
        score = float(self.component_lookup.loc[document_id, member])
        is_row = model.startswith("row_")
        record_ids = ([f"{self.version}-r1"] if is_row else [])
        return {
            "score": score,
            "analysis_id": self.report["analysis_id"],
            "threshold": 0.37,
            "flag": score >= 0.37,
            "model_input_unit": "source_row" if is_row else "document",
            "pooling_rule": "max" if is_row else "document",
            "focus_record_id": record_ids[0] if record_ids else None,
            "contributing_record_ids": record_ids,
            "feature_values": {"native_signal": score * 10},
        }

    _evidence_v2 = evidence


class _Review:
    def __init__(self, root, output, report):
        self.root, self.output, self.report = root, output, report

    def _validate_evaluation(self):
        assert self.truth.index.equals(self.predictions.index)

    def _set_outcomes(self, joined):
        self.joined["outcome"] = np.where(joined.is_fraud, "tp", "tn")


def _setup(monkeypatch, tmp_path, *, altered_component=False, identity_mismatch=False):
    components = _components()
    rules = fusion.FusionRules()
    candidate_scores = rules.transform(components)
    thresholds = {name: 0.5 for name in fusion.CANDIDATES}
    predictions = pd.DataFrame(index=DOCS)
    for name in fusion.CANDIDATES:
        predictions[name + "_score"] = candidate_scores[name]
        predictions[name + "_flag"] = candidate_scores[name] >= thresholds[name]
    truth = pd.DataFrame({
        "is_fraud": [True, False],
        "source_rows": [2, 1],
        "positive_source_rows": [1, 0],
        "positive_scenarios": [["SyntheticScenario"], []],
    }, index=DOCS)
    report = {
        "analysis_id": "c" * 64,
        "parent_analyses": {
            "v2": {"analysis_id": "a" * 64, "output": fusion.PARENTS["v2"]},
            "v3": {"analysis_id": "b" * 64, "output": fusion.PARENTS["v3"]},
        },
        "fusion_specs": fusion.SPECS,
        "candidates": fusion.CANDIDATES,
        "thresholds": thresholds,
        "selected_model": "four_max",
        "scope_note": "Synthetic review fixture.",
        "limitations": ["Synthetic fixture only."],
    }
    output = tmp_path / "synthetic-fusion"
    review = _Review(tmp_path, output, report)
    parent_reviews = {
        version: _ParentReview(version, components, mismatch=identity_mismatch)
        for version in fusion.PARENTS
    }
    component_file = components.copy()
    if altered_component:
        component_file.iloc[0, 0] += 0.01

    files = {
        "fraud_3_truth.parquet": truth,
        "fraud_3_predictions.parquet": predictions,
        "fraud_3_components.parquet": component_file,
    }
    monkeypatch.setattr(service.pd, "read_parquet", lambda path: files[Path(path).name])
    monkeypatch.setattr(service.joblib, "load", lambda _path: rules)
    import erpsim_context.service as parent_service
    monkeypatch.setattr(parent_service, "ErpsimReview",
                        lambda _root, version: parent_reviews[version])
    service.load_review(review)
    return review, components, predictions


def test_load_review_checks_parent_identities_component_matrix_all_scores_and_inclusive_flags(monkeypatch, tmp_path):
    review, components, predictions = _setup(monkeypatch, tmp_path)
    assert review.parent_reviews["v2"].report["analysis_id"] == review.report["parent_analyses"]["v2"]["analysis_id"]
    assert review.parent_reviews["v3"].report["analysis_id"] == review.report["parent_analyses"]["v3"]["analysis_id"]
    pd.testing.assert_frame_equal(review.components, components)
    pd.testing.assert_frame_equal(review.predictions, predictions)
    assert list(review.predictions.columns) == [
        col for name in fusion.CANDIDATES for col in (name + "_score", name + "_flag")]
    for name in fusion.CANDIDATES:
        expected = review.components[fusion.SPECS[name]["members"]].to_numpy()
        expected = expected.mean(axis=1) if fusion.SPECS[name]["operation"] == "mean" else expected.max(axis=1)
        np.testing.assert_array_equal(review.predictions[name + "_score"], expected)
        np.testing.assert_array_equal(review.predictions[name + "_flag"], expected >= review.report["thresholds"][name])


@pytest.mark.parametrize("altered_component,identity_mismatch", [(True, False), (False, True)])
def test_load_review_rejects_altered_components_or_parent_identity(monkeypatch, tmp_path,
                                                                  altered_component, identity_mismatch):
    with pytest.raises(ValueError, match="parent identity|component evidence"):
        _setup(monkeypatch, tmp_path, altered_component=altered_component,
               identity_mismatch=identity_mismatch)


def test_max_evidence_marks_only_winning_members_and_copies_native_parent_details(monkeypatch, tmp_path):
    review, components, _predictions = _setup(monkeypatch, tmp_path)
    details = service.evidence(review, DOCS[0], "row_pair_max")
    assert details["score"] == pytest.approx(0.8)
    assert details["threshold"] == 0.5
    assert details["flag"] is True
    component_evidence = {item["key"]: item for item in details["component_evidence"]}
    active_keys = {key for key, item in component_evidence.items() if item["active_in_fusion"]}
    assert active_keys == {fusion.MEMBERS[1], fusion.MEMBERS[3]}
    assert details["contributing_record_ids"] == ["v2-r1", "v3-r1"]
    active = component_evidence[fusion.MEMBERS[1]]
    assert active["score"] == components.loc[DOCS[0], fusion.MEMBERS[1]]
    assert active["parent_threshold"] == 0.37
    assert active["focus_record_id"] == "v2-r1"
    assert active["feature_values"] == {"native_signal": 8.0}
    assert active["parent_analysis_id"] == "a" * 64


def test_mean_evidence_keeps_every_member_active_and_contributing_row_ids(monkeypatch, tmp_path):
    review, _components_frame, _predictions = _setup(monkeypatch, tmp_path)
    details = service.evidence(review, DOCS[0], "row_pair_mean")
    assert all(item["active_in_fusion"] for item in details["component_evidence"])
    assert details["contributing_record_ids"] == ["v2-r1", "v3-r1"]
    assert details["pooling_rule"] == "mean"
    assert details["model_input_unit"] == "ensemble"
    assert details["focus_record_id"] is None
