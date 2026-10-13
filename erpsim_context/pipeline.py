"""OOF document development followed by a frozen, already-seen ERPsim run."""
from __future__ import annotations
import argparse
import gc
import importlib.metadata
import json
import platform
import time
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.model_selection import StratifiedKFold
from anomaly_recognition.integrity import bind_files, sha256, write_json
from erp_benchmark.pipeline import load_run
from .documents import document_inputs, document_truth, schema
from .features import ContextFeatures, feature_schema
from .integrity import finish, verify
from .models import CANDIDATES, DocumentModel, release, TABICL_CONTEXT_LIMIT

VERSION = "erpsim_context_v1"
DEVELOPMENT = ["normal_2", "fraud_1", "fraud_2"]
ARCHIVE_SHA = "63541679ce87dc6240a73f8e91e8c8cab0111c015e8e6545e912d2d672e0f53b"
CHECKPOINT_SHA = "bdc7dbd5e4ff21f8f0456fcf90c6b7cdf72dbea960f2d05b19bec19f9b3d4ed0"
CHECKPOINT = "data/erpsim/checkpoints/tabicl-classifier-v2-20260212.ckpt"
CODE = ["erpsim_context/__init__.py", "erpsim_context/features.py", "erpsim_context/documents.py",
        "erpsim_context/models.py", "erpsim_context/pipeline.py", "erpsim_context/integrity.py",
        "erp_benchmark/pipeline.py", "erp_benchmark/ingest.py", "anomaly_recognition/integrity.py"]
LIMITATIONS = [
    "Yayıncı etiketleri SAP ERPsim oyun simülasyonuna aittir; gerçek şirket uzman etiketleri değildir.",
    "Geliştirmede yalnız 18 pozitif belge vardır. OOF sonuçları model ve eşik seçimi için kullanılmıştır; bağımsız başarı ölçümü değildir.",
    "fraud_3 önceki deneylerde görülmüştür. Bu deney yeni kör test başarısı veya üretim başarısı iddia etmez.",
    "normal_1, geliştirmedeki fraud_1 ile aynı katılımcı grubundan negatif stres koşusudur.",
    "Tam belge bağlamı kullanılır; belge tamamlanmadan her satırı gerçek zamanda değerlendirme protokolü değildir.",
    "Bir belge alarmı o belgenin tüm satırlarının hileli olduğu anlamına gelmez. Mevzuat ihlali bu etiketlerle ölçülemez.",
    "TabICL yalnız eğitim bağlamında en fazla 2048 belge kullanır; değerlendirmedeki bütün belgeler korunur.",
]


def interval(success, total):
    if not total:
        return None
    z = 1.959963984540054
    p = success / total
    den = 1 + z * z / total
    center = (p + z * z / (2 * total)) / den
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / den
    return [float(max(0, center - half)), float(min(1, center + half))]


def metrics(y, scores, threshold):
    y, scores = np.asarray(y, dtype=bool), np.asarray(scores, dtype=float)
    if len(y) != len(scores) or not np.isfinite(scores).all():
        raise ValueError("Invalid metric inputs")
    flag = scores >= threshold
    tp, fp = int((y & flag).sum()), int((~y & flag).sum())
    fn, tn = int((y & ~flag).sum()), int((~y & ~flag).sum())
    return dict(records=len(y), tp=tp, fp=fp, fn=fn, tn=tn, alarms=tp + fp,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / (tp + fn) if tp + fn else None,
        f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        average_precision=float(average_precision_score(y, scores)) if y.any() else None,
        precision_interval95=interval(tp, tp + fp), recall_interval95=interval(tp, tp + fn))


def operating_point(y, scores):
    y = np.asarray(y, dtype=int)
    if set(y) != {0, 1} or not np.isfinite(scores).all():
        raise ValueError("OOF selection requires both classes and finite scores")
    p, r, thresholds = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    eligible = (p >= .9) & (r >= .9) & (r * y.sum() >= 3 - 1e-8)
    candidates = np.flatnonzero(eligible) if eligible.any() else np.arange(len(thresholds))
    chosen = candidates[np.lexsort((thresholds[candidates], p[candidates], f1[candidates]))[-1]]
    threshold = float(thresholds[chosen])
    return threshold, {**metrics(y, scores, threshold), "both_90_targets_met": bool(eligible.any()),
        "strategy": "Both precision and recall >=.90, min 3 TP; else max OOF F1; ties precision then threshold. Development selection only."}


