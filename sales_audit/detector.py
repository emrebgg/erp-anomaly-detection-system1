import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, precision_recall_fscore_support, confusion_matrix
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

VUK = "https://istanbul.gib.gov.tr/mevzuat/kanun/434"
KDV = "https://gib.gov.tr/mevzuat/kanun/436"
FEATURES = ["log_quantity", "log_net", "price_deviation", "discount_rate",
            "vat_error_ratio", "total_error_ratio", "unauthorized_discount",
            "duplicate_invoice", "shipment_missing", "cycle_days", "event_count"]
BOOLS = ["discount_approved", "shipment_required", "prebilling_allowed", "case_closed"]
NUMBERS = ["quantity", "unit_price", "reference_price", "discount_rate", "net_amount",
           "vat_rate", "vat_amount", "total_amount"]
REQUIRED = ["case_id", "company_id", "customer_id", "product_id", "invoice_number",
            "fiscal_year", "currency"] + BOOLS + NUMBERS


def validate_input(transactions, events):
    t, e = transactions.copy(), events.copy()
    for frame, fields, name in [(t, REQUIRED, "transactions"),
                                (e, ["event_id", "case_id", "activity", "timestamp", "actor_id"], "events")]:
        missing = set(fields) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: eksik alanlar: {', '.join(sorted(missing))}")
    if t.empty or t.case_id.isna().any() or t.case_id.duplicated().any():
        raise ValueError("İşlem tablosunda case_id benzersiz ve dolu olmalı; tablo boş olamaz.")
    if e.event_id.isna().any() or e.case_id.isna().any():
        raise ValueError("Loglarda event_id ve case_id boş olamaz.")
    # Exact transport retries are harmless; conflicting event IDs are not.
    e = e.drop_duplicates()
    if e.event_id.duplicated().any():
        raise ValueError("Aynı event_id için çelişkili loglar var.")
    if not set(e.case_id).issubset(set(t.case_id)):
        raise ValueError("Loglarda işlem tablosunda bulunmayan case_id var.")
    if set(t.case_id) - set(e.case_id):
        raise ValueError("Bazı işlemler için hiç log bulunamadı.")
    e["timestamp"] = pd.to_datetime(e.timestamp, utc=True, errors="raise")
    if e.timestamp.isna().any() or e.activity.isna().any():
        raise ValueError("Log zamanı ve aktivite boş olamaz.")
    for field in NUMBERS:
        t[field] = pd.to_numeric(t[field], errors="raise")
        if not np.isfinite(t[field]).all():
            raise ValueError(f"{field}: sonlu sayılar gerekli.")
    if (t[NUMBERS] < 0).any().any() or (t.reference_price <= 0).any() or (t.quantity <= 0).any():
        raise ValueError("Bu satış şeması pozitif miktar/referans fiyat gerektirir; iadeler ayrı belge olarak ele alınmalı.")
    if (t.discount_rate > 1).any() or (t.vat_rate > 1).any():
        raise ValueError("Oranlar 0–1 aralığında olmalı.")
    for field in BOOLS:
        values = t[field].astype(str).str.lower().map({"true": True, "false": False, "1": True, "0": False})
        if values.isna().any():
            raise ValueError(f"{field}: true/false veya 1/0 bekleniyor.")
        t[field] = values
    t["invoice_number"] = t.invoice_number.fillna("").astype(str).str.strip()
    for field in ["company_id", "customer_id", "product_id", "fiscal_year", "currency"]:
        if t[field].isna().any() or t[field].astype(str).str.strip().eq("").any():
            raise ValueError(f"{field} boş olamaz.")
    if not t.currency.eq("TRY").all():
        raise ValueError("İlk prototip yalnızca TRY destekliyor; diğer para birimleri için kur bağlamı gerekli.")
    return t.reset_index(drop=True), e


