"""Read-only labelled evaluation views; truth is never an inference feature."""
from __future__ import annotations
from copy import deepcopy
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from .ingest import load_table
from .features import feature_frame
from .integrity import verify


class LabeledRowNotFound(LookupError):
    pass


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k,v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


class LabeledReview:
    def __init__(self, root: Path, version="v1"):
        if version not in {"v1", "v2"}:
            raise ValueError("Unknown labelled SAP model version")
        self.root = Path(root)
        self.version = version
        self.output = self.root / "outputs" / ("sap_ides_labeled_v1" if version == "v1" else "sap_ides_context_v2")
        self.report = verify(self.root, self.output)
        self.frames, self.features, self.models, self.evaluations = {}, {}, {}, {}
        for table in ("accounting", "changes"):
            frame = load_table(self.root, table)
            frame = frame[frame._template_id.le(22)].copy()
            self.frames[table] = frame.set_index("_row_id", drop=False)
            prefix = table if version == "v1" else table + "_primary"
            self.models[table] = joblib.load(self.output / (prefix + "_models.joblib"))
            if version == "v2":
                from .features_v2 import feature_frame as context_frame
                bundle = self.models[table]
                feature_version = bundle["model_feature_versions"][bundle["selected_model"]]
                features = context_frame(frame, table, feature_version)
            else:
                features = feature_frame(frame, table)
            features.index = frame._row_id.to_numpy()
            self.features[table] = features
            predictions = pd.read_parquet(self.output / (prefix + "_predictions.parquet"))
            truth = pd.read_parquet(self.output / (prefix + "_truth.parquet"))
            if predictions.row_id.duplicated().any() or truth.row_id.duplicated().any():
                raise ValueError("Labelled study duplicate evaluation row")
            selected = self.models[table]["selected_model"]
            joined = truth.merge(predictions, on="row_id", validate="one_to_one")
            if len(joined) != len(truth) or len(joined) != len(predictions):
                raise ValueError("Labelled prediction/truth alignment differs")
            joined["score"] = joined[selected + "_score"]
            joined["predicted"] = joined[selected + "_predicted"].astype(bool)
            joined["label"] = joined.label.astype(bool)
            joined["outcome"] = np.where(joined.label, np.where(joined.predicted, "tp", "fn"),
                                         np.where(joined.predicted, "fp", "tn"))
            self.evaluations[table] = joined.set_index("row_id", drop=False)
    def assert_unchanged(self):
        if hasattr(self, "active_selector") and active_selector(self.root) != self.active_selector:
            raise ValueError("Active labelled model changed; restart the server")
        current = verify(self.root, self.output)
        if current["analysis_id"] != self.report["analysis_id"]:
            raise ValueError("Labelled study differs from the cached analysis")

    def report_payload(self):
        self.assert_unchanged()
        return {**deepcopy(self.report), "active_version": getattr(self, "version", "v1")}

    def examples(self, table="changes", outcome="all", page=1, page_size=20):
        if table not in self.evaluations or outcome not in {"all", "tp", "fp", "fn", "tn"}:
            raise ValueError("Invalid labelled table/outcome")
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Invalid labelled pagination")
        self.assert_unchanged()
        data = self.evaluations[table]
        if outcome != "all":
            data = data[data.outcome.eq(outcome)]
        data = data.reset_index(drop=True).sort_values(["score", "row_id"], ascending=[False, True], kind="stable")
        rows = data.iloc[(page-1)*page_size:page*page_size]
        return clean({"analysis_id": self.report["analysis_id"], "table": table, "total": len(data), "page": page,
                      "page_size": page_size, "items": rows[["row_id", "template_id", "label", "predicted", "score", "outcome"]].to_dict("records")})

    def evidence(self, table, row_id):
        self.assert_unchanged()
        if table not in self.evaluations or row_id not in self.evaluations[table].index:
            raise LabeledRowNotFound(row_id)
        row = self.evaluations[table].loc[row_id]
        bundle = self.models[table]
        raw = self.frames[table].loc[row_id].to_dict()
        features = self.features[table].loc[row_id].to_dict()
        self.assert_unchanged()
        return clean({"analysis_id": self.report["analysis_id"], "table": table, "row_id": row_id,
                      "raw_record": {k: v for k,v in raw.items() if not k.startswith("_")}, "features": features,
                      "prediction": {"model": bundle["selected_model"], "score": row.score,
                                     "threshold": bundle["thresholds"][bundle["selected_model"]], "predicted": row.predicted},
                      "truth": {"label": row.label, "label_name": "Fraud (2. Label)", "process_label": bool(raw["_process_label"])},
                      "scope": "Publisher-labelled simulated tuple; separate evaluation view, not real-company fraud verification"})


def active_selector(root):
    path = Path(root) / "outputs/sap_ides_active.json"
    if not path.exists():
        return {"version": "v1", "analysis_id": None}
    selector = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(selector, dict) or set(selector) != {"version", "analysis_id"}
            or selector["version"] not in {"v1", "v2"}
            or not isinstance(selector["analysis_id"], str) or len(selector["analysis_id"]) != 64
            or any(char not in "0123456789abcdef" for char in selector["analysis_id"])):
        raise ValueError("Invalid active labelled SAP selector")
    return selector


def active_review(root):
    selector = active_selector(root)
    service = (LabeledReview(root) if selector["version"] == "v1"
               else LabeledReview(root, version="v2"))
    if selector["analysis_id"] is not None and service.report["analysis_id"] != selector["analysis_id"]:
        raise ValueError("Active SAP version does not match its frozen analysis identity")
    service.active_selector = selector
    return service