def folds(truth):
    assignment = np.full(len(truth), -1, dtype=int)
    for i, (_, val) in enumerate(StratifiedKFold(n_splits=3, shuffle=True, random_state=42).split(truth, truth.is_fraud)):
        assignment[val] = i
    if (assignment < 0).any() or len(set(truth.index)) != len(truth):
        raise ValueError("Document folds do not cover unique documents")
    return assignment


def verified_source(root):
    archive = root / "data/erpsim/raw/erp_fraud_data.zip"
    if sha256(archive) != ARCHIVE_SHA:
        raise ValueError("ERPsim archive differs from the locally pinned source")
    import hashlib
    names = [*DEVELOPMENT, "fraud_3", "normal_1"]
    with zipfile.ZipFile(archive) as zipped:
        for name in [*(name + ".csv" for name in names), "column_information.csv"]:
            member = "erp_fraud_data/joint_datasets/" + name
            digest = hashlib.sha256()
            with zipped.open(member) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != sha256(root / "data/erpsim/raw" / name):
                raise ValueError("ERPsim CSV differs from archive member: " + name)
    if sha256(root / CHECKPOINT) != CHECKPOINT_SHA:
        raise ValueError("TabICL checkpoint differs from published LFS SHA256")
    return ["data/erpsim/raw/erp_fraud_data.zip", "data/erpsim/raw/column_information.csv",
            "data/erpsim/raw/manifest.json", "data/erpsim/raw/joint_README.txt", "data/erpsim/raw/raw_README.txt",
            *("data/erpsim/raw/" + name + ".csv" for name in names), CHECKPOINT,
            "data/erpsim/checkpoints/source_metadata.json", "outputs/erpsim_advanced/benchmark.json"]


def environment():
    names = ["numpy", "pandas", "scikit-learn", "catboost", "lightgbm", "joblib", "tabicl", "torch", "einops", "psutil"]
    import tabicl
    package = Path(tabicl.__file__).parent
    return {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name) for name in names},
            "tabicl_python_sha256": {str(path.relative_to(package)).replace("\\", "/"): sha256(path)
                                    for path in sorted(package.rglob("*.py"))}}


