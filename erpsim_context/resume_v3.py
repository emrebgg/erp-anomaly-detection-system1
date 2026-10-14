"""Versioned full source-schema and account/economic ERPsim comparison.

The three development runs determine all choices. Previously seen stress runs
are evaluated only after model files and thresholds have been frozen.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import platform
import shutil
import time
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erp_benchmark.pipeline import load_run
from .account_features_v2 import AccountFeatures
from .documents import document_truth, schema as document_schema
from .documents_fast import document_inputs
from .source_features_v3 import SourceFeatures
from .integrity_v2 import read, verify
from .models_v3 import SourceLearner as Learner
from .pipeline import ARCHIVE_SHA, DEVELOPMENT, folds, interval, metrics, operating_point

VERSION = "erpsim_source_v3"
# A pooling rule is a fixed candidate, not an independently trained classifier.
SPECS = {
    "doc_source_cb": ("document", False, "catboost_sqrt"),
    "doc_source_account_cb": ("document", True, "catboost_sqrt"),
    "row_source_cb": ("row", False, "catboost_sqrt"),
    "row_source_account_cb": ("row", True, "catboost_sqrt"),
}
CANDIDATES = [name if spec[0] == "document" else name + "_" + pool
              for name, spec in SPECS.items()
              for pool in (["document"] if spec[0] == "document" else ["max", "top2"])]
CODE = ["erpsim_context/" + name for name in (
    "__init__.py", "features.py", "documents.py", "documents_fast.py",
    "account_features_v2.py", "models_v2.py", "pipeline_v2.py", "integrity_v2.py",
    "pipeline.py", "models.py", "integrity.py", "source_features_v3.py", "models_v3.py", "pipeline_v3.py")]
CODE += ["erp_benchmark/advanced.py", "erp_benchmark/pipeline.py", "erp_benchmark/ingest.py", "anomaly_recognition/integrity.py"]
LIMITATIONS = [
    "Yayıncı etiketleri SAP ERPsim oyun simülasyonuna aittir; gerçek şirket uzman etiketleri değildir.",
    "Geliştirmede yalnız 18 pozitif belge vardır. OOF model/eşik seçimi bağımsız başarı ölçümü değildir.",
    "fraud_3 önceki deneylerde görülmüştür; yeni kör test veya üretim başarısı iddia edilmez.",
    "normal_1, geliştirmedeki fraud_1 ile aynı katılımcı grubundan negatif stres koşusudur.",
    "Tam belge bağlamı kullanılır; belge tamamlanmadan gerçek zamanlı değerlendirme ölçülmez.",
    "Belge alarmı tüm satırların hileli olduğu anlamına gelmez. Satır sıralaması inceleme içindir.",
    "Ekonomik oran sapması tek başına hile veya mevzuat ihlali kanıtı değildir.",
    "Kaynak hesap, satıcı ve malzeme kodları nominal kategorilerdir; şirketler veya yeni kimlikler arasında aktarım doğrulanmamıştır.",
    "Kaynak bağlamının özetleri birleşmiş kaynak satırı dağılımıdır; finansal pozisyon tekilleştirmesi veya maruziyet hesabı değildir.",
]


def pool_scores(frame, scores, rule="max"):
    """Pool probabilities without labels; all rows and documents are retained."""
    scores = np.asarray(scores, dtype=float)
    if len(frame) != len(scores) or frame.document_id.isna().any() or not np.isfinite(scores).all():
        raise ValueError("Invalid instance pooling alignment")
    if ((scores < 0) | (scores > 1)).any() or rule not in {"max", "top2"}:
        raise ValueError("Invalid instance probabilities/pooling rule")
    work = pd.DataFrame({"document_id": frame.document_id.to_numpy(), "score": scores})
    if rule == "max":
        return work.groupby("document_id", sort=True).score.max()
    work = work.sort_values("score", ascending=False, kind="stable")
    top = work.groupby("document_id", sort=False).head(2)
    return top.groupby("document_id", sort=True).score.mean()


def source_files(root):
    archive = root / "data/erpsim/raw/erp_fraud_data.zip"
    if sha256(archive) != ARCHIVE_SHA:
        raise ValueError("ERPsim archive differs from locally pinned source")
    names = [*DEVELOPMENT, "fraud_3", "normal_1"]
    with zipfile.ZipFile(archive) as zipped:
        for name in [*(name + ".csv" for name in names), "column_information.csv"]:
            digest = hashlib.sha256()
            with zipped.open("erp_fraud_data/joint_datasets/" + name) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != sha256(root / "data/erpsim/raw" / name):
                raise ValueError("CSV differs from verified archive: " + name)
    return ["data/erpsim/raw/erp_fraud_data.zip", "data/erpsim/raw/column_information.csv",
            "data/erpsim/raw/manifest.json", "data/erpsim/raw/joint_README.txt", "data/erpsim/raw/raw_README.txt",
            *("data/erpsim/raw/" + name + ".csv" for name in names),
            "outputs/erpsim_advanced/benchmark.json", "outputs/erpsim_context_v1_utf8/report.json",
            "outputs/erpsim_context_v1_utf8/manifest.json",
            "outputs/erpsim_account_v2/development_selection.json", "outputs/erpsim_account_v2/plan.json",
            "outputs/erpsim_account_v2/oof_scores.parquet"]


def make_inputs(frame, context, account):
    rows = context.row_inputs(frame)
    docs = context.document_inputs(frame, rows)
    extras = account.row_inputs(frame)
    extra_docs = account.document_inputs(frame, extras)
    if not extras.index.equals(rows.index) or not docs.index.equals(extra_docs.index):
        raise ValueError("Source/account feature alignment differs")
    # The original source schema already contains these five nominal accounts.
    extras = extras[account.schema()["row"]["numeric"]]
    extra_docs = extra_docs[account.schema()["document"]["numeric"]]
    if set(rows.columns) & set(extras.columns) or set(docs.columns) & set(extra_docs.columns):
        raise ValueError("Source/account feature names overlap")
    return {"row_context": rows, "row_account": pd.concat([rows, extras], axis=1),
            "document_context": docs, "document_account": pd.concat([docs, extra_docs], axis=1)}


def input_key(spec):
    return spec[0] + ("_account" if spec[1] else "_context")


def categorical_columns(spec, account, context):
    return list(context.schema()[spec[0]]["categorical"])


def finish(root, output, report):
    freeze = read(output / "freeze.json")
    for section in ("code_sha256", "source_sha256"):
        for name, expected in freeze[section].items():
            if sha256(root / name) != expected:
                raise ValueError("Experiment input changed while running: " + name)
    report = {**report, "analysis_id": hashlib.sha256(json_bytes(freeze)).hexdigest()}
    write_json(output / "report.json", report)
    files = sorted(path.name for path in output.iterdir() if path.is_file())
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": report["analysis_id"],
                                         "files": bind_files(output, files)})
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="ascii")
    return verify(root, output)


def fit_features(train, negative_ids):
    negative = train.loc[train.document_id.isin(negative_ids)]
    return SourceFeatures().fit(negative), AccountFeatures().fit(negative)


def score_candidates(frame, inputs, model, name, spec):
    scores = model.scores(inputs[input_key(spec)])
    if spec[0] == "document":
        return {name: pd.Series(scores, index=inputs[input_key(spec)].index)}, None
    return {name + "_" + pool: pool_scores(frame, scores, pool) for pool in ("max", "top2")}, scores


def run(root, output, partial=None):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete experiment; use a new output version")
    partial = Path(partial or root / "outputs/erpsim_source_v3").resolve()
    if partial == output or not partial.is_dir() or (partial / "manifest.json").exists() or (partial / "freeze.json").exists():
        raise ValueError("Resume requires a separate, unfinished development checkpoint")
    parent_plan = read(partial / "plan.json")
    if parent_plan.get("version") != VERSION or parent_plan.get("candidates") != CANDIDATES:
        raise ValueError("Partial checkpoint belongs to a different protocol")
    if parent_plan.get("code_sha256") != bind_files(root, CODE):
        raise ValueError("Partial checkpoint code registration differs from the fixed protocol")
    expected_specs = {name: list(spec) for name, spec in SPECS.items()}
    if parent_plan.get("seed") != 42 or parent_plan.get("learner_specs") != expected_specs:
        raise ValueError("Partial checkpoint learner/fold configuration differs")
    for section in ("code_sha256", "source_sha256"):
        for name, expected in parent_plan[section].items():
            if sha256(root / name) != expected:
                raise ValueError("Partial checkpoint input changed: " + name)
    partial_files = ["plan.json", "folds.parquet", "development_truth.parquet"]
    partial_files += [path.name for path in partial.glob("*.joblib")]
    partial_hashes = bind_files(partial, partial_files)
    sources = source_files(root)
    sources += [str((partial / name).relative_to(root)).replace("\\", "/") for name in partial_files]
    dev = pd.concat([load_run(root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    truth = document_truth(dev)
    assignment = folds(truth)
    if not pd.read_parquet(partial / "folds.parquet").document_id.equals(pd.Series(truth.index, name="document_id")):
        raise ValueError("Partial document coverage differs")
    if not np.array_equal(pd.read_parquet(partial / "folds.parquet")["fold"], assignment):
        raise ValueError("Partial folds differ")
    saved_truth = pd.read_parquet(partial / "development_truth.parquet")
    if not saved_truth.index.equals(truth.index) or not saved_truth.is_fraud.equals(truth.is_fraud):
        raise ValueError("Partial development labels differ")
    plan = {"version": VERSION, "resume_metadata": {
        "kind": "interrupted_development_continuation_same_fixed_protocol",
        "parent_plan_sha256": sha256(partial / "plan.json"),
        "parent_path": str(partial.relative_to(root)).replace("\\", "/"),
        "partial_sha256": partial_hashes,
        "choices_changed": False,
        "note": "Development-only fold models replayed against normal references refit from the same source; missing/final models use the same seed/parameters. No stress outcomes select models."}, "seed": 42, "candidates": CANDIDATES, "learner_specs": SPECS,
        "development_runs": DEVELOPMENT, "folds": 3,
        "primary_unit": "run-qualified document, positive iff any source row has a publisher fraud label",
        "evaluation_status": "development_OOF_and_reused_run_stress_after_previous_test_seen",
        "model_selection": "OOF target_met, F1, average_precision, precision, name; no stress outcomes",
        "threshold_selection": "Both P/R >=.90 with min 3TP, else max OOF F1; precision/threshold tie break",
        "feature_fit": "Training fold entirely negative documents only; no validation/test reference fitting",
        "row_training": "Publisher row labels; every document remains entirely in one fold; no negative downsampling",
        "pooling": "Fixed maximum and top-two mean; no learned pooling weights",
        "source_categories": "All 42 publisher categorical fields, nominal including vendor/material; no labels/document/row/time metadata",
        "numeric_missing": "-999999 sentinel only at model input, after financial feature construction/aggregation",
        "promotion_gate": "Selected OOF F1 >= prior advanced OOF F1 and AP >= prior AP and TP >= prior TP",
        "evaluation_filter": "All documents and source rows retained", "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, [*CODE, "erpsim_context/resume_v3.py"]), "source_sha256": bind_files(root, sources),
        "environment": {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "catboost", "lightgbm", "xgboost", "joblib")}}}
    output.mkdir(parents=True)
    write_json(output / "plan.json", plan)
    pd.DataFrame({"document_id": truth.index, "fold": assignment}).to_parquet(output / "folds.parquet", index=False)
    truth.to_parquet(output / "development_truth.parquet")
    oof = pd.DataFrame(index=truth.index, columns=CANDIDATES, dtype=float)
    row_oof = pd.DataFrame(index=pd.Index(dev.record_id, name="record_id"),
                          columns=[name for name, spec in SPECS.items() if spec[0] == "row"], dtype=float)
    summaries, timing = [], {}
    for fold in range(3):
        train_ids, val_ids = truth.index[assignment != fold], truth.index[assignment == fold]
        train = dev.loc[dev.document_id.isin(train_ids)].reset_index(drop=True)
        val = dev.loc[dev.document_id.isin(val_ids)].reset_index(drop=True)
        if set(train.document_id) & set(val.document_id):
            raise AssertionError("A document crosses folds")
        negatives = truth.loc[train_ids].index[~truth.loc[train_ids].is_fraud]
        # Refit deterministic references from the verified normal training
        # documents instead of trusting an unfinished feature-cache payload.
        context, account = fit_features(train, negatives)
        start = time.monotonic()
        x, v = make_inputs(train, context, account), make_inputs(val, context, account)
        timing[f"fold_{fold}_inputs"] = time.monotonic() - start
        joblib.dump((context, account), output / f"fold_{fold}_features.joblib", compress=3)
        summaries.append(dict(fold=fold, train_documents=len(train_ids), validation_documents=len(val_ids),
            train_positive_documents=int(truth.loc[train_ids].is_fraud.sum()),
            validation_positive_documents=int(truth.loc[val_ids].is_fraud.sum()),
            train_rows=len(train), validation_rows=len(val), train_positive_rows=int(train.is_fraud.sum()),
            validation_positive_rows=int(val.is_fraud.sum())))
        for name, spec in SPECS.items():
            print(f"ERPsim v3 fold {fold}: {name}", flush=True)
            start = time.monotonic()
            y = truth.loc[x[input_key(spec)].index].is_fraud.astype(int) if spec[0] == "document" else train.is_fraud.astype(int)
            cached_model = partial / f"fold_{fold}_{name}.joblib"
            if cached_model.is_file():
                model = joblib.load(cached_model)
                if (model.columns != list(x[input_key(spec)].columns) or model.categorical != categorical_columns(spec, account, context)
                        or model.training_rows != len(y) or model.training_positives != int(y.sum())):
                    raise ValueError("Partial model training/schema differs: " + name)
                print(f"Replay saved fold model {name}", flush=True)
            else:
                model = Learner(spec[2], categorical_columns(spec, account, context)).fit(x[input_key(spec)], y)
            pooled, row_scores = score_candidates(val, v, model, name, spec)
            for candidate, scores in pooled.items():
                if set(scores.index) != set(val_ids):
                    raise ValueError("Candidate drops validation documents")
                oof.loc[scores.index, candidate] = scores
            if row_scores is not None:
                row_oof.loc[val.record_id, name] = row_scores
            if cached_model.is_file():
                shutil.copyfile(cached_model, output / cached_model.name)
            else:
                model.save(output / f"fold_{fold}_{name}.joblib")
            timing[f"fold_{fold}_{name}"] = time.monotonic() - start
            del model
            gc.collect()
        oof.to_parquet(output / f"checkpoint_fold_{fold}_documents.parquet")
        row_oof.to_parquet(output / f"checkpoint_fold_{fold}_rows.parquet")
        del x, v
    if not np.isfinite(oof.to_numpy()).all() or not np.isfinite(row_oof.to_numpy()).all():
        raise ValueError("Every source row/document needs finite OOF predictions")
    oof.to_parquet(output / "oof_scores.parquet")
    row_oof.to_parquet(output / "row_oof_scores.parquet")
    thresholds, selections = {}, {}
    for name in CANDIDATES:
        thresholds[name], selections[name] = operating_point(truth.is_fraud, oof[name].to_numpy())
    selected = max(CANDIDATES, key=lambda name: (selections[name]["both_90_targets_met"],
        selections[name]["f1"] or 0, selections[name]["average_precision"] or 0,
        selections[name]["precision"] or 0, name))
    baseline = read(root / "outputs/erpsim_advanced/benchmark.json")
    prior = baseline["development"]["metrics"]["document"][baseline["development"]["selected"]["document"]]
    chosen = selections[selected]
    eligible = chosen["f1"] >= prior["f1"] and chosen["average_precision"] >= prior["average_precision"] and chosen["tp"] >= prior["tp"]
    print(f"OOF selected {selected}: {chosen}; promotion gate {eligible}", flush=True)
    write_json(output / "development_selection.json", {"selected_model": selected, "thresholds": thresholds,
        "oof_metrics": selections, "promotion_eligible": bool(eligible), "prior_oof": prior})
    context, account = fit_features(dev, truth.index[~truth.is_fraud])
    joblib.dump((context, account), output / "final_features.joblib", compress=3)
    x = make_inputs(dev, context, account)
    for name, data in x.items():
        if name.startswith("row"):
            data = data.set_axis(pd.Index(dev.record_id, name="record_id"))
        data.to_parquet(output / ("development_" + name + "_features.parquet"))
    for name, spec in SPECS.items():
        print(f"ERPsim v3 final: {name}", flush=True)
        start = time.monotonic()
        y = truth.loc[x[input_key(spec)].index].is_fraud.astype(int) if spec[0] == "document" else dev.is_fraud.astype(int)
        model = Learner(spec[2], categorical_columns(spec, account, context)).fit(x[input_key(spec)], y)
        model.save(output / f"final_{name}.joblib")
        timing["final_fit_" + name] = time.monotonic() - start
        del model
        gc.collect()
    freeze = {**plan, "selected_model": selected, "thresholds": thresholds, "oof_selections": selections,
        "promotion_eligible": bool(eligible), "prior_oof": prior,
        "row_schema": context.schema()["row"], "document_schema": context.schema()["document"], "account_schema": account.schema(),
        "model_sha256": bind_files(output, [p.name for p in output.glob("*.joblib")]),
        "development_sha256": bind_files(output, [p.name for p in output.iterdir() if p.suffix == ".parquet"])}
    write_json(output / "freeze.json", freeze)
    # Source labels from stress runs are not used for any fitting or choice.
    runs, all_inputs, predictions, row_predictions = {}, {}, {}, {}
    for run_name in ("fraud_3", "normal_1"):
        frame = load_run(root / "data/erpsim/raw", run_name)[0]
        if set(frame.document_id) & set(truth.index):
            raise AssertionError("Stress run overlaps development document IDs")
        runs[run_name] = frame
        all_inputs[run_name] = make_inputs(frame, context, account)
        predictions[run_name] = pd.DataFrame(index=all_inputs[run_name]["document_context"].index)
        row_predictions[run_name] = pd.DataFrame(index=pd.Index(frame.record_id, name="record_id"))
        for name, data in all_inputs[run_name].items():
            if name.startswith("row"):
                data = data.set_axis(pd.Index(frame.record_id, name="record_id"))
            data.to_parquet(output / (run_name + "_" + name + "_features.parquet"))
    for name, spec in SPECS.items():
        print(f"ERPsim v3 stress predictions: {name}", flush=True)
        model = joblib.load(output / f"final_{name}.joblib")
        for run_name, frame in runs.items():
            pooled, row_scores = score_candidates(frame, all_inputs[run_name], model, name, spec)
            for candidate, scores in pooled.items():
                predictions[run_name][candidate + "_score"] = scores
                predictions[run_name][candidate + "_flag"] = scores >= thresholds[candidate]
            if row_scores is not None:
                row_predictions[run_name][name + "_score"] = row_scores
        del model
        gc.collect()
    for run_name in runs:
        predictions[run_name].to_parquet(output / (run_name + "_predictions.parquet"))
        row_predictions[run_name].to_parquet(output / (run_name + "_row_predictions.parquet"))
    evaluation = {}
    for run_name, frame in runs.items():
        target = document_truth(frame)
        target.to_parquet(output / (run_name + "_truth.parquet"))
        prediction = predictions[run_name]
        if not target.index.equals(prediction.index):
            raise AssertionError("Stress predictions/truth differ")
        evaluation[run_name] = {"rows": len(frame), "documents": len(target),
            "positive_rows": int(frame.is_fraud.sum()), "positive_documents": int(target.is_fraud.sum()),
            "model_metrics": {name: metrics(target.is_fraud, prediction[name + "_score"], thresholds[name]) for name in CANDIDATES}}
        if run_name == "fraud_3":
            scenarios = []
            for label, part in frame.loc[frame.is_fraud].groupby("Label", sort=True):
                ids = part.document_id.unique()
                detected = int(prediction.loc[ids, selected + "_flag"].sum())
                scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": detected,
                    "recall": detected / len(ids), "positive_source_rows": len(part)})
            evaluation[run_name]["scenario_recall"] = scenarios
    baseline_metric = dict(baseline["results"]["document"])
    baseline_metric["records"] = sum(baseline_metric[k] for k in ("tp", "fp", "fn", "tn"))
    baseline_metric["precision_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fp"])
    baseline_metric["recall_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fn"])
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None, "real_company_recall": None, "system2_used": False,
        "scope_note": "SAP ERPsim: geniş kaynak alanları ve hesap bağlamı; geliştirme OOF ve önceden görülmüş koşuda stres.",
        "publisher": "https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/",
        "paper": "https://arxiv.org/abs/2206.04460", "limitations": LIMITATIONS,
        "protocol": {key: plan[key] for key in ("evaluation_status", "primary_unit", "folds", "model_selection", "threshold_selection", "feature_fit", "row_training", "pooling", "promotion_gate")},
        "resume_metadata": plan["resume_metadata"],
        "development": {"rows": len(dev), "documents": len(truth), "positive_rows": int(dev.is_fraud.sum()),
                        "positive_documents": int(truth.is_fraud.sum()), "runs": DEVELOPMENT, "folds": summaries},
        "candidates": CANDIDATES, "selected_model": selected, "thresholds": thresholds, "oof_metrics": selections,
        "learner_specs": SPECS, "promotion_eligible": bool(eligible), "prior_oof": prior,
        "test": evaluation["fraud_3"], "normal_stress": evaluation["normal_1"],
        "baseline": {"selected_model": baseline["development"]["selected"]["document"], "document_metrics": baseline_metric,
                     "note": "Earlier advanced model; same reused stress run/development documents."},
        "timing_seconds": timing, "environment": plan["environment"], "row_schema": context.schema()["row"],
        "document_schema": context.schema()["document"], "account_schema": account.schema()}
    return finish(root, output, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_source_v3_complete"))
    parser.add_argument("--partial", type=Path, default=Path("outputs/erpsim_source_v3"))
    args = parser.parse_args()
    result = run(args.root, args.root / args.output if not args.output.is_absolute() else args.output,
                 args.root / args.partial if not args.partial.is_absolute() else args.partial)
    print(result["analysis_id"], flush=True)
