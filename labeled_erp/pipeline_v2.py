"""Context models and whole-template development cross-validation for SAP IDES.

The previous test has been examined. These are development results, never a new
blind test. Each outer fold still selects models/thresholds on its validation
templates only and keeps every clone of each template in a single partition.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import OneHotEncoder
from anomaly_recognition.integrity import bind_files, sha256, write_json
from .features_v2 import feature_frame, feature_schema
from .ingest import obtain, load_table
from .integrity import finish, verify
from .pipeline import SPLIT, metrics, threshold_from_validation, validate_split
from .diagnostics import summarize_table

SEED = 20261013
VERSION = "sap_ides_context_v2"
TABLES = ("accounting", "changes")
FOLDS = [[1, 6, 10, 15, 19], [2, 7, 11, 16, 20], [3, 8, 13, 17],
         [4, 9, 18, 21], [5, 12, 14, 22]]
MODEL_SPECS = {
    "base_catboost": {"kind": "catboost", "features": "base", "depth": 4, "iterations": 350},
    "context_catboost_d4": {"kind": "catboost", "features": "context", "depth": 4, "iterations": 350},
    "context_catboost_d6": {"kind": "catboost", "features": "context", "depth": 6, "iterations": 350},
    "context_lightgbm": {"kind": "lightgbm", "features": "context", "num_leaves": 15, "n_estimators": 350},
    "context_extra_trees": {"kind": "extra_trees", "features": "context", "max_depth": 10, "n_estimators": 200},
}
ENSEMBLE = "context_mean_score"
CODE = ["labeled_erp/ingest.py", "labeled_erp/features.py", "labeled_erp/pipeline.py",
        "labeled_erp/integrity.py", "labeled_erp/diagnostics.py", "anomaly_recognition/integrity.py",
        "labeled_erp/account_features_v2.py", "labeled_erp/change_features_v2.py",
        "labeled_erp/features_v2.py", "labeled_erp/pipeline_v2.py"]
SOURCE = ["data/sap_ides/raw/01_BKPF_BSEG_Data_Set.zip", "data/sap_ides/raw/02_CDHDR-CDPOS_Data_Set.zip",
          "data/sap_ides/raw/LICENSE.txt", "data/sap_ides/raw/README.md",
          "outputs/sap_ides_labeled_v1/manifest.json", "outputs/sap_ides_labeled_v1/manifest.sha256",
          "outputs/sap_ides_labeled_v1/freeze.json", "outputs/sap_ides_labeled_v1/report.json"]


def study_splits():
    flat = [template for fold in FOLDS for template in fold]
    if len(flat) != len(set(flat)) or set(flat) != set(range(1, 23)):
        raise ValueError("Development folds must cover each P2P template exactly once")
    result = {"primary": SPLIT}
    for i, test in enumerate(FOLDS):
        validation = FOLDS[(i + 1) % len(FOLDS)]
        result[f"fold_{i}"] = {"test_templates": test, "validation_templates": validation,
                               "train_templates": sorted(set(flat) - set(test) - set(validation))}
    for split in result.values():
        validate_split(split)
    return result


def select_model(selections, validation_ap):
    # Entirely validation based: target support, F1, AP, precision, name.
    return max(sorted(selections), key=lambda name: (
        selections[name]["target_met"], selections[name]["f1"], validation_ap[name],
        selections[name]["precision"], name))


def pooled_metrics(predictions):
    y, predicted = predictions.label.astype(bool), predictions.predicted.astype(bool)
    tp, fp = int((y & predicted).sum()), int((~y & predicted).sum())
    fn, tn = int((y & ~predicted).sum()), int((~y & ~predicted).sum())
    return {"records": len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            "average_precision": None,
            "note": "Pooled decisions use fold-specific models/thresholds; no pooled AP or common threshold is claimed."}


def score_bundle(bundle, feature_sets):
    scores = {}
    matrix = None
    for name, model in bundle["models"].items():
        data = feature_sets[bundle["model_feature_versions"][name]]
        if bundle["model_kinds"][name] == "catboost":
            scores[name] = model.predict_proba(data)[:, 1]
        else:
            if matrix is None:
                matrix = bundle["preprocessor"].transform(feature_sets["context"])
            matrix_input = (pd.DataFrame(matrix, columns=model.feature_name_)
                            if bundle["model_kinds"][name] == "lightgbm" else matrix)
            scores[name] = model.predict_proba(matrix_input)[:, 1]
    scores[ENSEMBLE] = np.mean([scores[name] for name in bundle["ensemble_members"]], axis=0)
    return scores


def fit_bundle(features, frame, split, table):
    train_mask = frame._template_id.isin(split["train_templates"])
    val_mask = frame._template_id.isin(split["validation_templates"])
    ytrain, yval = frame.loc[train_mask, "_label"].astype(int), frame.loc[val_mask, "_label"].astype(int)
    if set(ytrain) != {0, 1} or set(yval) != {0, 1}:
        raise ValueError("Every training/validation partition must contain both classes")
    schema = feature_schema(table, "context")
    preprocess = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32), schema["categorical"]),
        ("num", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), schema["numeric"])])
    train_matrix = preprocess.fit_transform(features["context"].loc[train_mask])
    bundle = {"models": {}, "model_kinds": {}, "model_feature_versions": {}, "preprocessor": preprocess,
              "feature_schemas": {version: feature_schema(table, version) for version in ("base", "context")},
              "ensemble_members": [name for name in MODEL_SPECS if name.startswith("context_")],
              "table": table, "feature_version": "versioned_context"}
    for name, spec in MODEL_SPECS.items():
        if spec["kind"] == "catboost":
            model = CatBoostClassifier(iterations=spec["iterations"], depth=spec["depth"], learning_rate=.05,
                l2_leaf_reg=5, auto_class_weights="Balanced", random_seed=SEED, thread_count=2,
                loss_function="Logloss", verbose=False, allow_writing_files=False)
            model.fit(features[spec["features"]].loc[train_mask], ytrain,
                      cat_features=feature_schema(table, spec["features"])["categorical"])
        elif spec["kind"] == "lightgbm":
            model = LGBMClassifier(n_estimators=spec["n_estimators"], num_leaves=spec["num_leaves"],
                learning_rate=.05, min_child_samples=20, reg_lambda=5, class_weight="balanced",
                random_state=SEED, n_jobs=2, deterministic=True, force_col_wise=True, verbosity=-1)
            model.fit(train_matrix, ytrain)
        else:
            model = ExtraTreesClassifier(n_estimators=spec["n_estimators"], max_depth=spec["max_depth"],
                min_samples_leaf=10, class_weight="balanced", random_state=SEED, n_jobs=2)
            model.fit(train_matrix, ytrain)
        bundle["models"][name] = model
        bundle["model_kinds"][name], bundle["model_feature_versions"][name] = spec["kind"], spec["features"]
    bundle["model_feature_versions"][ENSEMBLE] = "context"
    val_scores = score_bundle(bundle, {version: data.loc[val_mask] for version, data in features.items()})
    thresholds, selections, validation_ap = {}, {}, {}
    for name, scores in val_scores.items():
        thresholds[name], selections[name] = threshold_from_validation(yval, scores)
        validation_ap[name] = float(average_precision_score(yval, scores))
    bundle["thresholds"], bundle["selected_model"] = thresholds, select_model(selections, validation_ap)
    return bundle, {"validation_ap": validation_ap, "threshold_selection": selections,
                    "selected_model": bundle["selected_model"], "partitions": {
        part: {"rows": int(frame._template_id.isin(split[part + "_templates"]).sum()),
               "positives": int(frame.loc[frame._template_id.isin(split[part + "_templates"]), "_label"].sum()),
               "templates": split[part + "_templates"]} for part in ("train", "validation", "test")}}


def run(root: Path, output: Path):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete context study; choose a new version/output")
    parent_output = root / "outputs/sap_ides_labeled_v1"
    parent = verify(root, parent_output)
    dataset = obtain(root)
    splits = study_splits()
    plan = {"version": VERSION, "seed": SEED, "dataset": dataset, "splits": splits, "models": MODEL_SPECS,
            "ensemble": {"name": ENSEMBLE, "members": [n for n in MODEL_SPECS if n.startswith("context_")],
                         "weights": "equal mean of uncalibrated scores"},
            "selection": "Validation target support, then validation F1, AP, precision and lexical model name",
            "label": "Fraud (2. Label)", "evaluation_kind": "external_publisher_labels_synthetic_sap",
            "study_status": "development_after_previous_test_seen", "evaluation_unit": "source tuple row",
            "parent_analysis_id": parent["analysis_id"],
            "parent_files": bind_files(root, ["outputs/sap_ides_labeled_v1/manifest.json", "outputs/sap_ides_labeled_v1/report.json"]),
            "code_sha256": bind_files(root, CODE), "source_sha256": bind_files(root, SOURCE),
            "real_company_precision": None, "real_company_recall": None}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "plan.json", plan)
    frames, feature_sets, jobs, summaries = {}, {}, {}, {}
    for table in TABLES:
        full = load_table(root, table)
        frame = full[full._template_id.le(22)].copy()
        frames[table] = frame
        feature_sets[table] = {version: feature_frame(frame, table, version) for version in ("base", "context")}
        for version, data in feature_sets[table].items():
            schema = feature_schema(table, version)
            if (not data.index.equals(frame.index) or not data.columns.is_unique
                    or list(data) != schema["categorical"] + schema["numeric"]
                    or np.isinf(data[schema["numeric"]].to_numpy(dtype=float)).any()):
                raise ValueError("Invalid versioned feature schema/alignment/finite values")
        for study, split in splits.items():
            key = f"{table}_{study}"
            print(f"FIT {key}: context {len(feature_sets[table]['context'].columns)} features; validation-only selection", flush=True)
            bundle, summary = fit_bundle(feature_sets[table], frame, split, table)
            joblib.dump(bundle, output / (key + "_models.joblib"))
            jobs[key], summaries[key] = bundle, summary
    freeze = {**plan, "model_sha256": bind_files(output, [key + "_models.joblib" for key in jobs]),
              "thresholds": {key: bundle["thresholds"] for key, bundle in jobs.items()},
              "selected_models": {key: bundle["selected_model"] for key, bundle in jobs.items()}}
    write_json(output / "freeze.json", freeze)
    if bind_files(root, CODE) != plan["code_sha256"] or bind_files(root, SOURCE) != plan["source_sha256"]:
        raise ValueError("Context study inputs changed before TEST scoring")
    tables, files = [], [key + "_models.joblib" for key in jobs]
    for table, frame in frames.items():
        study_results, oof_parts = {}, []
        for study, split in splits.items():
            key, bundle = f"{table}_{study}", jobs[f"{table}_{study}"]
            test = frame._template_id.isin(split["test_templates"])
            scores = score_bundle(bundle, {v: x.loc[test] for v, x in feature_sets[table].items()})
            predicted = pd.DataFrame({"row_id": frame.loc[test, "_row_id"].to_numpy()})
            for name, values in scores.items():
                predicted[name + "_score"], predicted[name + "_predicted"] = values, values >= bundle["thresholds"][name]
            predicted.to_parquet(output / (key + "_predictions.parquet"), index=False)
            truth = frame.loc[test, ["_row_id", "_template_id", "_label", "_process_label"]].rename(
                columns={"_row_id": "row_id", "_template_id": "template_id", "_label": "label", "_process_label": "process_label"})
            truth.to_parquet(output / (key + "_truth.parquet"), index=False)
            all_metrics = {name: metrics(truth.label, values, bundle["thresholds"][name]) for name, values in scores.items()}
            selected = bundle["selected_model"]
            per_template = []
            for template in truth.template_id.unique():
                mask = truth.template_id.eq(template).to_numpy()
                y, p = truth.loc[mask, "label"].to_numpy(dtype=bool), predicted.loc[mask, selected + "_predicted"].to_numpy(dtype=bool)
                per_template.append({"template_id": int(template), "rows": len(y), "positives": int(y.sum()),
                                     "detected": int((y & p).sum()), "missed": int((y & ~p).sum())})
            selected_features = feature_sets[table][bundle["model_feature_versions"][selected]]
            train_hash = set(pd.util.hash_pandas_object(selected_features.loc[frame._template_id.isin(split["train_templates"])], index=False))
            seen = pd.util.hash_pandas_object(selected_features.loc[test], index=False).isin(train_hash).to_numpy()
            result = {**summaries[key], "model_metrics": all_metrics, "test_rows": len(truth), "test_positives": int(truth.label.sum()),
                      "features": feature_schema(table, bundle["model_feature_versions"][selected]),
                      "per_template": per_template,
                      "feature_overlap": {"seen_test_rows": int(seen.sum()), "seen_test_positive_rows": int((seen & truth.label.to_numpy(dtype=bool)).sum()),
                        "novel_metrics": metrics(truth.label.to_numpy()[~seen], scores[selected][~seen], bundle["thresholds"][selected])}}
            study_results[study] = result
            if study != "primary":
                oof_parts.append(pd.DataFrame({"row_id": truth.row_id.to_numpy(), "template_id": truth.template_id.to_numpy(),
                    "label": truth.label.to_numpy(), "predicted": predicted[selected + "_predicted"], "fold": study,
                    "selected_model": selected, "score": scores[selected], "threshold": bundle["thresholds"][selected]}))
            else:
                diagnostic_features = selected_features.copy()
                diagnostic_features.index = frame._row_id.to_numpy()
                diagnostic = summarize_table(table, predicted, truth, diagnostic_features,
                    frame.set_index("_row_id", drop=False), selected, top_groups=5)
                result["post_test_diagnostics"] = diagnostic
            files += [key + "_predictions.parquet", key + "_truth.parquet"]
            print(f"SCORE {key}: {selected} {all_metrics[selected]}", flush=True)
        oof = pd.concat(oof_parts, ignore_index=True)
        if oof.row_id.duplicated().any() or set(oof.row_id) != set(frame._row_id):
            raise ValueError("Grouped development predictions must cover each scoped row exactly once")
        oof.to_parquet(output / (table + "_grouped_oof.parquet"), index=False)
        files.append(table + "_grouped_oof.parquet")
        baseline = next(t for t in parent["tables"] if t["table"] == table)
        tables.append({**study_results["primary"], "table": table, "source_rows": len(load_table(root, table)), "scope_rows": len(frame),
            "baseline_primary": {"analysis_id": parent["analysis_id"], "selected_model": baseline["selected_model"],
                "metrics": baseline["model_metrics"][baseline["selected_model"]]},
            "grouped_development": {"pooled_metrics": pooled_metrics(oof), "folds": [
                {"fold": name, **result} for name, result in study_results.items() if name != "primary"],
                "mean_fold_f1": float(np.mean([r["model_metrics"][r["selected_model"]]["f1"] for s, r in study_results.items() if s != "primary"]))}})
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_synthetic_sap", "dataset": dataset,
        "study_status": plan["study_status"], "parent_analysis_id": parent["analysis_id"], "split": SPLIT, "splits": splits,
        "label_scope": "Publisher simulated tuple labels; development after previous TEST seen; not real-company verified fraud",
        "evaluation_unit": "source tuple row", "tables": tables,
        "real_company_precision": None, "real_company_recall": None,
        "limitations": ["Previously examined source/test; development comparison, not fresh blind evaluation.",
            "Only22 P2P source templates and correlated clones; grouped CV does not create new independent scenarios.",
            "Each fold selects its model/threshold only on a separate validation template group.",
            "Source simulation labels do not establish real-company or Turkish legal performance.",
            "Complete-case/change-document context is retrospective; raw IDs/time/counters/labels are not model features.",
            "Cross-change-document object counts are excluded to avoid encoding clone multiplication frequencies.",
            "No unsupported join between accounting and change tables is used."]}
    return finish(root, output, report, files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.root, args.output or args.root / "outputs/sap_ides_context_v2")
    print(result["analysis_id"])