def prepare(transactions, events, discount_limit=.15, tolerance=.05):
    t, e = validate_input(transactions, events)
    grouped = e.groupby("case_id")
    activities = grouped.activity.agg(set)
    stats = grouped.timestamp.agg(["min", "max"])
    t["event_count"] = t.case_id.map(grouped.size())
    t["cycle_days"] = t.case_id.map((stats["max"] - stats["min"]).dt.total_seconds() / 86400)
    t["invoice_issued"] = t.case_id.map(activities.map(lambda x: "invoice_issued" in x))
    t["shipment_recorded"] = t.case_id.map(activities.map(lambda x: "shipment_recorded" in x))
    t["cancelled"] = t.case_id.map(activities.map(lambda x: "order_cancelled" in x))
    t["vat_error"] = (t.vat_amount - (t.net_amount * t.vat_rate).round(2)).abs()
    t["total_error"] = (t.total_amount - (t.net_amount + t.vat_amount).round(2)).abs()
    keys = ["company_id", "fiscal_year", "invoice_number"]
    t["duplicate_invoice"] = t.duplicated(keys, keep=False) & t.invoice_number.ne("") & t.invoice_issued
    t["unauthorized_discount"] = (t.discount_rate > discount_limit) & ~t.discount_approved & t.invoice_issued & ~t.cancelled
    t["shipment_missing"] = (t.shipment_required & ~t.prebilling_allowed & t.case_closed
                             & t.invoice_issued & ~t.shipment_recorded & ~t.cancelled)
    x = pd.DataFrame(index=t.index)
    x["log_quantity"], x["log_net"] = np.log1p(t.quantity), np.log1p(t.net_amount)
    x["price_deviation"] = np.log((t.unit_price / t.reference_price).clip(lower=1e-6))
    x["discount_rate"] = t.discount_rate
    x["vat_error_ratio"] = t.vat_error / t.net_amount.clip(lower=1)
    x["total_error_ratio"] = t.total_error / t.total_amount.clip(lower=1)
    for field in ["unauthorized_discount", "duplicate_invoice", "shipment_missing", "cycle_days", "event_count"]:
        x[field] = t[field].astype(float)
    rules = ((t.vat_error > tolerance) & t.invoice_issued) | ((t.total_error > tolerance) & t.invoice_issued)
    rules |= t.unauthorized_discount | t.duplicate_invoice | t.shipment_missing
    return t, e, x[FEATURES], rules.to_numpy(dtype=int)


def tune_threshold(y, scores, minimum_precision=.90):
    """Validation only. Prefer recall at desired precision; fall back to best F1."""
    candidates = np.unique(np.quantile(scores, np.linspace(0, 1, 201)))
    candidates = np.append(candidates, np.nextafter(scores.max(), np.inf))
    choices = []
    for threshold in candidates:
        p, r, f, _ = precision_recall_fscore_support(y, scores >= threshold, average="binary", zero_division=0)
        choices.append((float(threshold), float(p), float(r), float(f)))
    eligible = [v for v in choices if v[1] >= minimum_precision and v[2] > 0]
    best = max(eligible, key=lambda v: (v[2], v[1])) if eligible else max(choices, key=lambda v: (v[3], v[1]))
    return best[0], {"precision_target_met": bool(eligible), "validation_precision": best[1],
                     "validation_recall": best[2], "validation_f1": best[3]}


def evaluate(y, scores, threshold):
    prediction = scores >= threshold
    p, r, f, _ = precision_recall_fscore_support(y, prediction, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y, prediction, labels=[0, 1]).ravel()
    return dict(precision=float(p), recall=float(r), f1=float(f),
                average_precision=float(average_precision_score(y, scores)),
                tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn), alarms=int(prediction.sum()))


def load_partition(directory: Path, name: str):
    t = pd.read_csv(directory / f"{name}_transactions.csv", dtype={"case_id": str, "invoice_number": str})
    e = pd.read_csv(directory / f"{name}_events.csv", dtype={"case_id": str, "event_id": str})
    label = pd.read_csv(directory / f"{name}_labels.csv")
    if label.case_id.duplicated().any() or set(label.case_id) != set(t.case_id):
        raise ValueError("Etiketler ile işlem kimlikleri birebir eşleşmeli.")
    label = label.set_index("case_id").loc[t.case_id].reset_index()
    if not label.is_anomaly.isin([0, 1]).all() or label.is_anomaly.nunique() != 2:
        raise ValueError("Değerlendirme için hem normal hem anomalili 0/1 etiketler gerekli.")
    return prepare(t, e), label


