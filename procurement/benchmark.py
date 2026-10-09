"""Evaluate controlled event mutations of real traces, with document/time separation."""
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, RobustScaler
from sklearn.ensemble import IsolationForest
from xgboost import XGBClassifier, DMatrix
from lightgbm import LGBMClassifier
from sales_audit.detector import evaluate, tune_threshold
from .analysis import extract, ReferenceContext, NUMERIC, CATEGORICAL, RULES, AFTER, BEFORE, PO, GR, IR, CI


def split_documents(frame):
    bounds = frame.groupby("purchase_document").agg(start=("start", "min"), end=("end", "max"))
    a = pd.Timestamp("2018-08-01", tz="UTC")
    b = pd.Timestamp("2018-11-01", tz="UTC")
    end = pd.Timestamp("2019-02-01", tz="UTC")
    masks = {"train": (bounds.start >= pd.Timestamp("2017-01-01", tz="UTC")) & (bounds.end < a),
             "validation": (bounds.start >= a) & (bounds.end < b),
             "test": (bounds.start >= b) & (bounds.end < end)}
    result = {name: frame[frame.purchase_document.isin(bounds.index[mask])].copy() for name, mask in masks.items()}
    assigned = set().union(*(set(f.purchase_document) for f in result.values()))
    summary = {name: {"cases": len(f), "documents": int(f.purchase_document.nunique()),
                      "first_event": f.start.min().isoformat(), "last_event": f.end.max().isoformat()} for name, f in result.items()}
    summary["purged"] = {"cases": int((~frame.purchase_document.isin(assigned)).sum()),
                         "reason": "Documents spanning a split boundary or outside the chosen observation windows."}
    if min(len(v) for v in result.values()) < 100:
        raise ValueError("Ayrık zaman pencerelerinde yeterli kalem bulunamadı.")
    assert result["train"].end.max() < result["validation"].start.min()
    assert result["validation"].end.max() < result["test"].start.min()
    return result, summary


def reference_candidates(frame):
    # Reference-consistent, not expert-confirmed normal.
    return frame[frame.item_category.isin([AFTER, BEFORE]) & frame.control_eligible & ~frame.control_flag
                 & frame.po_count.eq(1) & frame.goods_count.eq(1) & frame.invoice_count.eq(1)
                 & frame.clear_count.eq(1) & ~frame.time_tie_core
                 & (frame.first_po < frame.first_goods) & (frame.first_po < frame.first_invoice)
                 & (frame.first_clear > frame.first_goods) & (frame.first_clear > frame.first_invoice)
                 & frame.snapshot_spread_ratio.lt(.001)].copy()