def run(root, output):
    root, output = root.resolve(), output.resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete experiment; choose a new output version")
    sources = verified_source(root)
    dev = pd.concat([load_run(root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    truth = document_truth(dev)
    assignment = folds(truth)
    plan = {"version": VERSION, "seed": 42, "candidates": CANDIDATES, "development_runs": DEVELOPMENT,
        "primary_unit": "run-qualified document, positive iff any source row has a publisher fraud label",
        "evaluation_status": "development_OOF_and_reused_run_stress_after_previous_test_seen",
        "folds": 3, "threshold_selection": "Both P/R >=.90 with min 3TP, otherwise max OOF F1; precision/threshold tie break",
        "model_selection": "OOF target_met, F1, average_precision, precision, name; no test outcomes",
        "feature_fit": "Within each training fold, peer references from entirely negative training documents only",
        "tabicl_context_limit": TABICL_CONTEXT_LIMIT, "evaluation_filter": "All documents and source rows retained",
        "row_schema": feature_schema(), "document_schema": schema(), "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, CODE), "source_sha256": bind_files(root, sources), "environment": environment()}
    output.mkdir(parents=True)
    write_json(output / "plan.json", plan)
    pd.DataFrame({"document_id": truth.index, "fold": assignment}).to_parquet(output / "folds.parquet", index=False)
    truth.to_parquet(output / "development_truth.parquet")
    oof = pd.DataFrame(index=truth.index, columns=CANDIDATES, dtype=float)
    summaries, timing = [], {}
    for fold in range(3):
        train_ids, val_ids = truth.index[assignment != fold], truth.index[assignment == fold]
        if set(train_ids) & set(val_ids):
            raise AssertionError("A document crosses folds")
        train = dev.loc[dev.document_id.isin(train_ids)].reset_index(drop=True)
        val = dev.loc[dev.document_id.isin(val_ids)].reset_index(drop=True)
        normal_ids = truth.loc[train_ids].index[~truth.loc[train_ids].is_fraud]
        features = ContextFeatures().fit(train.loc[train.document_id.isin(normal_ids)])
        x = document_inputs(train, features.transform(train))
        v = document_inputs(val, features.transform(val))
        y = truth.loc[x.index].is_fraud.astype(int).to_numpy()
        joblib.dump(features, output / f"fold_{fold}_features.joblib", compress=3)
        summaries.append(dict(fold=fold, train_documents=len(x), validation_documents=len(v),
            train_positive_documents=int(y.sum()), validation_positive_documents=int(truth.loc[v.index].is_fraud.sum()),
            train_rows=len(train), validation_rows=len(val), train_positive_rows=int(train.is_fraud.sum()),
            validation_positive_rows=int(val.is_fraud.sum()),
            train_run_rows=train.record_id.str.split(":").str[0].value_counts().to_dict(),
            validation_run_rows=val.record_id.str.split(":").str[0].value_counts().to_dict()))
        for name in CANDIDATES:
            start = time.monotonic()
            print(f"ERPsim fold {fold}: {name}, train {len(x)}, held-out {len(v)} documents", flush=True)
            model = DocumentModel(name, root / CHECKPOINT).fit(x, y)
            oof.loc[v.index, name] = model.scores(v)
            model.save(output / f"fold_{fold}_{name}.joblib")
            timing[f"fold_{fold}_{name}"] = time.monotonic() - start
            release(model)
            del model
            gc.collect()
    if not np.isfinite(oof.to_numpy()).all():
        raise ValueError("Every document must have one finite OOF score for each model")
    oof.to_parquet(output / "oof_scores.parquet")
    thresholds, selections = {}, {}
    for name in CANDIDATES:
        thresholds[name], selections[name] = operating_point(truth.is_fraud, oof[name].to_numpy())
    selected = max(CANDIDATES, key=lambda name: (selections[name]["both_90_targets_met"],
        selections[name]["f1"] or 0, selections[name]["average_precision"] or 0,
        selections[name]["precision"] or 0, name))
    print(f"OOF selected {selected}; F1 {selections[selected]['f1']:.4f}; final refit begins", flush=True)
    features = ContextFeatures().fit(dev.loc[dev.document_id.isin(truth.index[~truth.is_fraud])])
    joblib.dump(features, output / "final_features.joblib", compress=3)
    x = document_inputs(dev, features.transform(dev))
    x.to_parquet(output / "development_features.parquet")
    for name in CANDIDATES:
        start = time.monotonic()
        print(f"ERPsim final: {name}, {len(x)} documents", flush=True)
        model = DocumentModel(name, root / CHECKPOINT).fit(x, truth.loc[x.index].is_fraud.astype(int))
        model.save(output / f"final_{name}.joblib")
        release(model)
        del model
        gc.collect()
        timing["final_fit_" + name] = time.monotonic() - start
    model_files = [path.name for path in output.glob("*.joblib")]
    freeze = {**plan, "selected_model": selected, "thresholds": thresholds, "oof_selections": selections,
        "model_sha256": bind_files(output, model_files),
        "development_sha256": bind_files(output, ["folds.parquet", "development_truth.parquet", "oof_scores.parquet", "development_features.parquet"])}
    write_json(output / "freeze.json", freeze)
    # Evaluation runs are not parsed until all choices and fitted models are bound.
    runs, inputs, predictions = {}, {}, {}
    for run_name in ("fraud_3", "normal_1"):
        frame = load_run(root / "data/erpsim/raw", run_name)[0]
        if set(frame.document_id) & set(truth.index):
            raise AssertionError("Evaluation documents overlap development IDs")
        runs[run_name] = frame
        inputs[run_name] = document_inputs(frame, features.transform(frame))
        inputs[run_name].to_parquet(output / (run_name + "_features.parquet"))
        predictions[run_name] = pd.DataFrame(index=inputs[run_name].index)
    for name in CANDIDATES:
        print(f"ERPsim evaluation: {name}, all documents", flush=True)
        model = joblib.load(output / f"final_{name}.joblib")
        for run_name in runs:
            scores = model.scores(inputs[run_name])
            predictions[run_name][name + "_score"] = scores
            predictions[run_name][name + "_flag"] = scores >= thresholds[name]
        release(model)
        del model
        gc.collect()
    for run_name, prediction in predictions.items():
        prediction.to_parquet(output / (run_name + "_predictions.parquet"))
    # Join outcomes only after the separate prediction files exist.
    evaluation = {}
    for run_name, frame in runs.items():
        target = document_truth(frame)
        target.to_parquet(output / (run_name + "_truth.parquet"))
        prediction = predictions[run_name]
        if not target.index.equals(prediction.index):
            raise AssertionError("Prediction/truth document alignment differs")
        evaluation[run_name] = {"rows": len(frame), "documents": len(target),
            "positive_rows": int(frame.is_fraud.sum()), "positive_documents": int(target.is_fraud.sum()),
            "model_metrics": {name: metrics(target.is_fraud, prediction[name + "_score"], thresholds[name]) for name in CANDIDATES}}
        if run_name == "fraud_3":
            scenarios = []
            positive = frame.loc[frame.is_fraud]
            for label, part in positive.groupby("Label", sort=True):
                ids = part.document_id.unique()
                found = int(prediction.loc[ids, selected + "_flag"].sum())
                scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": found,
                                  "recall": found / len(ids), "positive_source_rows": len(part)})
            evaluation[run_name]["scenario_recall"] = scenarios
            signatures = pd.util.hash_pandas_object(inputs[run_name], index=False).to_numpy()
            dev_signatures = pd.util.hash_pandas_object(x, index=False).to_numpy()
            seen = np.isin(signatures, dev_signatures)
            evaluation[run_name]["feature_overlap"] = {"exact_seen_documents": int(seen.sum()),
                "exact_seen_positive_documents": int(target.is_fraud.to_numpy()[seen].sum()),
                "novel_documents": int((~seen).sum()),
                "novel_selected_metrics": metrics(target.is_fraud.to_numpy()[~seen],
                    prediction[selected + "_score"].to_numpy()[~seen], thresholds[selected])}
    baseline = json.loads((root / "outputs/erpsim_advanced/benchmark.json").read_text())
    baseline_metric = dict(baseline["results"]["document"])
    baseline_metric["records"] = sum(baseline_metric[k] for k in ("tp", "fp", "fn", "tn"))
    baseline_metric["precision_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fp"])
    baseline_metric["recall_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fn"])
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None, "real_company_recall": None, "system2_used": False,
        "scope_note": "SAP ERPsim yayıncı etiketleri: geliştirme OOF + önceden görülmüş koşuda belge bazlı stres değerlendirmesi.",
        "publisher": "https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/",
        "paper": "https://arxiv.org/abs/2206.04460", "limitations": LIMITATIONS,
        "protocol": {key: plan[key] for key in ("evaluation_status", "primary_unit", "folds", "model_selection", "threshold_selection", "feature_fit", "tabicl_context_limit")},
        "development": {"rows": len(dev), "documents": len(truth), "positive_rows": int(dev.is_fraud.sum()),
            "positive_documents": int(truth.is_fraud.sum()), "runs": DEVELOPMENT, "folds": summaries},
        "candidates": CANDIDATES, "selected_model": selected, "thresholds": thresholds, "oof_metrics": selections,
        "test": evaluation["fraud_3"], "normal_stress": evaluation["normal_1"],
        "baseline": {"selected_model": baseline["development"]["selected"]["document"], "document_metrics": baseline_metric,
                     "note": "Earlier advanced experiment; same reused run and development pool, different features/models."},
        "timing_seconds": timing, "environment": plan["environment"], "row_schema": feature_schema(), "document_schema": schema()}
    files = [path.name for path in output.iterdir() if path.is_file()]
    return finish(root, output, report, files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_context_v1"))
    args = parser.parse_args()
    result = run(args.root, args.root / args.output if not args.output.is_absolute() else args.output)
    print(result["analysis_id"], flush=True)
