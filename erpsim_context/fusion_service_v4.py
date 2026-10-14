"""Verified fusion evidence tied to each parent's own model inputs."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd

from labeled_erp.service import clean
from .fusion_v4 import PARENTS, SPECS, FusionRules, align, component_frame


def load_review(review):
    from .service import ErpsimReview
    review.parent_reviews = {version: ErpsimReview(review.root, version) for version in PARENTS}
    for version, parent in review.parent_reviews.items():
        info = review.report["parent_analyses"][version]
        if parent.report["analysis_id"] != info["analysis_id"] or info["output"] != PARENTS[version]:
            raise ValueError("Fusion evidence parent identity differs")
    review.truth = pd.read_parquet(review.output / "fraud_3_truth.parquet")
    review.truth["positive_scenarios"] = review.truth.positive_scenarios.map(list)
    review.predictions = align(pd.read_parquet(review.output / "fraud_3_predictions.parquet"), review.truth.index)
    review.components = align(pd.read_parquet(review.output / "fraud_3_components.parquet"), review.truth.index)
    review.source = review.parent_reviews["v2"].source
    expected = component_frame({version: parent.predictions for version, parent in review.parent_reviews.items()},
                               review.truth.index, suffix="_score")
    if not np.allclose(review.components.to_numpy(), expected.to_numpy(), rtol=0, atol=1e-12):
        raise ValueError("Fusion component evidence differs from parent predictions")
    rules = joblib.load(review.output / "fusion_spec.joblib")
    if not isinstance(rules, FusionRules) or rules.specs != review.report["fusion_specs"] or rules.specs != SPECS:
        raise ValueError("Fusion configuration differs from the fixed protocol")
    scores = rules.transform(review.components)
    if list(scores.columns) != review.report["candidates"]:
        raise ValueError("Fusion candidate set differs from the report")
    for name in scores:
        if not np.allclose(scores[name], review.predictions[name + "_score"], rtol=0, atol=1e-12):
            raise ValueError("Fusion evidence score does not reproduce")
        if not np.array_equal(scores[name] >= review.report["thresholds"][name],
                              review.predictions[name + "_flag"].astype(bool)):
            raise ValueError("Fusion evidence flag differs from the frozen threshold")
    review.selected = review.report["selected_model"]
    if review.selected not in review.report["candidates"]:
        raise ValueError("Fusion selected candidate is missing")
    review._validate_evaluation()
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"].astype(bool)
    review._set_outcomes(review.joined)


def evidence(review, document_id, name):
    row = review.truth.loc[document_id]
    spec = review.report["fusion_specs"][name]
    components = []
    fused_score = float(review.predictions.loc[document_id, name + "_score"])
    for key in spec["members"]:
        version, model = key.split("::", 1)
        parent = review.parent_reviews[version]
        # The caller has verified the v4 bundle, whose source hashes cover all
        # parent artifacts, source files and code. Avoid hashing that same
        # lineage again for every member; use the already validated matrices.
        item = parent._evidence_v2(document_id, model)
        if not np.isclose(item["score"], review.components.loc[document_id, key], rtol=0, atol=1e-12):
            raise ValueError("Fusion focus evidence component score differs")
        components.append({"key": key, "version": version, "model": model, "score": item["score"],
            "parent_analysis_id": item["analysis_id"], "parent_threshold": item["threshold"], "parent_flag": item["flag"],
            "model_input_unit": item["model_input_unit"], "pooling_rule": item["pooling_rule"],
            "focus_record_id": item["focus_record_id"], "contributing_record_ids": item["contributing_record_ids"],
            "feature_values": item["feature_values"],
            "active_in_fusion": spec["operation"] == "mean" or bool(np.isclose(item["score"], fused_score, rtol=0, atol=1e-12))})
    source = review.source.loc[review.source.document_id.eq(document_id)].sort_values("source_row", kind="stable")
    model_scores = {candidate: {"score": review.predictions.loc[document_id, candidate + "_score"],
        "threshold": review.report["thresholds"][candidate], "flag": review.predictions.loc[document_id, candidate + "_flag"]}
        for candidate in review.report["candidates"]}
    return clean({"analysis_id": review.report["analysis_id"], "document_id": document_id,
        "selected_model": name, "experiment_selected_model": review.selected,
        "score": review.predictions.loc[document_id, name + "_score"],
        "threshold": review.report["thresholds"][name], "flag": review.predictions.loc[document_id, name + "_flag"],
        "is_fraud": row.is_fraud, "positive_scenarios": list(row.positive_scenarios), "model_scores": model_scores,
        "model_input_unit": "ensemble", "pooling_rule": spec["operation"], "focus_record_id": None,
        "contributing_record_ids": list(dict.fromkeys(record for item in components if item["active_in_fusion"]
                                                     for record in item["contributing_record_ids"])),
        "feature_values": {"operation": spec["operation"], "member_count": len(components),
                           **{item["key"] + "_score": item["score"] for item in components}},
        "component_evidence": components, "source_rows_total": len(source),
        "source_rows": source.head(100).to_dict("records"),
        "scope_note": review.report["scope_note"], "limitations": review.report["limitations"]})