def mutate_partition(base_cases, base_events, phase, seed, maximum):
    rng = np.random.default_rng(seed)
    selected = base_cases.sample(min(maximum, len(base_cases)), random_state=seed).copy()
    if len(selected) < 50:
        raise ValueError(f"{phase}: kontrollü deney için yeterli uygun gerçek iz bulunamadı.")
    selected_ids = set(selected.case_id)
    source_events = base_events[base_events.case_id.isin(selected_ids)]
    by_case = {key: val for key, val in source_events.groupby("case_id", sort=False)}
    rows, logs, labels = [], [], []
    chosen_positive = set(rng.choice(len(selected), max(1, len(selected) // 4), replace=False))
    for index, (_, row) in enumerate(selected.iterrows()):
        origin = row.case_id
        record = row.copy()
        record["case_id"] = f"{phase}:{origin}"
        log = by_case[origin].copy()
        scenario = "reference_consistent"
        if index in chosen_positive:
            options = ["remove_goods_receipt", "clear_before_invoice"]
            if row.item_category == AFTER:
                options.append("invoice_before_goods_receipt")
            # A held-out mutation tests more than the exact training corruption templates.
            if phase == "test" and rng.random() < .25:
                scenario = "remove_invoice_receipt_unseen"
                log = log[log.activity.ne(IR)].copy()
            else:
                scenario = str(rng.choice(options))
                if scenario == "remove_goods_receipt":
                    log = log[log.activity.ne(GR)].copy()
                elif scenario == "clear_before_invoice":
                    earlier = min(row.first_invoice, row.first_goods)
                    new_time = row.first_po + (earlier - row.first_po) * float(rng.uniform(.2, .8))
                    log.loc[log.activity.eq(CI), "timestamp"] = new_time
                elif scenario == "invoice_before_goods_receipt":
                    new_time = row.first_po + (row.first_goods - row.first_po) * float(rng.uniform(.2, .8))
                    log.loc[log.activity.eq(IR), "timestamp"] = new_time
        log["case_id"] = record.case_id
        log["event_id"] = phase + ":" + log.event_id
        rows.append(record)
        logs.append(log)
        labels.append({"case_id": record.case_id, "source_case_id": origin,
                       "purchase_document": row.purchase_document, "is_injected": int(index in chosen_positive),
                       "scenario": scenario})
    # Only case metadata enters extract; derived rule fields from the baseline are discarded.
    raw_fields = ["case_id", "purchase_document", "item", "item_type", "item_category", "company", "vendor",
                  "vendor_name", "source_system", "spend_area", "sub_spend_area", "spend_classification",
                  "document_type", "goods_receipt_required", "gr_based_invoice"]
    mutated_cases = pd.DataFrame(rows)[raw_fields]
    mutated_events = pd.concat(logs, ignore_index=True)
    features, sorted_events = extract(mutated_cases, mutated_events)
    label_frame = pd.DataFrame(labels).set_index("case_id").loc[features.case_id].reset_index()
    return features, sorted_events, label_frame


def scores_from(bundle, frame):
    context_frame = bundle["context"].transform(frame)
    matrix = bundle["preprocessor"].transform(context_frame[NUMERIC + CATEGORICAL])
    scores = {name: -model.score_samples(matrix) if name == "isolation_forest" else model.predict_proba(matrix)[:, 1]
              for name, model in bundle["models"].items()}
    return scores, context_frame, matrix


def shap_for(bundle, frame):
    _, _, matrix = scores_from(bundle, frame)
    values = bundle["models"]["xgboost"].get_booster().predict(DMatrix(matrix), pred_contribs=True)[0]
    names = bundle["preprocessor"].get_feature_names_out()
    strongest = np.argsort(np.abs(values[:-1]))[::-1][:8]
    return [{"feature": str(names[i]), "contribution_log_odds": float(values[i]),
             "feature_value": float(matrix[0, i])} for i in strongest], float(values[-1])


def benchmark(frame, original_events, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    for filename in ["laya_benchmark.json", "laya_predictions.csv"]:
        (output / filename).unlink(missing_ok=True)
    splits, split_summary = split_documents(frame)
    context = ReferenceContext().fit(splits["train"])
    prepared_train = context.transform(splits["train"])
    preprocessor = ColumnTransformer([
        ("numeric", RobustScaler(), NUMERIC),
        ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL)])
    preprocessor.fit(prepared_train[NUMERIC + CATEGORICAL])
    training_sample = prepared_train.sample(min(50000, len(prepared_train)), random_state=42)
    iso = IsolationForest(n_estimators=250, max_samples=512, random_state=42, n_jobs=2)
    iso.fit(preprocessor.transform(training_sample[NUMERIC + CATEGORICAL]))
    print(f"Isolation Forest: {len(training_sample):,} değiştirilmemiş eğitim kalemi", flush=True)
    mutations = {}
    for name, limit, seed in [("train", 4000, 42), ("validation", 1200, 43), ("test", 2400, 44)]:
        candidates = reference_candidates(splits[name])
        print(f"{name}: {len(candidates):,} referans-tutarlı iz", flush=True)
        mutations[name] = mutate_partition(candidates, original_events, name, seed, limit)
        mutation_frame, mutation_events, labels = mutations[name]
        mutation_frame.to_parquet(output / f"{name}_experiment_cases.parquet", index=False)
        mutation_events.to_parquet(output / f"{name}_experiment_events.parquet", index=False)
        labels.to_csv(output / f"{name}_experiment_labels.csv", index=False)
    xtrain = preprocessor.transform(context.transform(mutations["train"][0])[NUMERIC + CATEGORICAL])
    ytrain = mutations["train"][2].is_injected.to_numpy()
    models = {"isolation_forest": iso,
        "xgboost": XGBClassifier(n_estimators=180, max_depth=3, learning_rate=.05, subsample=.85,
                                  colsample_bytree=.85, scale_pos_weight=3, random_state=42, n_jobs=2),
        "lightgbm": LGBMClassifier(n_estimators=180, max_depth=3, num_leaves=7, learning_rate=.05,
                                    class_weight="balanced", random_state=42, n_jobs=2, verbosity=-1)}
    for name in ["xgboost", "lightgbm"]:
        models[name].fit(xtrain, ytrain)
    bundle = {"context": context, "preprocessor": preprocessor, "models": models, "thresholds": {},
              "if_reference_scores": None, "features": NUMERIC + CATEGORICAL}
    original_validation_scores = scores_from(bundle, splits["validation"])[0]["isolation_forest"]
    bundle["if_reference_scores"] = np.sort(original_validation_scores)
    bundle["thresholds"]["isolation_forest"] = float(np.quantile(original_validation_scores, .98))
    val_scores = scores_from(bundle, mutations["validation"][0])[0]
    test_scores = scores_from(bundle, mutations["test"][0])[0]
    metrics, selection = {}, {"isolation_forest": {"strategy": "98th percentile of unchanged validation scores; review budget, not precision calibration"}}
    yval = mutations["validation"][2].is_injected.to_numpy()
    ytest = mutations["test"][2].is_injected.to_numpy()
    for name in ["xgboost", "lightgbm"]:
        bundle["thresholds"][name], selection[name] = tune_threshold(yval, val_scores[name])
    for name in models:
        metrics[name] = evaluate(ytest, test_scores[name], bundle["thresholds"][name])
    # The operational budget threshold and a labelled validation experiment answer different questions.
    metrics["isolation_forest_budget"] = metrics["isolation_forest"]
    experiment_if_threshold, if_selection = tune_threshold(yval, val_scores["isolation_forest"])
    metrics["isolation_forest"] = evaluate(ytest, test_scores["isolation_forest"], experiment_if_threshold)
    bundle["experiment_thresholds"] = {**bundle["thresholds"], "isolation_forest": experiment_if_threshold}
    selection["isolation_forest_experiment"] = if_selection
    rules = mutations["test"][0].control_flag.to_numpy(dtype=float)
    metrics["process_controls"] = evaluate(ytest, rules, .5)
    hybrid = (rules > 0) | (test_scores["xgboost"] >= bundle["thresholds"]["xgboost"])
    metrics["hybrid_controls_xgboost"] = evaluate(ytest, hybrid.astype(float), .5)
    per_scenario = []
    target = mutations["test"][2]
    for scenario, indices in target.groupby("scenario").groups.items():
        idx = np.array(list(indices))
        entry = {"scenario": scenario, "cases": len(idx)}
        for name, values in test_scores.items():
            entry[f"{name}_flagged"] = int((values[idx] >= bundle["experiment_thresholds"][name]).sum())
        entry["process_controls_flagged"] = int(rules[idx].sum())
        per_scenario.append(entry)
    # Label columns remain separate; all model features are listed to make this inspectable.
    experiment_predictions = target.copy()
    for name, score in test_scores.items():
        experiment_predictions[f"{name}_score"] = score
    experiment_predictions["control_flag"] = rules.astype(bool)
    experiment_predictions.to_csv(output / "experiment_predictions.csv", index=False)
    report = {"evaluation_kind": "controlled_event_mutations_on_reference_consistent_real_traces",
        "seed": 42, "splits": split_summary, "metrics": metrics, "threshold_selection": selection,
        "thresholds": bundle["thresholds"], "experiment_thresholds": bundle["experiment_thresholds"], "per_scenario": per_scenario,
        "experiment_counts": {k: {"cases": len(v[2]), "injected": int(v[2].is_injected.sum())} for k, v in mutations.items()},
        "model_training": {"isolation_forest": "unchanged real training cases; no labels",
                           "xgboost_lightgbm": "controlled mutations of real training traces; labels describe edits, not fraud"},
        "features": NUMERIC + CATEGORICAL, "rule_flags_used_as_features": False,
        "laya_status": "not_run_on_bpi2019", "real_log_precision_recall": None,
        "limitations": ["Reference-consistent traces are not expert-verified normal transactions.",
                        "Metrics describe injected event corruptions, not actual fraud or Turkish legal violations.",
                        "Controls and mutation definitions overlap: a perfect controls score is a mechanism check, not discovery evidence.",
                        "Test includes a held-out remove-invoice mutation; original and edited cases cannot cross document/time splits.",
                        "Snapshots are not invoice line amounts: multi-invoice three-way monetary matching is not claimed."]}
    (output / "benchmark.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    joblib.dump(bundle, output / "models.joblib")
    print(json.dumps(metrics, indent=2), flush=True)
    return bundle, report


def apply_models(bundle, frame):
    scores, contextualized, _ = scores_from(bundle, frame)
    contextualized["supervised_scope"] = (contextualized.item_category.isin([AFTER, BEFORE])
        & contextualized.po_count.eq(1) & contextualized.clear_count.eq(1)
        & contextualized.goods_count.le(1) & contextualized.invoice_count.le(1)
        & contextualized.rework_count.eq(0))
    for name, values in scores.items():
        contextualized[f"{name}_score"] = values
        contextualized[f"{name}_flag"] = values >= bundle["thresholds"][name]
        if name != "isolation_forest":
            contextualized[f"{name}_flag"] &= contextualized.supervised_scope
    reference = bundle["if_reference_scores"]
    contextualized["if_percentile"] = np.searchsorted(reference, scores["isolation_forest"], side="right") / len(reference) * 100
    contextualized["review_flag"] = contextualized.control_flag | contextualized.isolation_forest_flag
    contextualized["priority"] = contextualized.control_count * 100 + contextualized.if_percentile * .3
    return contextualized


def laya_benchmark(output: Path, limit=200):
    import os
    import time
    os.environ.setdefault("USE_TF", "0")
    import torch
    import laya
    question = {"review": {"type": "choice", "instructions": "Satın alma olaylarının işlem türüne göre sırası tutarlı mı?",
        "criteria": {"A": "Tutarsız: gerekli mal kabul ya da fatura girişi eksik, kapatma bu olaylardan önce veya GR tabanlı akışta fatura girişi mal kabulden önce.",
                     "B": "Tutarlı: kapatmadan önce gerekli kayıtlar var; invoice-before-GR akışında erken fatura girişi normaldir."}}}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    agent = laya.load("convaiinnovations/laya-multilingual", device=device)
    score_sets, label_sets, id_sets, runtimes = {}, {}, {}, {}
    for phase in ["validation", "test"]:
        cases = pd.read_parquet(output / f"{phase}_experiment_cases.parquet").iloc[:limit]
        events = pd.read_parquet(output / f"{phase}_experiment_events.parquet")
        labels = pd.read_csv(output / f"{phase}_experiment_labels.csv").set_index("case_id").loc[cases.case_id]
        groups = {k: v for k, v in events.groupby("case_id") if k in set(cases.case_id)}
        states = []
        for r in cases.itertuples():
            log = groups[r.case_id].sort_values(["timestamp", "source_order"])
            states.append({"işlem_türü": r.item_category,
                "kural": "3-way: kapatma için mal kabul ve fatura girişi gerekir. invoice-after-GR: fatura girişi mal kabulden sonra. invoice-before-GR: fatura girişi mal kabulden önce olabilir, fakat kapatma mal kabulden sonra olmalı.",
                "olaylar": log[["activity", "timestamp"]].astype(str).to_dict("records")})
        results = []
        start = time.perf_counter()
        for i in range(0, len(states), 8):
            results.extend(agent.predict_batch(states[i:i + 8], question, batch_size=8))
            print(f"Laya {phase}: {min(i+8, len(states))}/{len(states)}", flush=True)
        runtimes[phase] = time.perf_counter() - start
        score_sets[phase] = np.array([v["answers"]["review"]["probabilities"]["A"] for v in results])
        label_sets[phase] = labels.is_injected.to_numpy()
        id_sets[phase] = cases.case_id.tolist()
    threshold, selection = tune_threshold(label_sets["validation"], score_sets["validation"])
    base = json.loads((output / "benchmark.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(output / "experiment_predictions.csv").set_index("case_id").loc[id_sets["test"]]
    comparators = {name: evaluate(label_sets["test"], predictions[f"{name}_score"].to_numpy(), cutoff)
                   for name, cutoff in base["experiment_thresholds"].items()}
    comparators["process_controls"] = evaluate(label_sets["test"], predictions.control_flag.to_numpy(dtype=float), .5)
    report = {"model": "convaiinnovations/laya-multilingual", "laya_version": laya.__version__, "device": device,
              "evaluation_kind": base["evaluation_kind"], "test_cases": len(id_sets["test"]),
              "threshold": threshold, "threshold_selection": selection,
              "metrics": evaluate(label_sets["test"], score_sets["test"], threshold),
              "same_subset_baselines": comparators, "inference_seconds": runtimes, "question": question,
              "real_log_accuracy_claimed": False, "probability_calibration": "not_performed"}
    (output / "laya_benchmark.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame({"case_id": id_sets["test"], "score": score_sets["test"]}).to_csv(output / "laya_predictions.csv", index=False)
    base["laya_status"] = "completed_counterfactual_subset"
    (output / "benchmark.json").write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