def evidence_for(row):
    findings = []
    def add(code, category, observed, expected, source=None, articles=None):
        findings.append(dict(code=code, category=category, observed=observed, expected=expected,
                             legal_reference_candidate={"source_url": source, "articles": articles,
                             "applicability": "not_assessed"} if source else None))
    if row.invoice_issued and row.vat_error > .05:
        add("VAT_ARITHMETIC", "hesap_tutarsizligi", float(row.vat_amount),
            round(float(row.net_amount * row.vat_rate), 2), KDV, [20])
    if row.invoice_issued and row.total_error > .05:
        add("INVOICE_TOTAL", "hesap_tutarsizligi", float(row.total_amount),
            round(float(row.net_amount + row.vat_amount), 2))
    if row.duplicate_invoice:
        add("DUPLICATE_INVOICE", "belge_tutarsizligi", row.invoice_number, "aynı şirket/yıl/seri-numara için tek belge", VUK, [230, 231])
    if row.unauthorized_discount:
        add("DISCOUNT_APPROVAL", "sirket_politikasi", float(row.discount_rate), "demo politikası: %15 üzeri indirim için onay")
    if row.shipment_missing:
        add("SHIPMENT_LOG_MISSING", "surec_kontrolu", "kapanan işlemde sevkiyat olayı yok", "demo politikası kapsamında sevkiyat kaydı")
    if abs(np.log(max(row.unit_price / row.reference_price, 1e-6))) > .35:
        add("PRICE_CONTEXT", "istatistiksel_inceleme", float(row.unit_price),
            {"reference_price": float(row.reference_price), "note": "sapma kanıtı; tek başına ihlal kararı değildir"})
    return findings


def export_findings(t, e, scores, thresholds, rules, output: Path, metadata=None):
    output.mkdir(parents=True, exist_ok=True)
    result = t[["case_id", "customer_id", "invoice_number", "total_amount"]].copy()
    for name, values in scores.items():
        result[f"{name}_score"] = values
        result[f"{name}_flag"] = np.asarray(values) >= thresholds[name]
    result["rules_flag"] = rules.astype(bool)
    result["hybrid_flag"] = rules.astype(bool) | result.xgboost_flag.to_numpy()
    # Stable record ordering, not a calibrated probability.
    result["ranking_score"] = np.maximum(rules.astype(float), scores["xgboost"])
    result = result.sort_values(["hybrid_flag", "ranking_score"], ascending=False)
    result.to_csv(output / "predictions.csv", index=False, encoding="utf-8-sig")
    event_map = {k: v for k, v in e.groupby("case_id")}
    packets = []
    for _, prediction in result[result.hybrid_flag].iterrows():
        row = t[t.case_id == prediction.case_id].iloc[0]
        case_events = event_map[row.case_id].sort_values("timestamp")
        packets.append(dict(schema_version="1.0", case_id=row.case_id, data_origin="synthetic_demo" if metadata else "user_supplied",
                            decision="review_required", legal_violation_confirmed=False,
                            scores={k: {"value": float(prediction[f"{k}_score"]), "threshold": float(thresholds[k]),
                                        "flag": bool(prediction[f"{k}_flag"])} for k in scores},
                            evidence=evidence_for(row),
                            events=[{**r, "timestamp": r["timestamp"].isoformat()} for r in case_events.to_dict("records")],
                            transaction={k: row[k].item() if isinstance(row[k], np.generic) else row[k] for k in REQUIRED},
                            system2_status="not_implemented"))
    (output / "system2_input.json").write_text(json.dumps(packets, ensure_ascii=False, indent=2), encoding="utf-8")
    return result, packets


