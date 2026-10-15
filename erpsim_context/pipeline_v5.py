"""Fixed native-missing document learner comparison on frozen source references.

All new classifiers are trained on development folds. Previously seen stress
data enter scoring only after the full configuration, models and choices freeze.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erp_benchmark.pipeline import load_run
from .documents import document_truth
from .fusion_v4 import align
from .integrity_v2 import read, verify
from .models_v5 import CANDIDATES, PARAMETERS, DocumentLearner
from .pipeline import DEVELOPMENT, folds, interval, metrics, operating_point
from .pipeline_v3 import CODE as PARENT_CODE

VERSION = "erpsim_learners_v5"
PARENT = "outputs/erpsim_source_v3_complete"
CODE = sorted(set(PARENT_CODE + ["erpsim_context/fusion_v4.py",
    "erpsim_context/models_v5.py", "erpsim_context/pipeline_v5.py"]))
SPECS = {name: ("document", False, PARAMETERS[name]["engine"]) for name in CANDIDATES}
PROTOCOL = {
    "evaluation_status": "DEV OOF selection and previously seen run stress; not a blind test",
    "primary_unit": "run-qualified complete document; positive iff any source row has a publisher fraud label",
    "folds": 3,
    "model_selection": "OOF both90 target, F1, AP, precision, name; five fixed learners, no stress choices",
    "threshold_selection": "Both P/R >=.90 min3TP else max OOF F1; precision/threshold ties; >= flag",
    "feature_fit": "Frozen v3 fold-specific normal-only references; final normal-only reference on all DEV; no new reference fit",
    "row_training": "Document labels only; all documents retained, no negative downsampling, training-only category encoders",
    "pooling": "Document classifiers; no row pooling or learned score fusion",
    "promotion_gate": "Selected OOF F1/AP/TP must each be >= prior oldadvanced OOF selection",
}
LIMITATIONS = [
    "Yayıncı etiketleri SAP ERPsim oyun simülasyonuna aittir; gerçek şirket veya Türk mevzuatı doğrulaması değildir.",
    "Yalnız 18 pozitif geliştirme belgesi vardır; her doğrulama katında altı pozitif bulunur. OOF seçimi bağımsız başarı ölçümü değildir.",
    "fraud_3 önceden görülmüştür; yeniden kullanılan stres koşusu yeni kör test değildir.",
    "normal_1, geliştirmedeki fraud_1 ile aynı katılımcı grubundandır; bağımsız şirket yanlış alarm oranını ölçmez.",
    "Yeni beş aday aynı geliştirme verisinde karşılaştırılır; önceki deneylerle birlikte seçim iyimserliği artabilir.",
    "Skorlar kalibre edilmiş hile olasılıkları değildir. Sınıf ağırlıkları precision/recall dengesini değiştirebilir.",
    "Tam belge ve kaynak kategori bağlamı kullanılır; gerçek zamanlı veya yeni şirket/kimliklerde aktarım doğrulanmamıştır.",
    "Belge alarmı bütün satırların hileli olduğu anlamına gelmez; gösterilen özellikler nedensel veya hukuki gerekçe değildir.",
]


def parent_binding(root):
    output = root / PARENT
    report = verify(root, output)
    if report["version"] != "erpsim_source_v3":
        raise ValueError("Unexpected source feature parent")
    freeze = read(output / "freeze.json")
    dependencies = dict(freeze["source_sha256"])
    for name, digest in freeze["code_sha256"].items():
        if name in dependencies and dependencies[name] != digest:
            raise ValueError("Parent dependency hashes disagree")
        dependencies[name] = digest
    manifest = read(output / "manifest.json")
    sources = [PARENT + "/" + name for name in manifest["files"]]
    sources += [PARENT + "/manifest.json", PARENT + "/manifest.sha256", *dependencies]
    return {"v3": {"analysis_id": report["analysis_id"], "output": PARENT,
                    "dependencies_sha256": dependencies}}, sorted(set(sources))


def select(selections):
    if set(selections) != set(CANDIDATES):
        raise ValueError("Every fixed v5 candidate must have an OOF result")
    return max(CANDIDATES, key=lambda name: (selections[name]["both_90_targets_met"],
        selections[name]["f1"] or 0, selections[name]["average_precision"] or 0,
        selections[name]["precision"] or 0, name))


def document_inputs(context, frame, expected):
    data = context.document_inputs(frame)
    data = align(data, expected, "v5 document features")
    schema = context.schema()["document"]
    if list(data.columns) != schema["categorical"] + schema["numeric"]:
        raise ValueError("Frozen source document schema changed")
    return data


def fit_model(name, data, target, output, prefix, timing, fits):
    if isinstance(target, pd.Series) and not target.index.equals(data.index):
        raise ValueError("Document training targets are not aligned to inputs")
    started = time.monotonic()
    # The explicit SourceFeatures schema is passed through attrs, never inferred
    # from validation values or from numeric source identifiers.
    categorical = data.attrs["categorical"]
    key = prefix + "_" + name
    state_path = output / "fit_progress.json"
    state = read(state_path) if state_path.exists() else {}
    path = output / f"{key}.joblib"
    input_path = output / ("development_document_context_features.parquet" if prefix == "final"
                           else f"{prefix}_training_features.parquet")
    target_digest = hashlib.sha256(np.asarray(target, dtype=np.int8).tobytes()).hexdigest()
    if key in state:
        saved = state[key]
        if (not path.is_file() or sha256(path) != saved["model_sha256"]
                or sha256(input_path) != saved["input_sha256"] or target_digest != saved["target_sha256"]):
            raise ValueError("Partial fit checkpoint differs: " + key)
        model = joblib.load(path)
        if (model.name != name or model.columns != list(data.columns) or model.categorical != categorical
                or model.training_rows != len(data) or model.training_positives != int(np.asarray(target).sum())):
            raise ValueError("Partial fit checkpoint schema differs: " + key)
        timing[key] = saved["seconds"]
        fits.append(saved["fit"])
        return model
    if path.exists():
        raise ValueError("Preserve unregistered partial model; use a new output: " + key)
    model = DocumentLearner(name, categorical).fit(data, target)
    staged = output / f"{key}.joblib.tmp"
    model.save(staged)
    staged.replace(path)
    timing[key] = time.monotonic() - started
    record = {"stage": prefix, "candidate": name, "training_documents": model.training_rows,
              "positive_documents": model.training_positives, "feature_schema": model.feature_schema}
    fits.append(record)
    state[key] = {"model_sha256": sha256(path), "input_sha256": sha256(input_path),
                  "target_sha256": target_digest, "seconds": timing[key], "fit": record}
    staged_state = output / "fit_progress.json.tmp"
    write_json(staged_state, state)
    staged_state.replace(state_path)
    return model


def finish(root, output, report):
    freeze = read(output / "freeze.json")
    for section in ("code_sha256", "source_sha256"):
        for name, expected in freeze[section].items():
            if sha256(root / name) != expected:
                raise ValueError("Experiment input changed while running: " + name)
    report = {**report, "analysis_id": hashlib.sha256(json_bytes(freeze)).hexdigest()}
    write_json(output / "report.json", report)
    names = sorted(p.name for p in output.iterdir() if p.is_file())
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": report["analysis_id"],
                                         "files": bind_files(output, names)})
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="ascii")
    return verify(root, output)


def check_partial(root, output, plan):
    for section in ("code_sha256", "source_sha256"):
        for name, expected in plan[section].items():
            if sha256(root / name) != expected:
                raise ValueError("Partial experiment input changed: " + name)
    if plan["model_parameters"] != PARAMETERS or plan["candidates"] != CANDIDATES:
        raise ValueError("Partial experiment family differs")
    if (output / "freeze.json").exists():
        frozen = read(output / "freeze.json")
        for key, value in plan.items():
            if frozen.get(key) != value:
                raise ValueError("Partial freeze differs from plan: " + key)
        for section in ("model_sha256", "development_sha256"):
            for name, expected in frozen[section].items():
                if sha256(output / name) != expected:
                    raise ValueError("Partial frozen artifact changed: " + name)
        return frozen
    return None


def save_features(data, path):
    if path.exists():
        cached = pd.read_parquet(path)
        pd.testing.assert_frame_equal(data, cached, check_dtype=False, rtol=0, atol=1e-12)
        return
    data.to_parquet(path)


def run(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    existing_plan = read(output / "plan.json") if (output / "plan.json").exists() else None
    if existing_plan is not None:
        frozen = check_partial(root, output, existing_plan)
        if frozen is not None:
            return evaluate(root, output, frozen)
    elif output.exists() and any(output.iterdir()):
        raise ValueError("Partial experiment lacks a plan; preserve it and use a new output version")
    parents, sources = parent_binding(root)
    sources += ["outputs/erpsim_fusion_v4/development_selection.json", "outputs/erpsim_advanced/benchmark.json"]
    plan = {"version": VERSION, "seed": 42, "candidates": CANDIDATES, "learner_specs": SPECS,
        "model_parameters": PARAMETERS, **PROTOCOL, "development_runs": DEVELOPMENT,
        "numeric_missing": "Native numeric NaN; categorical missing token; zero values preserved",
        "new_classifier_fits": 20, "parent_analyses": parents, "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, CODE), "source_sha256": bind_files(root, sorted(set(sources))),
        "environment": {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "catboost", "lightgbm", "xgboost", "joblib")}}}
    output.mkdir(parents=True, exist_ok=True)
    if existing_plan is not None and existing_plan != plan:
        raise ValueError("Partial experiment plan differs; preserve it and use a new output")
    if existing_plan is None:
        write_json(output / "plan.json", plan)
    dev = pd.concat([load_run(root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    truth = document_truth(dev)
    inherited_truth = read_truth(root / PARENT / "development_truth.parquet")
    pd.testing.assert_frame_equal(truth, inherited_truth)
    assignment = folds(truth)
    inherited_folds = pd.read_parquet(root / PARENT / "folds.parquet").set_index("document_id").reindex(truth.index)
    if not np.array_equal(inherited_folds["fold"], assignment):
        raise ValueError("Parent document folds differ")
    truth.to_parquet(output / "development_truth.parquet")
    pd.DataFrame({"document_id": truth.index, "fold": assignment}).to_parquet(output / "folds.parquet", index=False)
    oof = pd.DataFrame(index=truth.index, columns=CANDIDATES, dtype=float)
    summaries, fits, timing = [], [], {}
    for fold in range(3):
        train_ids, validation_ids = truth.index[assignment != fold], truth.index[assignment == fold]
        train = dev.loc[dev.document_id.isin(train_ids)].reset_index(drop=True)
        validation = dev.loc[dev.document_id.isin(validation_ids)].reset_index(drop=True)
        if set(train.document_id) & set(validation.document_id):
            raise ValueError("A development document crosses folds")
        context, _account = joblib.load(root / PARENT / f"fold_{fold}_features.joblib")
        schema = context.schema()["document"]
        x = document_inputs(context, train, train_ids)
        v = document_inputs(context, validation, validation_ids)
        x.attrs["categorical"] = list(schema["categorical"])
        save_features(x, output / f"fold_{fold}_training_features.parquet")
        save_features(v, output / f"fold_{fold}_validation_features.parquet")
        summaries.append({"fold": fold, "train_documents": len(train_ids), "validation_documents": len(validation_ids),
            "train_positive_documents": int(truth.loc[train_ids].is_fraud.sum()),
            "validation_positive_documents": int(truth.loc[validation_ids].is_fraud.sum())})
        for name in CANDIDATES:
            print(f"ERPsim v5 fold {fold}: {name}", flush=True)
            model = fit_model(name, x, truth.loc[train_ids].is_fraud.astype(int), output, f"fold_{fold}", timing, fits)
            oof.loc[validation_ids, name] = model.scores(v)
            del model
            gc.collect()
        del x, v
    if not np.isfinite(oof.to_numpy()).all():
        raise ValueError("Every document requires finite OOF scores")
    oof.to_parquet(output / "oof_scores.parquet")
    thresholds, selections = {}, {}
    for name in CANDIDATES:
        thresholds[name], selections[name] = operating_point(truth.is_fraud, oof[name].to_numpy())
    selected = select(selections)
    baseline = read(root / "outputs/erpsim_advanced/benchmark.json")
    prior = baseline["development"]["metrics"]["document"][baseline["development"]["selected"]["document"]]
    chosen = selections[selected]
    eligible = all(chosen[key] >= prior[key] for key in ("f1", "average_precision", "tp"))
    choice = {"selected_model": selected, "thresholds": thresholds, "oof_metrics": selections,
              "promotion_eligible": bool(eligible), "prior_oof": prior}
    write_json(output / "development_selection.json", choice)
    print(f"V5 OOF selected {selected}: {chosen}; gate {eligible}", flush=True)
    context, _account = joblib.load(root / PARENT / "final_features.joblib")
    schema = context.schema()["document"]
    x = document_inputs(context, dev, truth.index)
    cached = pd.read_parquet(root / PARENT / "development_document_context_features.parquet")
    pd.testing.assert_frame_equal(x, align(cached, truth.index), check_dtype=False, rtol=0, atol=1e-12)
    x.attrs["categorical"] = list(schema["categorical"])
    save_features(x, output / "development_document_context_features.parquet")
    for name in CANDIDATES:
        print(f"ERPsim v5 final: {name}", flush=True)
        model = fit_model(name, x, truth.is_fraud.astype(int), output, "final", timing, fits)
        del model
        gc.collect()
    write_json(output / "fit_audit.json", fits)
    freeze = {**plan, "selected_model": selected, "thresholds": thresholds, "oof_selections": selections,
        "promotion_eligible": bool(eligible), "prior_oof": prior, "document_schema": schema,
        "development": {"rows": len(dev), "documents": len(truth), "positive_rows": int(dev.is_fraud.sum()),
            "positive_documents": int(truth.is_fraud.sum()), "runs": DEVELOPMENT, "folds": summaries},
        "timing_seconds": timing,
        "fitted_classifiers": fits, "model_sha256": bind_files(output, [p.name for p in output.glob("*.joblib")]),
        "development_sha256": bind_files(output, [p.name for p in output.glob("*.parquet")])}
    write_json(output / "freeze.json", freeze)
    return evaluate(root, output, freeze)


def evaluate(root, output, freeze):
    # Resuming after freeze verifies and reuses all completed models. No fit,
    # feature-reference change, model selection or threshold tuning occurs here.
    check_partial(root, output, read(output / "plan.json"))
    selected, thresholds = freeze["selected_model"], freeze["thresholds"]
    fits, parents = freeze["fitted_classifiers"], freeze["parent_analyses"]
    context, _account = joblib.load(root / PARENT / "final_features.joblib")
    schema = freeze["document_schema"]
    choice = {"selected_model": selected, "thresholds": thresholds, "oof_metrics": freeze["oof_selections"],
              "promotion_eligible": freeze["promotion_eligible"], "prior_oof": freeze["prior_oof"]}
    baseline = read(root / "outputs/erpsim_advanced/benchmark.json")
    truth = read_truth(output / "development_truth.parquet")
    evaluation = {}
    for run_name in ("fraud_3", "normal_1"):
        print(f"ERPsim v5 stress: {run_name}", flush=True)
        frame = load_run(root / "data/erpsim/raw", run_name)[0]
        target = document_truth(frame)
        if set(target.index) & set(truth.index):
            raise ValueError("Stress documents overlap development")
        inputs = document_inputs(context, frame, target.index)
        inputs.to_parquet(output / f"{run_name}_document_context_features.parquet")
        predictions = pd.DataFrame(index=target.index)
        for name in CANDIDATES:
            model = joblib.load(output / f"final_{name}.joblib")
            predictions[name + "_score"] = model.scores(inputs)
            predictions[name + "_flag"] = predictions[name + "_score"] >= thresholds[name]
            del model
        predictions.to_parquet(output / f"{run_name}_predictions.parquet")
        target.to_parquet(output / f"{run_name}_truth.parquet")
        evaluation[run_name] = {"rows": len(frame), "documents": len(target), "positive_rows": int(frame.is_fraud.sum()),
            "positive_documents": int(target.is_fraud.sum()),
            "model_metrics": {name: metrics(target.is_fraud, predictions[name + "_score"], thresholds[name]) for name in CANDIDATES}}
        if run_name == "fraud_3":
            scenarios = []
            for label, part in frame.loc[frame.is_fraud].groupby("Label", sort=True):
                ids = part.document_id.unique()
                detected = int(predictions.loc[ids, selected + "_flag"].sum())
                scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": detected,
                    "recall": detected / len(ids), "positive_source_rows": len(part)})
            evaluation[run_name]["scenario_recall"] = scenarios
    baseline_metric = dict(baseline["results"]["document"])
    baseline_metric["records"] = sum(baseline_metric[k] for k in ("tp", "fp", "fn", "tn"))
    baseline_metric["precision_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fp"])
    baseline_metric["recall_interval95"] = interval(baseline_metric["tp"], baseline_metric["tp"] + baseline_metric["fn"])
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None, "real_company_recall": None, "system2_used": False,
        "scope_note": "SAP ERPsim: yerel eksik değer işleme ve sınıf ağırlıklarıyla beş sabit belge öğrenicisi.",
        "publisher": "https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/",
        "paper": "https://arxiv.org/abs/2206.04460", "limitations": LIMITATIONS, "protocol": PROTOCOL,
        "development": freeze["development"],
        "candidates": CANDIDATES, **choice, "learner_specs": SPECS, "model_parameters": PARAMETERS,
        "document_schema": schema, "new_classifier_fits": len(fits), "fitted_classifiers": fits,
        "parent_analyses": parents, "test": evaluation["fraud_3"], "normal_stress": evaluation["normal_1"],
        "baseline": {"selected_model": baseline["development"]["selected"]["document"], "document_metrics": baseline_metric,
            "note": "Earlier advanced model; same reused stress run/development documents."},
        "timing_seconds": freeze["timing_seconds"], "environment": freeze["environment"]}
    return finish(root, output, report)


def read_truth(path):
    truth = pd.read_parquet(path)
    truth["positive_scenarios"] = truth.positive_scenarios.map(list)
    return truth


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_learners_v5"))
    args = parser.parse_args()
    print(run(args.root, args.output)["analysis_id"], flush=True)
