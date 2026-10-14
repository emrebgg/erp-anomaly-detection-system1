"""Fixed DEV-selected fusion of verified ERPsim v2/v3 classifiers."""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erp_benchmark.pipeline import load_run
from .documents import document_truth
from .fusion_v4 import PARENTS, MEMBERS, SPECS, CANDIDATES, FusionRules, align, component_frame, select
from .integrity_v2 import read, verify
from .pipeline import DEVELOPMENT, folds, metrics, operating_point
from . import pipeline_v2, pipeline_v3

VERSION = "erpsim_fusion_v4"
PROTOCOLS = {"v2": pipeline_v2, "v3": pipeline_v3}
CODE = sorted(set(pipeline_v2.CODE + pipeline_v3.CODE + [
    "erpsim_context/fusion_v4.py", "erpsim_context/pipeline_fusion_v4.py"]))
LIMITATIONS = [
    "Yayıncı etiketleri SAP ERPsim simülasyonuna aittir; gerçek şirket hilesi veya Türk mevzuatı doğrulaması değildir.",
    "Yalnız 18 pozitif geliştirme belgesi vardır. OOF hem aday hem eşik seçimine kullanılır; bağımsız başarı ölçümü değildir.",
    "12 yeni sabit birleşimin geliştirmede karşılaştırılması seçim iyimserliğini artırabilir.",
    "fraud_3 önceki deneylerde görülmüştür; bu koşunun yeniden kullanılması kör test veya üretim başarısı değildir.",
    "normal_1 geliştirmedeki fraud_1 ile aynı katılımcı grubundandır; başka şirket yanlış alarm oranını ölçmez.",
    "Sınıf ağırlıklı model skorları kalibre edilmiş hile olasılıkları değildir. Maksimum birleşim yanlış alarmları artırabilir.",
    "Tamamlanmış belge bağlamı kullanılır; belge tamamlanmadan anlık tespit veya şirketler arası aktarım doğrulanmamıştır.",
    "Birleşim yeni bağımsız kanıt üretmez; aynı kaynak alanlarına bakan modellerin sayısal skorlarını birleştirir.",
    "Belge alarmı bütün satırların hileli olduğu anlamına gelmez; model girdileri nedensel veya hukuki gerekçe değildir.",
]


def parent_bindings(root):
    identities, sources = {}, []
    dependencies = {}
    for version, relative in PARENTS.items():
        output = root / relative
        report = verify(root, output)
        if report["version"] != {"v2": "erpsim_account_v2", "v3": "erpsim_source_v3"}[version]:
            raise ValueError("Unexpected parent experiment")
        freeze = read(output / "freeze.json")
        declared = {**freeze["source_sha256"], **freeze["code_sha256"]}
        for name, digest in declared.items():
            if name in dependencies and dependencies[name] != digest:
                raise ValueError("Parent input provenance differs: " + name)
            dependencies[name] = digest
        identities[version] = {"analysis_id": report["analysis_id"], "output": relative,
                               "dependencies_sha256": declared}
        manifest = read(output / "manifest.json")
        sources.extend(relative + "/" + name for name in manifest["files"])
        sources.extend([relative + "/manifest.json", relative + "/manifest.sha256"])
    return identities, sorted(set([*sources, *dependencies]))


def check_truth(actual, expected, description):
    actual = align(actual, expected.index, description).copy()
    actual["positive_scenarios"] = actual.positive_scenarios.map(list)
    for field in ("is_fraud", "source_rows", "positive_source_rows", "positive_scenarios"):
        if not actual[field].equals(expected[field]):
            raise ValueError(description + " source targets differ: " + field)


