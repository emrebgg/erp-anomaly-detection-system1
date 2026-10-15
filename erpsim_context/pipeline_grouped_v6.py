"""Group-disjoint nested ERPsim development; never reads a stress run.

The outer held-out document's label cannot choose its estimator or threshold.
Repeated development research still cannot establish external generalization.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import platform
import time
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erp_benchmark.pipeline import load_run
from .documents import document_truth
from .grouping_v6 import document_groups, group_folds, split_summary
from .integrity_v2 import read, verify as immutable_verify
from .models_v5 import PARAMETERS, DocumentLearner
from .pipeline import ARCHIVE_SHA, DEVELOPMENT, interval, metrics, operating_point
from .pipeline_v3 import CODE as SOURCE_CODE
from .relational_v6 import document_inputs as relational_inputs
from .source_features_v3 import SourceFeatures

VERSION = "erpsim_grouped_nested_v6"
# Four fixed comparisons, not a search over hyperparameters or random seeds.
SPECS = {
    "source_cb_sqrt": {"learner": "doc_source_cb_nan_sqrt", "relational": False},
    "relation_cb_sqrt": {"learner": "doc_source_cb_nan_sqrt", "relational": True},
    "relation_cb_balanced": {"learner": "doc_source_cb_nan_balanced", "relational": True},
    "relation_lgb_balanced": {"learner": "doc_source_lgb_native_balanced", "relational": True},
}
CANDIDATES = list(SPECS)
CODE = sorted(set(SOURCE_CODE + ["erpsim_context/models_v5.py", "erpsim_context/grouping_v6.py",
    "erpsim_context/relational_v6.py", "erpsim_context/pipeline_grouped_v6.py"]))
PROTOCOL = {
    "outer_folds": 3, "inner_folds": 2, "seed": 42,
    "grouping": "Label-independent raw document aggregate signature; every group stays on one side",
    "feature_fit": "Fresh source references fitted only on entirely negative training documents at every stage",
    "model_selection": "Inner group OOF only: both90, F1, AP, precision, name; four fixed candidates",
    "threshold_selection": "Inner group OOF: P/R >= .90 min3TP, else max F1; ties precision then threshold; flag >=",
    "outer_evaluation": "Each document scored once by the outer model and threshold chosen without its outer-fold labels",
    "deployment_selection": "All outer candidate OOF used to choose final DEV model/threshold; selection-biased, not nested estimate",
    "stress": "No fraud_3 or normal_1 rows, labels or outcome files are read",
}
LIMITATIONS = [
    "SAP ERPsim yayıncı senaryo etiketli oyun simülasyonudur; gerçek şirket veya mevzuat doğrulaması değildir.",
    "Yalnız 18 pozitif geliştirme belgesi vardır; kat sonuçları küçük örnekleme çok duyarlıdır.",
    "Aynı geliştirme verisi önceki araştırmalarda görülmüştür; nested CV yeni bağımsız kör veri sağlamaz.",
    "Ham özet imzası eşitliği grupları ayırır; bütün yakın benzerlikleri veya şirket/katılımcı bağlarını yakalama garantisi yoktur.",
    "OOF nihai model seçimi ve eşik ayarı için kullanılır; bu seçim ölçümü nested dış değerlendirmeden ayrıdır.",
    "Dış katlarda seçilen modeller/eşikler farklı olabilir. Birleşik skor AP'si ortak kalibrasyon veya tek model performansı değildir.",
    "Belge Wilson aralıkları belge bağımsızlığı yaklaşımıdır; gruplar içi korelasyonu hesaba katan güven garantisi değildir.",
    "Finansal oran veya TreeSHAP katkısı hile, nedensellik ya da hukuki ihlal kanıtı değildir.",
]


def choose(summaries):
    if set(summaries) != set(CANDIDATES):
        raise ValueError("Every fixed candidate requires a development result")
    return max(CANDIDATES, key=lambda name: (summaries[name]["both_90_targets_met"],
        summaries[name]["f1"] or 0, summaries[name]["average_precision"] or 0,
        summaries[name]["precision"] or 0, name))


def decision_metrics(labels, flags, groups):
    """Aggregate decisions with fold-specific thresholds, never refit a cutoff."""
    labels, flags, groups = np.asarray(labels), np.asarray(flags), np.asarray(groups)
    if (labels.ndim != 1 or labels.shape != flags.shape or labels.shape != groups.shape
            or not len(labels) or not np.isin(labels, [0, 1]).all() or not np.isin(flags, [0, 1]).all()
            or pd.isna(groups).any()):
        raise ValueError("Aligned finite binary labels, flags and groups required")
    y, flag = labels.astype(bool), flags.astype(bool)
    tp, fp, fn, tn = (int((y & flag).sum()), int((~y & flag).sum()),
                      int((y & ~flag).sum()), int((~y & ~flag).sum()))
    positive = pd.DataFrame({"group": groups, "positive": y, "detected": y & flag}).groupby("group")
    group_truth, detected = positive.positive.max(), positive.detected.max()
    positive_groups = int(group_truth.sum())
    hit_groups = int((group_truth & detected).sum())
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {"records": len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "alarms": tp + fp,
        "precision": precision, "recall": recall, "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "negative_alert_rate": fp / (fp + tn) if fp + tn else None,
        "positive_groups": positive_groups, "detected_positive_groups": hit_groups,
        "positive_group_recall": hit_groups / positive_groups if positive_groups else None,
        "precision_interval95": interval(tp, tp + fp), "recall_interval95": interval(tp, tp + fn),
        "both_90_targets_met": bool(tp >= 3 and precision is not None and precision >= .9 and recall >= .9)}


def checked_split(groups, labels, assignment, n_splits):
    if (not isinstance(assignment, pd.Series) or not assignment.index.equals(labels.index)
            or not groups.index.equals(labels.index) or assignment.isna().any()
            or set(assignment) != set(range(n_splits))):
        raise ValueError("Grouped split must assign every aligned document exactly once")
    summary = split_summary(groups, labels, assignment)
    if summary["groups_spanning_folds"] or any(
            not row["positive_documents"] or not row["negative_documents"] for row in summary["folds"].values()):
        raise ValueError("Group leakage or a missing validation class")
    for fold in range(n_splits):
        inside, outside = assignment.ne(fold), assignment.eq(fold)
        if set(groups[inside]) & set(groups[outside]) or set(labels[inside].astype(int)) != {0, 1}:
            raise ValueError("Group leakage or a missing training class")
    return summary


def save_development_frames(output, frames, state):
    key = "development_artifacts"
    if key in state:
        if bind_files(output, list(state[key]["files"])) != state[key]["files"]:
            raise ValueError("Development checkpoint differs")
        for name, frame in frames.items():
            pd.testing.assert_frame_equal(pd.read_parquet(output / name), frame)
        return
    if any((output / name).exists() for name in frames):
        raise ValueError("Unregistered development inputs; preserve and use new output")
    for name, frame in frames.items():
        frame.to_parquet(output / name)
    state[key] = {"files": bind_files(output, list(frames))}
    save_checkpoint(output, state)


def development_sources(root):
    raw = root / "data/erpsim/raw"
    archive = raw / "erp_fraud_data.zip"
    if sha256(archive) != ARCHIVE_SHA:
        raise ValueError("ERPsim archive differs from pinned local source")
    names = [*(name + ".csv" for name in DEVELOPMENT), "column_information.csv"]
    with zipfile.ZipFile(archive) as source:
        for name in names:
            digest = hashlib.sha256()
            with source.open("erp_fraud_data/joint_datasets/" + name) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != sha256(raw / name):
                raise ValueError("Development CSV differs from archive: " + name)
    return ["data/erpsim/raw/erp_fraud_data.zip", *("data/erpsim/raw/" + name for name in names)]


def checked_bindings(root, plan):
    for section in ("code_sha256", "source_sha256"):
        if bind_files(root, list(plan[section])) != plan[section]:
            raise ValueError("Grouped experiment input changed: " + section)


def save_checkpoint(output, state):
    temporary = output / "progress.json.tmp"
    write_json(temporary, state)
    temporary.replace(output / "progress.json")


def stage_inputs(frame, truth, train_ids, validation_ids, output, prefix, state):
    paths = {key: output / f"{prefix}_{key}.parquet" for key in ("training_source", "validation_source")}
    reference = output / f"{prefix}_reference.joblib"
    target_hash = hashlib.sha256(json_bytes({"training": train_ids.tolist(), "validation": validation_ids.tolist(),
        "training_labels": truth.loc[train_ids].is_fraud.astype(int).tolist()})).hexdigest()
    key = prefix + "_inputs"
    if key in state:
        entry = state[key]
        if entry["target_hash"] != target_hash or bind_files(output, list(entry["files"])) != entry["files"]:
            raise ValueError("Feature checkpoint differs: " + prefix)
        return pd.read_parquet(paths["training_source"]), pd.read_parquet(paths["validation_source"])
    if reference.exists() or any(path.exists() for path in paths.values()):
        raise ValueError("Unregistered feature checkpoint; preserve and use new output: " + prefix)
    train = frame.loc[frame.document_id.isin(train_ids)].reset_index(drop=True)
    validation = frame.loc[frame.document_id.isin(validation_ids)].reset_index(drop=True)
    negative_ids = truth.loc[train_ids].index[~truth.loc[train_ids].is_fraud]
    normal = train.loc[train.document_id.isin(negative_ids)]
    if not len(normal) or normal.is_fraud.any():
        raise ValueError("Reference requires entirely negative training documents")
    start = time.monotonic()
    context = SourceFeatures().fit(normal)
    x = context.document_inputs(train).reindex(train_ids)
    v = context.document_inputs(validation).reindex(validation_ids) if len(validation_ids) else x.iloc[:0].copy()
    schema = context.schema()["document"]
    if list(x.columns) != schema["categorical"] + schema["numeric"] or not x.index.equals(train_ids) or not v.index.equals(validation_ids):
        raise ValueError("Stage feature schema/identity differs")
    x.to_parquet(paths["training_source"])
    v.to_parquet(paths["validation_source"])
    joblib.dump(context, reference, compress=3)
    state[key] = {"target_hash": target_hash, "files": bind_files(output, [p.name for p in [*paths.values(), reference]]),
        "categorical": schema["categorical"], "normal_training_documents": len(negative_ids),
        "seconds": time.monotonic() - start}
    save_checkpoint(output, state)
    return x, v


def inputs_for(source, relation, spec):
    if not source.index.is_unique or not relation.index.is_unique or set(source.columns) & set(relation.columns):
        raise ValueError("Invalid or overlapping source/relational schema")
    if not spec["relational"]:
        return source
    return pd.concat([source, relation.loc[source.index]], axis=1)


def fit_one(name, x, labels, categorical, output, prefix, state):
    key = prefix + "_" + name
    path = output / f"{key}.joblib"
    input_sha256 = hashlib.sha256(x.to_parquet(index=True)).hexdigest()
    signature = hashlib.sha256(json_bytes({"input_sha256": input_sha256, "ids": x.index.tolist(), "labels": labels.astype(int).tolist(),
        "columns": list(x.columns), "categorical": categorical, "spec": SPECS[name]})).hexdigest()
    if key in state:
        record = state[key]
        if record["signature"] != signature or sha256(path) != record["model_sha256"]:
            raise ValueError("Model checkpoint differs: " + key)
        return joblib.load(path)
    if path.exists():
        raise ValueError("Unregistered model; preserve and use new output: " + key)
    started = time.monotonic()
    model = DocumentLearner(SPECS[name]["learner"], categorical).fit(x, labels)
    temporary = output / f"{key}.joblib.tmp"
    model.save(temporary)
    temporary.replace(path)
    state[key] = {"signature": signature, "model_sha256": sha256(path), "seconds": time.monotonic() - started,
        "input_sha256": input_sha256,
        "candidate": name, "stage": prefix, "training_documents": len(x), "training_positives": int(labels.sum()),
        "features": len(x.columns)}
    save_checkpoint(output, state)
    return model


def score_stage(frame, truth, relation, train_ids, validation_ids, output, prefix, state):
    x, v = stage_inputs(frame, truth, train_ids, validation_ids, output, prefix, state)
    categorical = state[prefix + "_inputs"]["categorical"]
    scores = pd.DataFrame(index=validation_ids, columns=CANDIDATES, dtype=float)
    for name, spec in SPECS.items():
        print(f"V6 {prefix}: {name} train={len(train_ids)} validation={len(validation_ids)}", flush=True)
        data = inputs_for(x, relation, spec)
        model = fit_one(name, data, truth.loc[train_ids].is_fraud.astype(int), categorical, output, prefix, state)
        if len(validation_ids):
            scores[name] = model.scores(inputs_for(v, relation, spec))
        del model, data
        gc.collect()
    scores.to_parquet(output / f"{prefix}_scores.parquet")
    return scores


def select_oof(truth, scores):
    if not truth.index.equals(scores.index) or list(scores.columns) != CANDIDATES or not np.isfinite(scores.to_numpy()).all():
        raise ValueError("Incomplete or misaligned group OOF predictions")
    thresholds, summaries = {}, {}
    for name in CANDIDATES:
        thresholds[name], summaries[name] = operating_point(truth.is_fraud, scores[name].to_numpy())
    return {"selected_model": choose(summaries), "thresholds": thresholds, "model_metrics": summaries}


def verify(root, output):
    report = immutable_verify(root, output)
    frozen = read(Path(output) / "freeze.json")
    if any(report.get(key) != value for key, value in frozen.items()):
        raise ValueError("V6 report differs from frozen experiment")
    return report


def run(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()) and not (output / "plan.json").exists():
        raise ValueError("Preserve unregistered partial experiment; use new output")
    plan = {"version": VERSION, "protocol": PROTOCOL, "candidates": CANDIDATES, "learner_specs": SPECS,
        "model_parameters": {name: PARAMETERS[spec["learner"]] for name, spec in SPECS.items()},
        "development_runs": DEVELOPMENT, "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, CODE), "source_sha256": bind_files(root, development_sources(root)),
        "environment": {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "catboost", "lightgbm", "xgboost", "scipy", "pyarrow", "joblib")}}}
    if (output / "plan.json").exists() and read(output / "plan.json") != plan:
        raise ValueError("Plan changed; preserve partial experiment and use new output")
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "plan.json", plan)
    state = read(output / "progress.json") if (output / "progress.json").exists() else {}
    frame = pd.concat([load_run(root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    truth, groups = document_truth(frame), document_groups(frame)
    if not truth.index.equals(groups.index):
        raise ValueError("Source groups differ from publisher truth identities")
    relation = relational_inputs(frame).reindex(truth.index)
    if not relation.index.equals(truth.index) or relation.isna().all(axis=None):
        raise ValueError("Relational document features are missing")
    assignment = group_folds(groups, truth.is_fraud, n_splits=3, seed=42)
    group_summary = checked_split(groups, truth.is_fraud, assignment, 3)
    group_summary["positive_groups"] = int(groups[truth.is_fraud].nunique())
    group_summary["mixed_label_groups"] = int(truth.is_fraud.groupby(groups).nunique().gt(1).sum())
    inner_assignments, inner_summaries = {}, {}
    for outer in range(3):
        train_ids = truth.index[assignment != outer]
        inner_assignments[outer] = group_folds(groups.loc[train_ids], truth.loc[train_ids].is_fraud, n_splits=2, seed=42)
        inner_summaries[outer] = checked_split(groups.loc[train_ids], truth.loc[train_ids].is_fraud,
            inner_assignments[outer], 2)
    print(f"V6 split preflight: documents={len(truth)} positives={int(truth.is_fraud.sum())} groups={group_summary['groups']} overlap=0", flush=True)
    save_development_frames(output, {"development_truth.parquet": truth,
        "development_relational_features.parquet": relation,
        "groups.parquet": pd.DataFrame({"group": groups, "fold": assignment})}, state)
    all_scores = pd.DataFrame(index=truth.index, columns=CANDIDATES, dtype=float)
    candidate_decisions = pd.DataFrame(index=truth.index, columns=[name + suffix for name in CANDIDATES
        for suffix in ("_flag", "_threshold")])
    nested = pd.DataFrame(index=truth.index, columns=["score", "threshold", "flag", "fold", "model"])
    choices = []
    for outer in range(3):
        train_ids, validation_ids = truth.index[assignment != outer], truth.index[assignment == outer]
        inner, inner_summary = inner_assignments[outer], inner_summaries[outer]
        inner_scores = pd.DataFrame(index=train_ids, columns=CANDIDATES, dtype=float)
        for fold in range(2):
            inside, held = train_ids[inner != fold], train_ids[inner == fold]
            prefix = f"outer_{outer}_inner_{fold}"
            inner_scores.loc[held] = score_stage(frame, truth, relation, inside, held, output, prefix, state)
        inner_scores.to_parquet(output / f"outer_{outer}_inner_oof.parquet")
        choice = select_oof(truth.loc[train_ids], inner_scores)
        choice = {"fold": outer, **choice, "inner_split": inner_summary}
        write_json(output / f"outer_{outer}_selection.json", choice)
        # Selection is persisted before this outer validation is scored.
        outer_scores = score_stage(frame, truth, relation, train_ids, validation_ids, output, f"outer_{outer}", state)
        all_scores.loc[validation_ids] = outer_scores
        for candidate in CANDIDATES:
            candidate_decisions.loc[validation_ids, candidate + "_threshold"] = choice["thresholds"][candidate]
            candidate_decisions.loc[validation_ids, candidate + "_flag"] = outer_scores[candidate].ge(choice["thresholds"][candidate])
        name = choice["selected_model"]
        threshold = choice["thresholds"][name]
        nested.loc[validation_ids, ["score", "threshold", "flag", "fold", "model"]] = pd.DataFrame({
            "score": outer_scores[name], "threshold": threshold, "flag": outer_scores[name].ge(threshold),
            "fold": outer, "model": name}, index=validation_ids)
        choice["outer_metrics"] = decision_metrics(truth.loc[validation_ids].is_fraud,
            outer_scores[name].ge(threshold), groups.loc[validation_ids])
        choice["outer_metrics"]["average_precision"] = metrics(truth.loc[validation_ids].is_fraud,
            outer_scores[name], threshold)["average_precision"]
        choices.append(choice)
        print("V6 held-out outer result: " + str(choice["outer_metrics"]), flush=True)
    nested = nested.astype({"score": float, "threshold": float, "flag": bool, "fold": int, "model": str})
    all_scores.to_parquet(output / "outer_candidate_oof.parquet")
    candidate_decisions = candidate_decisions.astype({name + suffix: bool if suffix == "_flag" else float
        for name in CANDIDATES for suffix in ("_flag", "_threshold")})
    candidate_decisions.to_parquet(output / "candidate_nested_decisions.parquet")
    nested.to_parquet(output / "nested_predictions.parquet")
    final_choice = select_oof(truth, all_scores)
    write_json(output / "deployment_selection.json", final_choice)
    # A final all-DEV fit is a deployable artifact, never used for nested metrics.
    score_stage(frame, truth, relation, truth.index, truth.index[:0], output, "final", state)
    nested_metric = decision_metrics(truth.is_fraud, nested.flag, groups)
    frozen = {**plan, "selected_model": final_choice["selected_model"], "thresholds": final_choice["thresholds"],
        "deployment_selection": final_choice, "nested": {"metrics": nested_metric, "folds": choices},
        "candidate_nested_metrics": {name: decision_metrics(truth.is_fraud, candidate_decisions[name + "_flag"], groups)
            for name in CANDIDATES},
        "development": {"rows": len(frame), "documents": len(truth), "positive_documents": int(truth.is_fraud.sum()),
            "positive_rows": int(frame.is_fraud.sum())}, "grouping": group_summary,
        "relational_schema": list(relation.columns), "promotion_eligible": nested_metric["both_90_targets_met"],
        "evaluation_status": "Stricter nested group CV on previously used DEV; no independent external validation",
        "model_sha256": bind_files(output, sorted(p.name for p in output.glob("*.joblib"))),
        "development_sha256": bind_files(output, sorted(p.name for p in output.glob("*.parquet"))),
        "completed_fits": sum("model_sha256" in entry for entry in state.values())}
    checked_bindings(root, plan)
    write_json(output / "freeze.json", frozen)
    identity = hashlib.sha256(json_bytes(frozen)).hexdigest()
    report = {**frozen, "analysis_id": identity, "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None, "real_company_recall": None, "system2_used": False}
    write_json(output / "report.json", report)
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": identity,
        "files": bind_files(output, sorted(p.name for p in output.iterdir() if p.is_file()))})
    (output / "manifest.sha256").write_bytes((sha256(output / "manifest.json") + "\n").encode("ascii"))
    return verify(root, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_grouped_v6"))
    args = parser.parse_args()
    result = run(args.root, args.output if args.output.is_absolute() else args.root / args.output)
    print({"analysis_id": result["analysis_id"], "nested": result["nested"]["metrics"]}, flush=True)
