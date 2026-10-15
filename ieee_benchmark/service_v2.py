"""Verified V2 development browsing, explicitly disclosing the reused period."""
from __future__ import annotations

from pathlib import Path

import joblib

from .integrity_v2 import verify as verify_bundle
from .models_v2 import ContextLearner, PARAMETERS
from .service import IeeeReview as BaseIeeeReview, IeeeRowNotFound


VERSION = "ieee_context_recall_v2"
DEFAULT_OUTPUT = "outputs/ieee_context_recall_v2"
EVALUATION_KIND = "reused_ieee_forward_time_development_v2"
SCOPE_NOTE = (
    "Bu IEEE dönemi v1 sonucunda daha önce görüldü. V2 bağlam geliştirme "
    "karşılaştırmasıdır; bağımsız kör test değildir. Gerçek Vesta e-ticaret "
    "ödemesi verisidir; ERP muhasebe veya Türk mevzuatı doğrulaması değildir. "
    "Skorlar kalibre edilmiş olasılık değildir."
)


def _development_scope(payload):
    """Keep the disclosure on standalone example/evidence responses too."""
    return {**payload, "scope_note": SCOPE_NOTE,
            "prior_test_seen": True, "independent_test": False}


class IeeeContextReview(BaseIeeeReview):
    """Reuse V1 artifact audits while binding V2 identity and model registry."""

    def __init__(self, root, output=None):
        target = output if output is not None else Path(root).resolve() / DEFAULT_OUTPUT
        super().__init__(root, target)

    def _verify_and_load(self):
        report = verify_bundle(self.root, self.output)
        protocol = report.get("protocol")
        if (report.get("version") != VERSION
                or report.get("evaluation_kind") != EVALUATION_KIND
                or report.get("erp_performance") is not None
                or report.get("legal_compliance") is not None
                or report.get("system2_used") is not False
                or not isinstance(protocol, dict)
                or protocol.get("prior_test_seen") is not True
                or protocol.get("independent_test") is not False):
            raise ValueError("IEEE V2 development identity or reused-test scope differs")
        if self._loaded:
            if self.report != report:
                raise ValueError("Cached IEEE V2 report differs from verified bundle")
            return
        # Same candidate names and score schema; all full-population audits
        # remain in the original reader without changing its globals.
        self._load_artifacts(report)

    def _model_for(self, name):
        if name in self._model_cache:
            return self._model_cache[name]
        if name not in PARAMETERS:
            raise ValueError("Unknown IEEE V2 fitted model")
        model = joblib.load(self.output / (name + ".joblib"))
        schema, summary = self.report["feature_schema"], self.report["split_summary"]
        if (not isinstance(model, ContextLearner) or model.name != name
                or model.columns != schema["columns"]
                or model.categorical != schema["categorical"]
                or model.training_rows != summary["rows"]["train"]
                or model.training_positives != summary["positives"]["train"]):
            raise ValueError("IEEE V2 fitted context model identity, population or schema differs")
        params = model.model.get_params()
        if any(params.get(key) != value for key, value in PARAMETERS[name]["params"].items()):
            raise ValueError("IEEE V2 fitted estimator parameters differ")
        self._model_cache[name] = model
        return model

    def report_payload(self):
        return _development_scope(super().report_payload())

    def examples(self, outcome="all", page=1, page_size=20, mode="balanced80", model="selected"):
        return _development_scope(super().examples(outcome, page, page_size, mode, model))

    def evidence(self, row_id, mode="balanced80", model="selected"):
        return _development_scope(super().evidence(row_id, mode, model))


# The API can use the same import name for both versioned readers.
IeeeReview = IeeeContextReview
