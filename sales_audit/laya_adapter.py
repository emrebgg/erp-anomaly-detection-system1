"""Optional local Laya experiment. No hosted API and no fallback pretending to be Laya."""
import os
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from .detector import REQUIRED, load_partition, tune_threshold, evaluate

QUESTIONS = {"anomaly": {
    "type": "choice",
    "instructions": "Bu satış işleminde inceleme gerektiren anomali var mı? Yalnız verilen kayıtlara ve demo kontrol politikasına göre karar ver.",
    "criteria": {
        "A": "İnceleme gerekli: belge veya hesap tutarsızlığı, onaysız indirim, eksik zorunlu sevkiyat ya da sıra dışı fiyat var.",
        "B": "Normal: verilen satış kayıtları ve demo kontrol politikası tutarlı."}}}


def states_for(t, e):
    states = []
    by_case = {k: frame.sort_values("timestamp") for k, frame in e.groupby("case_id")}
    for _, row in t.iterrows():
        # Raw observations + related-document count, never labels/model flags/evidence conclusions.
        same = t[(t.company_id == row.company_id) & (t.fiscal_year == row.fiscal_year)
                 & (t.invoice_number == row.invoice_number) & t.invoice_number.ne("")]
        transaction = {k: row[k].item() if isinstance(row[k], np.generic) else row[k] for k in REQUIRED}
        states.append({"satış_kaydı": transaction,
                       "aynı_fatura_kimliğine_sahip_belge_sayısı": len(same),
                       "olaylar": by_case[row.case_id][["activity", "timestamp"]].astype(str).to_dict("records"),
                       "demo_politikası": "KDV tutarı net tutar × kayıttaki oran; toplam net + KDV. %15 üzeri indirim onay gerektirir. Kapalı, fiziksel ürün işleminde ön faturalama izni yoksa sevkiyat kaydı beklenir. Hizmetlerde sevkiyat aranmaz. Referans fiyat karşılaştırma bağlamıdır. İptal edilen işlemde fatura beklenmez. Bu politika hukuki ihlal kararı değildir."})
    return states


def run_laya(directory: Path, output: Path, limit=200, device=None):
    os.environ.setdefault("USE_TF", "0")
    import torch
    import laya
    selected_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Laya yükleniyor: multilingual / {selected_device}", flush=True)
    agent = laya.load("convaiinnovations/laya-multilingual", device=selected_device)
    all_scores, labels, ids, timings = {}, {}, {}, {}
    for partition in ["validation", "test"]:
        prepared, target = load_partition(directory, partition)
        t, e = prepared[:2]
        count = min(limit, len(t))
        # Fixed prefix from each temporal window; not selected by labels or detector scores.
        states = states_for(t, e)[:count]
        stamp = time.perf_counter()
        batch_results = []
        for i in range(0, count, 8):
            batch_results.extend(agent.predict_batch(states[i:i + 8], QUESTIONS, batch_size=8))
            print(f"{partition}: {min(i + 8, count)}/{count}", flush=True)
        timings[partition] = time.perf_counter() - stamp
        probabilities = []
        for result in batch_results:
            answer = result["answers"]["anomaly"]
            values = answer["probabilities"]
            if not isinstance(values, dict) or "A" not in values:
                raise RuntimeError(f"Beklenmeyen Laya çıktı şeması: {answer}")
            probabilities.append(float(values["A"]))
        all_scores[partition] = np.array(probabilities)
        labels[partition] = target.is_anomaly.to_numpy()[:count]
        ids[partition] = t.case_id.tolist()[:count]
    threshold, selection = tune_threshold(labels["validation"], all_scores["validation"])
    report = dict(model="convaiinnovations/laya-multilingual", laya_version=laya.__version__,
                  device=selected_device, data_origin="synthetic_demo", test_cases=len(ids["test"]),
                  threshold=threshold, threshold_selection=selection,
                  metrics=evaluate(labels["test"], all_scores["test"], threshold),
                  inference_seconds=timings, prompt=QUESTIONS,
                  limitations=["Sabit zaman penceresi alt kümesi; tam test tablosuyla doğrudan karşılaştırmayın.",
                               "Skorlar gerçek şirket verisinde kalibre edilmedi; hukuki ihlal olasılığı değildir.",
                               "Başarı yalnızca bu sentetik senaryolar ve istem için ölçüldü."])
    # Compare every baseline on exactly the same test IDs.
    predictions = pd.read_csv(output / "predictions.csv").set_index("case_id").loc[ids["test"]]
    base_report = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    report["same_subset_baselines"] = {}
    for name, cutoff in base_report["thresholds"].items():
        report["same_subset_baselines"][name] = evaluate(labels["test"], predictions[f"{name}_score"].to_numpy(), cutoff)
    for name in ["rules", "hybrid"]:
        report["same_subset_baselines"][name] = evaluate(labels["test"], predictions[f"{name}_flag"].to_numpy().astype(float), .5)
    (output / "laya_metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame({"case_id": ids["test"], "laya_score": all_scores["test"],
                  "laya_flag": all_scores["test"] >= threshold}).to_csv(output / "laya_predictions.csv", index=False)
    base_report["laya_status"] = "completed_subset_experiment"
    (output / "metrics.json").write_text(json.dumps(base_report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