def development_inputs(root):
    dev = pd.concat([load_run(root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    truth = document_truth(dev)
    assignment = folds(truth)
    parent_scores = {}
    for version, relative in PARENTS.items():
        output = root / relative
        check_truth(pd.read_parquet(output / "development_truth.parquet"), truth, version)
        stored = pd.read_parquet(output / "folds.parquet")
        if stored.document_id.duplicated().any():
            raise ValueError("Duplicate parent fold IDs")
        aligned = align(stored.set_index("document_id"), truth.index, version + " folds")
        if not np.array_equal(aligned["fold"].to_numpy(), assignment):
            raise ValueError("Parent fold assignments differ from fixed seed-42 split")
        parent_scores[version] = pd.read_parquet(output / "oof_scores.parquet")
    return dev, truth, assignment, component_frame(parent_scores, truth.index)


def parent_components(root, frame, *, fold=None):
    """Replay frozen classifiers with their own fitted references; never fit."""
    truth_index = pd.Index(sorted(frame.document_id.unique()), name="document_id")
    parent_scores = {}
    comparisons = []
    for version, relative in PARENTS.items():
        protocol = PROTOCOLS[version]
        output = root / relative
        prefix = "final" if fold is None else f"fold_{fold}"
        context, account = joblib.load(output / (prefix + "_features.joblib"))
        inputs = protocol.make_inputs(frame, context, account)
        scores = pd.DataFrame(index=truth_index)
        requested = [member.split("::", 1)[1] for member in MEMBERS if member.startswith(version + "::")]
        for candidate in requested:
            name = candidate[:-4] if candidate.endswith("_max") else candidate
            spec = protocol.SPECS[name]
            model = joblib.load(output / (prefix + "_" + name + ".joblib"))
            pooled, _ = protocol.score_candidates(frame, inputs, model, name, spec)
            observed = pooled[candidate].reindex(truth_index)
            if observed.isna().any():
                raise ValueError("Parent replay dropped documents")
            scores[candidate] = observed
            comparisons.append({"parent": version, "classifier": name, "unit": spec[0], "documents": len(observed)})
            del model
        parent_scores[version] = scores
        del context, account, inputs
        gc.collect()
    return component_frame(parent_scores, truth_index), comparisons


def replay_development(root, dev, truth, assignment, cached):
    replayed = pd.DataFrame(index=truth.index, columns=MEMBERS, dtype=float)
    records = []
    for fold in range(3):
        print(f"Fusion v4: replay development fold {fold}", flush=True)
        ids = truth.index[assignment == fold]
        validation = dev.loc[dev.document_id.isin(ids)].reset_index(drop=True)
        scores, models = parent_components(root, validation, fold=fold)
        scores = align(scores, ids, "held-out replay")
        expected = cached.loc[ids]
        max_diff = float(np.max(np.abs(scores.to_numpy() - expected.to_numpy()), initial=0))
        if not np.allclose(scores.to_numpy(), expected.to_numpy(), rtol=0, atol=1e-12):
            raise ValueError("Parent OOF scores differ from held-out model replay")
        replayed.loc[ids] = scores
        records.append({"fold": fold, "validation_documents": len(ids), "classifiers": models,
                        "max_abs_difference": max_diff, "matched": True})
    if not np.isfinite(replayed.to_numpy()).all():
        raise ValueError("Development replay is incomplete")
    return replayed, records


def stress_inputs(root, run_name):
    return load_run(root / "data/erpsim/raw", run_name)[0]


def finish(root, output, report):
    freeze = read(output / "freeze.json")
    for section in ("code_sha256", "source_sha256"):
        if any(sha256(root / name) != digest for name, digest in freeze[section].items()):
            raise ValueError("Fusion inputs changed during experiment")
    report = {**report, "analysis_id": hashlib.sha256(json_bytes(freeze)).hexdigest()}
    write_json(output / "report.json", report)
    files = sorted(path.name for path in output.iterdir() if path.is_file())
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": report["analysis_id"],
                                        "files": bind_files(output, files)})
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="ascii")
    return verify(root, output)