def run_benchmark(directory: Path, output: Path):
    import joblib
    # A new baseline run invalidates any previous subset experiment.
    for name in ["laya_metrics.json", "laya_predictions.csv"]:
        (output / name).unlink(missing_ok=True)
    partitions = {name: load_partition(directory, name) for name in ["train", "validation", "test"]}
    sets = [set(v[0][0].case_id) for v in partitions.values()]
    if any(sets[i] & sets[j] for i in range(3) for j in range(i)):
        raise ValueError("Eğitim/doğrulama/test işlem kimlikleri çakışıyor.")
    bounds = [(p[0][1].timestamp.min(), p[0][1].timestamp.max()) for p in partitions.values()]
    if not (bounds[0][1] < bounds[1][0] and bounds[1][1] < bounds[2][0]):
        raise ValueError("Loglar ayrık ve sıralı zaman pencerelerinde olmalı.")
    train, validation, test = [partitions[n] for n in ["train", "validation", "test"]]
    xtrain, ytrain = train[0][2], train[1].is_anomaly.to_numpy()
    ratio = float((ytrain == 0).sum() / (ytrain == 1).sum())
    models = {
        "isolation_forest": IsolationForest(n_estimators=200, random_state=42, n_jobs=-1),
        "xgboost": XGBClassifier(n_estimators=140, max_depth=3, learning_rate=.06, subsample=.85,
                                  colsample_bytree=.85, scale_pos_weight=ratio, random_state=42, n_jobs=2),
        "lightgbm": LGBMClassifier(n_estimators=140, max_depth=3, num_leaves=7, learning_rate=.06,
                                    class_weight="balanced", random_state=42, n_jobs=2, verbosity=-1)}
    thresholds, scores, metrics, selection = {}, {}, {}, {}
    for name, model in models.items():
        # IF is trained on all training inputs without consulting labels.
        model.fit(xtrain) if name == "isolation_forest" else model.fit(xtrain, ytrain)
        score = lambda x: -model.score_samples(x) if name == "isolation_forest" else model.predict_proba(x)[:, 1]
        thresholds[name], selection[name] = tune_threshold(validation[1].is_anomaly, score(validation[0][2]))
        scores[name] = score(test[0][2])
        metrics[name] = evaluate(test[1].is_anomaly, scores[name], thresholds[name])
    metrics["rules"] = evaluate(test[1].is_anomaly, test[0][3], .5)
    hybrid = np.maximum(test[0][3], scores["xgboost"])
    # OR rule + selected model, with XGBoost threshold (rules always score 1).
    breakdown = {}
    hybrid_pred = test[0][3].astype(bool) | (scores["xgboost"] >= thresholds["xgboost"])
    metrics["hybrid"] = evaluate(test[1].is_anomaly, hybrid_pred.astype(float), .5)
    metrics["hybrid"]["average_precision"] = float(average_precision_score(test[1].is_anomaly, hybrid))
    for scenario, indices in test[1].groupby("scenario").groups.items():
        idx = np.array(list(indices))
        breakdown[scenario] = {"cases": len(idx), "flagged": int(hybrid_pred[idx].sum())}
    report = dict(data_origin="synthetic_demo", seed=42, test_cases=len(test[1]),
                  test_anomalies=int(test[1].is_anomaly.sum()), metrics=metrics,
                  thresholds=thresholds, threshold_selection=selection, scenario_breakdown=breakdown,
                  laya_status="optional_not_run", features=FEATURES,
                  limitations=["Sonuçlar sentetik senaryolara aittir; gerçek şirket başarısı ölçülmedi.",
                               "Etiketler kontrollü senaryo enjeksiyonundan geliyor; mevzuat ihlal etiketleri değildir.",
                               "ML özellikleri bazı kural sinyallerini içerir; bağımsız keşif başarısı iddiası yoktur.",
                               "KDV oranının ürüne/tarihe uygulanabilirliği ve MASAK kontrolleri uygulanmadı.",
                               "SHAP, RAG ve LLM gerekçelendirme henüz uygulanmadı."])
    output.mkdir(parents=True, exist_ok=True)
    (output / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    joblib.dump({"models": models, "thresholds": thresholds, "features": FEATURES}, output / "models.joblib")
    result, packets = export_findings(*test[0][:2], scores, thresholds, test[0][3], output, report)
    return report, result, packets
