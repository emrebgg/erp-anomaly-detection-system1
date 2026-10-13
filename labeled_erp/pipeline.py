"""Train/validation-only selection on publisher labels; whole-template holdout."""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.preprocessing import OneHotEncoder
from anomaly_recognition.integrity import bind_files, sha256, write_json
from .features import feature_frame, feature_schema
from .ingest import obtain, load_table
from .integrity import finish, verify

SPLIT = {"train_templates": [1, 2, 3, 6, 7, 10, 12, 13, 15, 17, 19, 20],
         "validation_templates": [4, 8, 11, 16, 21], "test_templates": [5, 9, 14, 18, 22]}
SEED = 20261013
TABLES = ("accounting", "changes")
VERSION = "sap_ides_labeled_p2p_v1"


def validate_split(split=SPLIT):
    parts = [set(split[name]) for name in ("train_templates", "validation_templates", "test_templates")]
    if any(parts[i] & parts[j] for i in range(3) for j in range(i)) or set.union(*parts) != set(range(1, 23)):
        raise ValueError("Whole-template P2P split must be disjoint and cover 1..22")


def threshold_from_validation(labels, scores):
    labels, scores = np.asarray(labels, dtype=int), np.asarray(scores, dtype=float)
    if not np.isfinite(scores).all() or set(labels) != {0, 1}:
        raise ValueError("Validation needs both classes and finite scores")
    p, r, thresholds = precision_recall_curve(labels, scores)
    p, r = p[:-1], r[:-1]
    f1 = 2*p*r/np.maximum(p+r, np.finfo(float).tiny)
    eligible = (p >= .9) & (r >= .9) & (r*labels.sum() >= 10-1e-8)
    pool = np.flatnonzero(eligible) if eligible.any() else np.arange(len(thresholds))
    # Fixed tie policy: F1, precision, recall, then larger threshold.
    ix = int(pool[np.lexsort((thresholds[pool], r[pool], p[pool], f1[pool]))[-1]])
    return float(thresholds[ix]), {"target_met": bool(eligible.any()), "precision": float(p[ix]),
                                  "recall": float(r[ix]), "f1": float(f1[ix]),
                                  "strategy": "P/R >= .9 and >=10 validation TP if achievable, otherwise validation max F1"}


def metrics(labels, scores, threshold):
    labels, scores = np.asarray(labels, dtype=bool), np.asarray(scores, dtype=float)
    if not np.isfinite(scores).all():
        raise ValueError("Nonfinite labelled-study scores")
    predicted = scores >= threshold
    tp, fp = int((labels & predicted).sum()), int((~labels & predicted).sum())
    fn, tn = int((labels & ~predicted).sum()), int((~labels & ~predicted).sum())
    return {"records": len(labels), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp/(tp+fp) if tp+fp else None, "recall": tp/(tp+fn) if tp+fn else None,
            "f1": 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            "average_precision": float(average_precision_score(labels, scores)) if labels.any() else None,
            "threshold": threshold}


