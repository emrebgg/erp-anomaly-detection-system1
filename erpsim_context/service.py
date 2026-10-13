"""Read-only evidence from verified, complete ERPsim evaluation artifacts."""
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import numpy as np
import pandas as pd
from erp_benchmark.pipeline import load_run
from labeled_erp.service import clean
from .integrity_v2 import verify


class DocumentNotFound(LookupError):
    pass


class ErpsimReview:
    def __init__(self, root):
        self.root = Path(root)
        self.output = self.root / "outputs/erpsim_context_v1_utf8"
        self.report = verify(self.root, self.output)
        self.truth = pd.read_parquet(self.output / "fraud_3_truth.parquet")
        self.truth["positive_scenarios"] = self.truth.positive_scenarios.map(list)
        self.predictions = pd.read_parquet(self.output / "fraud_3_predictions.parquet")
        self.features = pd.read_parquet(self.output / "fraud_3_features.parquet")
        self.source = load_run(self.root / "data/erpsim/raw", "fraud_3")[0]
        indices = [self.truth.index, self.predictions.index, self.features.index]
        if any(index.duplicated().any() or not index.equals(indices[0]) for index in indices):
            raise ValueError("ERPsim evidence document alignment differs")
        if set(self.source.document_id) != set(self.truth.index):
            raise ValueError("ERPsim evidence source document coverage differs")
        self.selected = self.report["selected_model"]
        self.joined = self.truth.copy()
        self.joined["score"] = self.predictions[self.selected + "_score"]
        self.joined["flag"] = self.predictions[self.selected + "_flag"].astype(bool)
        y, flag = self.joined.is_fraud, self.joined.flag
        self.joined["outcome"] = np.where(y, np.where(flag, "tp", "fn"), np.where(flag, "fp", "tn"))

    def assert_unchanged(self):
        current = verify(self.root, self.output)
        if current["analysis_id"] != self.report["analysis_id"]:
            raise ValueError("Cached ERPsim identity differs")

    def report_payload(self):
        self.assert_unchanged()
        return deepcopy(self.report)

    def inspect_model(self, model):
        name = self.selected if model == "selected" else model
        if name not in self.report["candidates"]:
            raise ValueError("Unknown frozen ERPsim model")
        return name

    def examples(self, outcome="fn", page=1, page_size=20, model="selected"):
        if outcome not in {"tp", "fp", "fn", "tn"} or page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Invalid ERPsim pagination/outcome")
        self.assert_unchanged()
        name = self.inspect_model(model)
        data = self.truth.copy()
        data["score"] = self.predictions[name + "_score"]
        data["flag"] = self.predictions[name + "_flag"].astype(bool)
        y, flag = data.is_fraud, data.flag
        data["outcome"] = np.where(y, np.where(flag, "tp", "fn"), np.where(flag, "fp", "tn"))
        data = data.loc[data.outcome.eq(outcome)].reset_index(names="document_id")
        data = data.sort_values(["score", "document_id"], ascending=[False, True], kind="stable")
        return clean({"analysis_id": self.report["analysis_id"], "model": name, "total": len(data), "page": page,
            "pages": max(1, (len(data) + page_size - 1) // page_size), "page_size": page_size,
            "items": data.iloc[(page - 1) * page_size:page * page_size].drop(columns="outcome").to_dict("records")})

    def evidence(self, document_id, model="selected"):
        self.assert_unchanged()
        if document_id not in self.joined.index:
            raise DocumentNotFound(document_id)
        row = self.joined.loc[document_id]
        name = self.inspect_model(model)
        source = self.source.loc[self.source.document_id.eq(document_id)].sort_values("source_row", kind="stable")
        scores = {name: {"score": self.predictions.loc[document_id, name + "_score"],
                         "threshold": self.report["thresholds"][name],
                         "flag": self.predictions.loc[document_id, name + "_flag"]}
                  for name in self.report["candidates"]}
        return clean({"analysis_id": self.report["analysis_id"], "document_id": document_id,
            "selected_model": name, "experiment_selected_model": self.selected,
            "score": self.predictions.loc[document_id, name + "_score"],
            "flag": self.predictions.loc[document_id, name + "_flag"],
            "threshold": self.report["thresholds"][name], "is_fraud": row.is_fraud,
            "positive_scenarios": list(row.positive_scenarios), "model_scores": scores,
            "feature_values": self.features.loc[document_id].to_dict(),
            "source_rows_total": len(source), "source_rows": source.head(100).to_dict("records"),
            "scope_note": self.report["scope_note"], "limitations": self.report["limitations"]})
