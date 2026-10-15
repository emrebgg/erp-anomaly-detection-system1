"""Prespecified temporal card-payment benchmark, separate from ERP outcomes."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erpsim_context.integrity_v2 import read
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS, DocumentLearner
from .ingest import obtain, load_data
from .integrity import verify
from .metrics import evaluate, operating_point
from .splits import FEATURE_COLUMNS, split_data

VERSION = "real_card_payments_temporal_v1"
OUTPUT = "outputs/card_payments_v1"
CODE = ["payment_benchmark/" + name for name in (
    "__init__.py", "ingest.py", "splits.py", "metrics.py", "integrity.py", "pipeline.py")]
CODE += ["anomaly_recognition/integrity.py", "erpsim_context/integrity_v2.py",
         "erpsim_context/models_v5.py", "erpsim_context/models_v2.py"]
PROTOCOL = {
    "training": "Time <86400 seconds; validation 86400<=Time<129600; final test Time>=129600",
    "duplicate_control": "Exact V1..V28+Amount groups; remove earlier-window rows if group appears later; keep ALL final-test rows",
    "predictors": "Only 28 anonymized PCA components and Amount; no Time, Class, source row ID or flag",
    "candidate_family": "Five unchanged V5 estimator parameter sets; train-only class weights and category handling; all numeric here",
    "selection": "Validation both90(min10TP), F1, AP, precision, name; fallback maxF1 is not a passing gate",
    "threshold": "Validation P/R>=.90 min10TP else maxF1; ties precision then higher threshold; >= decision",
    "final_model": "No train+validation refit; evaluate the same trained model and frozen validation cutoff",
    "test_use": "Source counts and split adequacy audited before training; no test predictions/threshold metrics until freeze",
}
LIMITATIONS = [
    "Bu anonim gerçek kart işlemi veri setidir; ERP muhasebe veya Türk mevzuatı başarısı değildir.",
    "Kaynak Eylül 2013'te iki güne aittir; güncel veya uzun dönem dağılım değişimini temsil etmez.",
    "Kart/müşteri kimlikleri yoktur; tam girdi tekrarlarının ayrılması müşteri bazında bağımsızlık kanıtlamaz.",
    "Çevrimdışı tekrar temizliği daha sonraki etiketsiz girdi kimliklerini kullanır; gerçek zamanlı akış protokolü değildir.",
    "PCA dönüşümü yayıncı tarafından sağlanır; hangi örneklerle kurulduğu ve özgün iş alanları doğrulanamaz.",
    "Beş aday ve eşik doğrulamada seçilir; doğrulama ölçümü iyimser olabilir. Test sonucu seçim için kullanılmaz.",
    "Kart etiketi yayıncının sahtecilik hedefidir; bağımsız uzman veya hukuki kararın bu prototipte yeniden doğrulanması değildir.",
    "Skor kalibre edilmiş olasılık değildir; katkılar anonim bileşenleri açıklar, iş gerekçesi veya nedensellik sağlamaz.",
]


def choose(results):
    if set(results) != set(CANDIDATES):
        raise ValueError("All fixed card candidates require validation results")
    return max(CANDIDATES, key=lambda name: (results[name]["both_90_targets_met"], results[name]["f1"] or 0,
        results[name]["average_precision"] or 0, results[name]["precision"] or 0, name))


def check_dependencies(root, plan):
    for section in ("code_sha256", "source_sha256"):
        if bind_files(root, list(plan[section])) != plan[section]:
            raise ValueError("Payment experiment dependency changed: " + section)


def atomic_json(path, payload):
    temporary = path.with_suffix(path.suffix + ".tmp")
    write_json(temporary, payload)
    temporary.replace(path)


def inputs(output, frames, state):
    if "inputs" in state:
        registered = state["inputs"]
        if bind_files(output, list(registered)) != registered:
            raise ValueError("Payment input checkpoint differs")
        for name, frame in frames.items():
            pd.testing.assert_frame_equal(pd.read_parquet(output / name), frame, check_dtype=False)
        return
    if any((output / name).exists() for name in frames):
        raise ValueError("Preserve unregistered payment inputs")
    for name, frame in frames.items():
        frame.to_parquet(output / name)
    state["inputs"] = bind_files(output, list(frames))
    atomic_json(output / "progress.json", state)


def fit(name, x, target, output, state):
    path = output / ("final_" + name + ".joblib")
    input_hashes = bind_files(output, ["train_features.parquet", "train_truth.parquet"])
    if name in state:
        saved = state[name]
        if saved["inputs"] != input_hashes or sha256(path) != saved["model_sha256"]:
            raise ValueError("Payment model checkpoint differs: " + name)
        return joblib.load(path)
    if path.exists():
        raise ValueError("Preserve unregistered payment model: " + name)
    started = time.monotonic()
    model = DocumentLearner(name, []).fit(x, target)
    temporary = path.with_suffix(".joblib.tmp")
    model.save(temporary)
    temporary.replace(path)
    state[name] = {"model_sha256": sha256(path), "inputs": input_hashes,
        "training_rows": len(x), "training_positives": int(target.sum()), "seconds": time.monotonic() - started}
    atomic_json(output / "progress.json", state)
    return model


def run(root, output=None):
    root = Path(root).resolve()
    output = root / OUTPUT if output is None else Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()) and not (output / "plan.json").exists():
        raise ValueError("Preserve unregistered payment output")
    source = obtain(root)
    source_paths = [source.relative_to(root).as_posix(), (source.parent / "source_metadata.json").relative_to(root).as_posix()]
    plan = {"version": VERSION, "protocol": PROTOCOL, "candidates": CANDIDATES,
        "model_parameters": PARAMETERS, "feature_columns": list(FEATURE_COLUMNS), "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, CODE), "source_sha256": bind_files(root, source_paths),
        "environment": {"python": platform.python_version(), "system": platform.system(),
            "packages": {name: importlib.metadata.version(name) for name in (
                "numpy", "pandas", "scikit-learn", "scipy", "catboost", "lightgbm", "xgboost", "pyarrow", "joblib", "requests")}}}
    if (output / "plan.json").exists() and read(output / "plan.json") != plan:
        raise ValueError("Payment partial plan differs")
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "plan.json", plan)
    state = read(output / "progress.json") if (output / "progress.json").exists() else {}
    frame = load_data(source)
    assignment, groups, summary = split_data(frame)
    train, validation = frame.loc[assignment.eq("train")], frame.loc[assignment.eq("validation")]
    train_x, val_x = train.loc[:, FEATURE_COLUMNS], validation.loc[:, FEATURE_COLUMNS]
    print("Card split preflight: " + str(summary), flush=True)
    if not (output / "freeze.json").exists():
        inputs(output, {"train_features.parquet": train_x, "train_truth.parquet": train[["Class"]],
            "validation_features.parquet": val_x, "validation_truth.parquet": validation[["Class"]],
            "splits.parquet": pd.DataFrame({"split": assignment, "group": groups})}, state)
        predictions = pd.DataFrame(index=validation.index)
        thresholds, validation_metrics = {}, {}
        for name in CANDIDATES:
            print("Card training: " + name, flush=True)
            model = fit(name, train_x, train.Class, output, state)
            scores = model.scores(val_x)
            thresholds[name], validation_metrics[name] = operating_point(validation.Class, scores)
            predictions[name + "_score"] = scores
            predictions[name + "_flag"] = scores >= thresholds[name]
            del model
        selected = choose(validation_metrics)
        predictions.to_parquet(output / "validation_predictions.parquet")
        selection = {"selected_model": selected, "thresholds": thresholds, "validation_metrics": validation_metrics}
        write_json(output / "validation_selection.json", selection)
        frozen = {**plan, **selection, "split_summary": summary, "fitted_classifiers": len(CANDIDATES),
            "model_sha256": bind_files(output, sorted(p.name for p in output.glob("*.joblib"))),
            "development_sha256": bind_files(output, sorted(p.name for p in output.glob("*.parquet")))}
        check_dependencies(root, plan)
        write_json(output / "freeze.json", frozen)
    else:
        frozen = read(output / "freeze.json")
        if any(frozen.get(key) != value for key, value in plan.items()):
            raise ValueError("Payment freeze differs from plan")
        for section in ("model_sha256", "development_sha256"):
            if bind_files(output, list(frozen[section])) != frozen[section]:
                raise ValueError("Frozen payment artifacts differ")
    # First test predictions occur only after model parameters and cutoff freeze.
    test = frame.loc[assignment.eq("test")]
    test_x = test.loc[:, FEATURE_COLUMNS]
    predictions = pd.DataFrame(index=test.index)
    results = {}
    for name in CANDIDATES:
        model = joblib.load(output / ("final_" + name + ".joblib"))
        scores = model.scores(test_x)
        predictions[name + "_score"] = scores
        predictions[name + "_flag"] = scores >= frozen["thresholds"][name]
        results[name] = evaluate(test.Class, scores, frozen["thresholds"][name])
        del model
    test_x.to_parquet(output / "test_features.parquet")
    test[["Time", "Class"]].to_parquet(output / "test_truth.parquet")
    predictions.to_parquet(output / "test_predictions.parquet")
    check_dependencies(root, plan)
    identity = hashlib.sha256(json_bytes(frozen)).hexdigest()
    report = {**frozen, "analysis_id": identity, "evaluation_kind": "external_publisher_labels_real_card_transactions",
        "erp_performance": None, "legal_compliance": None, "system2_used": False,
        "test_metrics": results, "target_met_on_test": results[frozen["selected_model"]]["both_90_targets_met"]}
    write_json(output / "report.json", report)
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": identity,
        "files": bind_files(output, sorted(p.name for p in output.iterdir() if p.is_file()))})
    (output / "manifest.sha256").write_bytes((sha256(output / "manifest.json") + "\n").encode("ascii"))
    return verify(root, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = run(args.root)
    print({"selected": result["selected_model"], "test": result["test_metrics"][result["selected_model"]]}, flush=True)