def run(root: Path, output: Path):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete labelled study; use a new output/version")
    validate_split()
    source = obtain(root)
    frames = {table: load_table(root, table) for table in TABLES}
    p2p_codes = set(frames["accounting"].loc[frames["accounting"]._template_id.le(22), "TCODE"])
    if not p2p_codes or not p2p_codes.issubset({"FBZ2", "MIGO_GR", "MIRO"}):
        raise ValueError("Inferred P2P template scope differs from pinned accounting transaction codes")
    code_names = ["labeled_erp/ingest.py", "labeled_erp/features.py", "labeled_erp/pipeline.py", "labeled_erp/integrity.py",
                  "anomaly_recognition/integrity.py"]
    source_names = ["data/sap_ides/raw/01_BKPF_BSEG_Data_Set.zip", "data/sap_ides/raw/02_CDHDR-CDPOS_Data_Set.zip",
                    "data/sap_ides/raw/LICENSE.txt", "data/sap_ides/raw/README.md"]
    plan = {"version": VERSION, "seed": SEED, "split": SPLIT, "label": "Fraud (2. Label)",
            "unit": "source tuple row", "dataset": source, "evaluation_kind": "external_publisher_labels_synthetic_sap",
            "scope_definition": "Original template IDs 1..22 inferred as P2P from accounting TCODE FBZ2/MIGO_GR/MIRO",
            "selection": "Validation average precision selects model; equal AP selects lexicographically greatest name; validation-only threshold selection",
            "models": {"catboost_d4": {"depth": 4, "iterations": 250}, "catboost_d6": {"depth": 6, "iterations": 250},
                       "isolation_forest": {"n_estimators": 200, "max_samples": 512, "fit": "labelled normal TRAIN tuples only"}},
            "real_company_precision": None, "real_company_recall": None,
            "code_sha256": bind_files(root, code_names), "source_sha256": bind_files(root, source_names)}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "plan.json", plan)
    staged = output.parent / (output.name + "_model_staging")
    staged.mkdir(parents=True, exist_ok=True)
    trained, table_summaries = {}, {}
    for table, all_rows in frames.items():
        frame = all_rows[all_rows._template_id.le(22)].copy()
        schema = feature_schema(table)
        features = feature_frame(frame, table)
        if not features.index.equals(frame.index) or set(features) != set(schema["categorical"] + schema["numeric"]):
            raise ValueError("Feature schema or row alignment differs")
        partitions = {name: frame._template_id.isin(SPLIT[name + "_templates"]) for name in ("train", "validation", "test")}
        train, val = features.loc[partitions["train"]], features.loc[partitions["validation"]]
        ytrain, yval = frame.loc[partitions["train"], "_label"], frame.loc[partitions["validation"], "_label"]
        models, thresholds, selections, validation_ap = {}, {}, {}, {}
        print(f"{table}: TRAIN {len(train):,}; VALIDATION {len(val):,}; labels never features", flush=True)
        for name, depth in (("catboost_d4", 4), ("catboost_d6", 6)):
            model = CatBoostClassifier(iterations=250, depth=depth, learning_rate=.05, l2_leaf_reg=5,
                                       auto_class_weights="Balanced", loss_function="Logloss", random_seed=SEED,
                                       thread_count=2, verbose=False, allow_writing_files=False)
            model.fit(train, ytrain.astype(int), cat_features=schema["categorical"])
            scores = model.predict_proba(val)[:, 1]
            thresholds[name], selections[name] = threshold_from_validation(yval, scores)
            validation_ap[name] = float(average_precision_score(yval, scores))
            models[name] = model
        preprocessing = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32), schema["categorical"]),
            ("num", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), schema["numeric"])])
        normal_train = train.loc[~ytrain.astype(bool)]
        preprocessing.fit(normal_train)
        iso = IsolationForest(n_estimators=200, max_samples=512, random_state=SEED, n_jobs=2)
        iso.fit(preprocessing.transform(normal_train))
        scores = -iso.score_samples(preprocessing.transform(val))
        thresholds["isolation_forest"], selections["isolation_forest"] = threshold_from_validation(yval, scores)
        validation_ap["isolation_forest"] = float(average_precision_score(yval, scores))
        models["isolation_forest"] = iso
        selected = max(sorted(models), key=lambda name: validation_ap[name])
        bundle = {"models": models, "preprocessor": preprocessing, "selected_model": selected,
                  "thresholds": thresholds, "schema": schema, "table": table}
        model_path = staged / (table + "_models.joblib")
        joblib.dump(bundle, model_path)
        trained[table] = frame, features, partitions, bundle, model_path
        table_summaries[table] = {"table": table, "source_rows": len(all_rows), "scope_rows": len(frame),
                                  "selected_model": selected, "features": schema, "validation_ap": validation_ap,
                                  "threshold_selection": selections,
                                  "partitions": {name: {"rows": int(mask.sum()), "positives": int(frame.loc[mask, "_label"].sum()),
                                                        "templates": sorted(frame.loc[mask, "_template_id"].unique().tolist())}
                                                 for name, mask in partitions.items()}}
    # A second freeze binds actual selected thresholds/model bytes before TEST scores/outcomes.
    freeze = {**plan, "thresholds": {table: entry[3]["thresholds"] for table, entry in trained.items()},
              "selected_models": {table: entry[3]["selected_model"] for table, entry in trained.items()},
              "model_sha256": {table + "_models.joblib": sha256(entry[4]) for table, entry in trained.items()}}
    write_json(output / "freeze.json", freeze)
    if bind_files(root, code_names) != plan["code_sha256"] or bind_files(root, source_names) != plan["source_sha256"]:
        raise ValueError("Study input changed before TEST")
    all_files, results = [], []
    for table, (frame, features, partitions, bundle, model_path) in trained.items():
        shutil.copyfile(model_path, output / model_path.name)
        test_features = features.loc[partitions["test"]]
        pred = pd.DataFrame({"row_id": frame.loc[partitions["test"], "_row_id"].to_numpy()})
        for name, model in bundle["models"].items():
            scores = (-model.score_samples(bundle["preprocessor"].transform(test_features)) if name == "isolation_forest"
                      else model.predict_proba(test_features)[:, 1])
            pred[name + "_score"] = scores
            pred[name + "_predicted"] = scores >= bundle["thresholds"][name]
        pred.to_parquet(output / (table + "_predictions.parquet"), index=False)
        # TEST truth is joined only after predictions are persisted separately.
        truth = frame.loc[partitions["test"], ["_row_id", "_template_id", "_label", "_process_label"]].copy()
        truth = truth.rename(columns={"_row_id": "row_id", "_template_id": "template_id", "_label": "label", "_process_label": "process_label"})
        truth.to_parquet(output / (table + "_truth.parquet"), index=False)
        y = truth.label.to_numpy(dtype=bool)
        train_hashes = set(pd.util.hash_pandas_object(features.loc[partitions["train"]], index=False))
        seen = pd.util.hash_pandas_object(test_features, index=False).isin(train_hashes).to_numpy()
        selected = bundle["selected_model"]
        metrics_by_model = {name: metrics(y, pred[name + "_score"], bundle["thresholds"][name]) for name in bundle["models"]}
        by_template = []
        for template in sorted(truth.template_id.unique()):
            mask = truth.template_id.eq(template).to_numpy()
            by_template.append({"template_id": int(template), "rows": int(mask.sum()), "positives": int(y[mask].sum()),
                                "detected": int((y[mask] & pred.loc[mask, selected + "_predicted"].to_numpy(dtype=bool)).sum()),
                                "missed": int((y[mask] & ~pred.loc[mask, selected + "_predicted"].to_numpy(dtype=bool)).sum())})
        summary = {**table_summaries[table], "test_rows": len(truth), "test_positives": int(y.sum()), "model_metrics": metrics_by_model,
                   "per_template": by_template,
                   "feature_overlap": {"seen_test_rows": int(seen.sum()), "seen_test_positive_rows": int((seen & y).sum()),
                                       "novel_metrics": metrics(y[~seen], pred.loc[~seen, selected + "_score"], bundle["thresholds"][selected])}}
        results.append(summary)
        all_files += [model_path.name, table + "_predictions.parquet", table + "_truth.parquet"]
        print(table, "selected by VALIDATION:", selected, "TEST:", metrics_by_model[selected], flush=True)
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_synthetic_sap", "dataset": source,
              "label_scope": "Publisher tuple-level Fraud (2. Label); not real-company verified fraud", "evaluation_unit": "source tuple row",
              "split": SPLIT, "tables": results, "real_company_precision": None, "real_company_recall": None,
              "limitations": ["SAP IDES synthetic multiplied scenarios, not actual business fraud.",
                              "Copies of each whole source template stay together; only five templates are in TEST.",
                              "Other variants of a fraud family can exist in TRAIN; this is not entirely unseen-family evaluation.",
                              "Identical legitimate or anomalous feature vectors can cross templates; overlap/novel-only metrics are reported.",
                              "Accounting and change rows are separate units; no unreliable cross-table case join is invented.",
                              "Context features use complete source process/document records; retrospective, not online prediction.",
                              "Row confidence intervals are withheld because copies/rows are not independent cases.",
                              "These separately trained models are not evaluated as transfer to BPI2019/SALT or Turkish law."]}
    return finish(root, output, report, all_files)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.root, args.output or args.root / "outputs/sap_ides_labeled_v1")
    print(report["analysis_id"])


if __name__ == "__main__":
    main()
