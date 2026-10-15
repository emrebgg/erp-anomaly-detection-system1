"""Document-only v5 evidence with reconstructed final model scores."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd

from erp_benchmark.pipeline import load_run
from .fusion_v4 import align
from .models_v5 import CANDIDATES, PARAMETERS, DocumentLearner


def load_review(review):
    if review.report["candidates"] != CANDIDATES or review.report["model_parameters"] != PARAMETERS:
        raise ValueError("V5 learner family differs from the fixed protocol")
    review.truth = pd.read_parquet(review.output / "fraud_3_truth.parquet")
    review.truth["positive_scenarios"] = review.truth.positive_scenarios.map(list)
    review.predictions = align(pd.read_parquet(review.output / "fraud_3_predictions.parquet"), review.truth.index)
    data = align(pd.read_parquet(review.output / "fraud_3_document_context_features.parquet"), review.truth.index)
    schema = review.report["document_schema"]
    if list(data.columns) != schema["categorical"] + schema["numeric"]:
        raise ValueError("V5 model input schema differs")
    review.features = {"document_context": data}
    review.models = {}
    review.source = load_run(review.root / "data/erpsim/raw", "fraud_3")[0]
    if (review.source.record_id.duplicated().any() or review.source.document_id.isna().any()
            or set(review.source.document_id) != set(review.truth.index)):
        raise ValueError("V5 source document coverage differs")
    for name in CANDIDATES:
        spec = review.report["learner_specs"].get(name)
        if spec != ["document", False, PARAMETERS[name]["engine"]]:
            raise ValueError("V5 document learner specification differs")
        model = joblib.load(review.output / f"final_{name}.joblib")
        if (not isinstance(model, DocumentLearner) or model.name != name
                or model.columns != list(data.columns) or model.categorical != schema["categorical"]
                or model.training_rows != review.report["development"]["documents"]
                or model.training_positives != review.report["development"]["positive_documents"]):
            raise ValueError("V5 fitted model identity/schema differs")
        fitted_parameters = model.model.get_params()
        if any(fitted_parameters.get(key) != value for key, value in PARAMETERS[name]["params"].items()):
            raise ValueError("V5 fitted estimator parameters differ")
        scores = model.scores(data)
        if not np.allclose(scores, review.predictions[name + "_score"], rtol=0, atol=1e-12):
            raise ValueError("V5 final model evidence does not reproduce")
        if not np.array_equal(scores >= review.report["thresholds"][name],
                              review.predictions[name + "_flag"].astype(bool)):
            raise ValueError("V5 evidence flags differ from frozen thresholds")
        review.models[name] = model
    review.selected = review.report["selected_model"]
    if review.selected not in CANDIDATES:
        raise ValueError("V5 selected candidate is missing")
    review._validate_evaluation()
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"].astype(bool)
    review._set_outcomes(review.joined)


def evidence(review, document_id, name):
    from .attributions_v5 import explain
    payload = review._evidence_v2(document_id, name)
    document = review.features["document_context"].loc[[document_id]]
    payload["model_attribution"] = explain(review.models[name], document, payload["score"])
    return payload