def run(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve interrupted fusion run; choose a new output version")
    parents, sources = parent_bindings(root)
    sources.append("outputs/erpsim_advanced/benchmark.json")
    scout_path = root / "outputs/erpsim_fusion_dev_scout.json"
    preflight = {"status": "Fixed formulas; no learned weights or stress choices"}
    if scout_path.is_file():
        sources.append("outputs/erpsim_fusion_dev_scout.json")
        preflight = {"status": "Same prespecified family evaluated in a DEV-only scout before full replay; unchanged formulas",
                     "sha256": sha256(scout_path), "path": "outputs/erpsim_fusion_dev_scout.json"}
    source_hashes = bind_files(root, sources)
    for info in parents.values():
        if any(source_hashes[name] != digest for name, digest in info.get("dependencies_sha256", {}).items()):
            raise ValueError("Parent input changed before the new plan was recorded")
    plan = {"version": VERSION, "candidates": CANDIDATES, "fusion_specs": SPECS, "parent_analyses": parents,
        "development_runs": DEVELOPMENT, "seed": 42, "folds": 3,
        "primary_unit": "run-qualified complete document; positive iff any source row has a publisher fraud label",
        "evaluation_status": "DEV OOF selection and previously seen run stress; not a blind test",
        "model_selection": "OOF both90 target, F1, AP, precision, name; fixed family, no stress choices",
        "threshold_selection": "Both P/R >=.90 min3TP else max OOF F1; precision/threshold ties; >= flag",
        "feature_fit": "No new fit. Each parent's fold-specific normal-only references are replayed on held-out documents",
        "pooling": "Each row parent uses its frozen maximum pooling; fixed mean/max fusion across complete document scores",
        "promotion_gate": "Selected OOF F1/AP/TP must each be >= prior oldadvanced OOF selection",
        "fusion_calibration": "Uncalibrated score fusion, not a fraud probability; no learned weights",
        "parent_replay": "All five required classifiers across all three held-out folds; atol1e-12, no reference/model refit",
        "new_classifier_fits": 0, "development_preflight": preflight, "limitations": LIMITATIONS,
        "code_sha256": bind_files(root, CODE), "source_sha256": source_hashes,
        "environment": {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "catboost", "joblib")}}}
    output.mkdir(parents=True)
    write_json(output / "plan.json", plan)
    dev, truth, assignment, cached = development_inputs(root)
    components, replay = replay_development(root, dev, truth, assignment, cached)
    rules = FusionRules()
    oof = rules.transform(components)
    truth.to_parquet(output / "development_truth.parquet")
    pd.DataFrame({"document_id": truth.index, "fold": assignment}).to_parquet(output / "folds.parquet", index=False)
    components.to_parquet(output / "development_components.parquet")
    oof.to_parquet(output / "oof_scores.parquet")
    write_json(output / "development_replay.json", {"folds": replay, "classifiers_replayed": 15, "passed": True})
    thresholds, selections = {}, {}
    for candidate in CANDIDATES:
        thresholds[candidate], selections[candidate] = operating_point(truth.is_fraud, oof[candidate].to_numpy())
    selected = select(selections)
    baseline = read(root / "outputs/erpsim_advanced/benchmark.json")
    prior = baseline["development"]["metrics"]["document"][baseline["development"]["selected"]["document"]]
    chosen = selections[selected]
    eligible = all(chosen[key] >= prior[key] for key in ("f1", "average_precision", "tp"))
    print(f"Fusion selected {selected}: {chosen}; gate {eligible}", flush=True)
    choice = {"selected_model": selected, "thresholds": thresholds, "oof_metrics": selections,
              "promotion_eligible": bool(eligible), "prior_oof": prior}
    write_json(output / "development_selection.json", choice)
    joblib.dump(rules, output / "fusion_spec.joblib", compress=3)
    freeze = {**plan, "selected_model": selected, "thresholds": thresholds, "oof_selections": selections,
        "prior_oof": prior, "promotion_eligible": bool(eligible), "development_replay": replay,
        "model_sha256": bind_files(output, ["fusion_spec.joblib"]),
        "development_sha256": bind_files(output, [p.name for p in output.iterdir() if p.suffix == ".parquet"])}
    write_json(output / "freeze.json", freeze)
    # Only after the complete choice/configuration is frozen do stress scoring and labels enter evaluation.
    evaluations = {}
    for run_name in ("fraud_3", "normal_1"):
        print(f"Fusion v4: final parent replay on {run_name}", flush=True)
        frame = stress_inputs(root, run_name)
        if set(frame.document_id) & set(truth.index):
            raise ValueError("Stress documents overlap development")
        target = document_truth(frame)
        values, _ = parent_components(root, frame)
        values = align(values, target.index, "stress components")
        scores = rules.transform(values)
        predictions = pd.DataFrame(index=target.index)
        for candidate in CANDIDATES:
            predictions[candidate + "_score"] = scores[candidate]
            predictions[candidate + "_flag"] = scores[candidate] >= thresholds[candidate]
        # Independently compare every component with its immutable parent final predictions.
        parent_predictions = {version: pd.read_parquet(root / relative / (run_name + "_predictions.parquet"))
                              for version, relative in PARENTS.items()}
        expected = component_frame(parent_predictions, target.index, suffix="_score")
        if not np.allclose(values.to_numpy(), expected.to_numpy(), rtol=0, atol=1e-12):
            raise ValueError("Final parent component replay differs from stored parent predictions")
        values.to_parquet(output / (run_name + "_components.parquet"))
        predictions.to_parquet(output / (run_name + "_predictions.parquet"))
        target.to_parquet(output / (run_name + "_truth.parquet"))
        evaluations[run_name] = {"rows": len(frame), "documents": len(target), "positive_rows": int(frame.is_fraud.sum()),
            "positive_documents": int(target.is_fraud.sum()),
            "model_metrics": {name: metrics(target.is_fraud, scores[name], thresholds[name]) for name in CANDIDATES}}
        if run_name == "fraud_3":
            scenarios = []
            for label, part in frame.loc[frame.is_fraud].groupby("Label", sort=True):
                ids = part.document_id.unique()
                detected = int(predictions.loc[ids, selected + "_flag"].sum())
                scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": detected,
                    "recall": detected / len(ids), "positive_source_rows": len(part)})
            evaluations[run_name]["scenario_recall"] = scenarios
    report = {"version": VERSION, "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None, "real_company_recall": None, "system2_used": False,
        "scope_note": "SAP ERPsim: hesap ve kaynak belge/satır modellerinin sabit skor birleşimi; araştırma karşılaştırması.",
        "publisher": "https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/",
        "paper": "https://arxiv.org/abs/2206.04460", "limitations": LIMITATIONS,
        "protocol": {key: plan[key] for key in ("evaluation_status", "primary_unit", "folds", "model_selection",
                    "threshold_selection", "feature_fit", "pooling", "promotion_gate", "fusion_calibration", "parent_replay")},
        "development": {"rows": len(dev), "documents": len(truth), "positive_rows": int(dev.is_fraud.sum()),
            "positive_documents": int(truth.is_fraud.sum()), "runs": DEVELOPMENT,
            "folds": [{"fold": f, "train_documents": int((assignment != f).sum()), "validation_documents": int((assignment == f).sum()),
                       "train_positive_documents": int(truth.is_fraud.to_numpy()[assignment != f].sum()),
                       "validation_positive_documents": int(truth.is_fraud.to_numpy()[assignment == f].sum())} for f in range(3)]},
        **choice, "candidates": CANDIDATES, "fusion_specs": SPECS, "parent_analyses": parents,
        "development_replay": replay, "new_classifier_fits": 0, "development_preflight": preflight,
        "test": evaluations["fraud_3"], "normal_stress": evaluations["normal_1"],
        "baseline": read(root / PARENTS["v3"] / "report.json")["baseline"], "environment": plan["environment"]}
    return finish(root, output, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_fusion_v4"))
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else args.root / args.output
    print(run(args.root, output)["analysis_id"], flush=True)
