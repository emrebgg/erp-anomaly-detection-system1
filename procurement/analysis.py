"""Conservative process controls over observed BPI 2019 event traces."""
import numpy as np
import pandas as pd
from .ingest import SOURCE_PAGE

PO = "Create Purchase Order Item"
GR = "Record Goods Receipt"
IR = "Record Invoice Receipt"
CI = "Clear Invoice"
AFTER = "3-way match, invoice after GR"
BEFORE = "3-way match, invoice before GR"
TWO = "2-way match"
CONSIGNMENT = "Consignment"
REWORK = ["Change Price", "Change Quantity", "Cancel Goods Receipt", "Cancel Invoice Receipt",
          "Record Subsequent Invoice", "Cancel Subsequent Invoice", "Delete Purchase Order Item",
          "Reactivate Purchase Order Item", "Change Currency"]
RULES = {
    "clear_without_receipt": {"title": "Mal kabul kaydı olmadan fatura kapatma", "severity": "high",
        "scope": "Mal kabul gereken, sipariş başlangıcı görülen, iptal/geri alma içermeyen kalemler.",
        "meaning": "Logda mal kabul görülmüyor; dış sistem belgesi ayrıca incelenmeli."},
    "clear_before_receipt": {"title": "Mal kabulden önce fatura kapatma", "severity": "high",
        "scope": "Mal kabul gereken ve zaman sırası kesin olarak ayrışan kalemler.",
        "meaning": "İlk fatura kapatma zamanı ilk mal kabul zamanından önce."},
    "clear_without_invoice": {"title": "Fatura giriş kaydı olmadan kapatma", "severity": "high",
        "scope": "Konsinye dışındaki, sipariş başlangıcı görülen kalemler.",
        "meaning": "Kapatma var, fatura giriş olayı yok."},
    "clear_before_invoice": {"title": "Fatura girişinden önce kapatma", "severity": "high",
        "scope": "Konsinye dışındaki kalemlerde farklı zaman damgaları.",
        "meaning": "İlk kapatma, ilk fatura girişinden önce."},
    "invoice_before_receipt": {"title": "GR tabanlı akışta erken fatura girişi", "severity": "medium",
        "scope": "Yalnız invoice-after-GR kategorisi; invoice-before-GR akışında bu kontrol uygulanmaz.",
        "meaning": "İlk fatura giriş zamanı ilk mal kabul zamanından önce."},
    "consignment_invoice": {"title": "Konsinye kaleminde fatura olayı", "severity": "medium",
        "scope": "Konsinye kalemleri.", "meaning": "PO düzeyinde beklenmeyen fatura giriş/kapatma olayı."},
}
NUMERIC = ["log_net", "log_duration", "event_count", "unique_activities", "human_resource_count",
           "goods_count", "invoice_count", "clear_count", "rework_count", "payment_block_count",
           "invoice_gr_gap", "clear_gr_gap", "clear_invoice_gap", "snapshot_spread_ratio",
           "missing_resource_fraction", "variant_surprise", "cohort_value_deviation"]
CATEGORICAL = ["item_category", "item_type", "spend_area"]


def extract(cases, events):
    required_c = {"case_id", "purchase_document", "item_category", "item_type", "spend_area",
                  "goods_receipt_required", "gr_based_invoice"}
    required_e = {"case_id", "event_id", "activity", "timestamp", "resource", "cumulative_net", "source_order"}
    if not required_c.issubset(cases) or not required_e.issubset(events):
        raise ValueError("BPI şemasında gerekli alanlar eksik.")
    if cases.case_id.duplicated().any() or events.event_id.duplicated().any():
        raise ValueError("Tekrarlanan kalem/olay kimliği.")
    if not set(events.case_id).issubset(set(cases.case_id)):
        raise ValueError("Olaylarda bilinmeyen kalem kimliği.")
    e = events.sort_values(["case_id", "timestamp", "source_order"], kind="stable").copy()
    if e.timestamp.isna().any() or not np.isfinite(e.cumulative_net).all():
        raise ValueError("Eksik zaman veya sonlu olmayan anonim net değer.")
    c = cases.set_index("case_id").copy()
    grouped = e.groupby("case_id", sort=False)
    c["start"] = grouped.timestamp.min()
    c["end"] = grouped.timestamp.max()
    c["event_count"] = grouped.size()
    c["unique_activities"] = grouped.activity.nunique()
    c["human_resource_count"] = e[e.resource.str.startswith("user_", na=False)].groupby("case_id").resource.nunique().reindex(c.index, fill_value=0)
    c["missing_resource_fraction"] = e.resource.isin(["NONE", "UNKNOWN", ""]).groupby(e.case_id).mean()
    c["duration_days"] = (c.end - c.start).dt.total_seconds() / 86400
    for name, activity in [("po", PO), ("goods", GR), ("invoice", IR), ("clear", CI)]:
        subset = e[e.activity == activity]
        groups = subset.groupby("case_id", sort=False)
        c[f"{name}_count"] = groups.size().reindex(c.index, fill_value=0)
        c[f"first_{name}"] = groups.timestamp.min()
        c[f"last_{name}"] = groups.timestamp.max()
        c[f"{name}_value"] = subset.drop_duplicates("case_id").set_index("case_id").cumulative_net
    c["rework_count"] = e.activity.isin(REWORK).groupby(e.case_id).sum().reindex(c.index, fill_value=0)
    c["payment_block_count"] = e.activity.isin(["Set Payment Block", "Remove Payment Block"]).groupby(e.case_id).sum().reindex(c.index, fill_value=0)
    c["snapshot_spread_ratio"] = (grouped.cumulative_net.max() - grouped.cumulative_net.min()) / c.po_value.abs().clip(lower=1)
    c["variant"] = grouped.activity.agg(" → ".join)
    c["log_net"] = np.log1p(c.po_value.abs().fillna(0))
    c["log_duration"] = np.log1p(c.duration_days.clip(lower=0))
    for field, a, b in [("invoice_gr_gap", "first_invoice", "first_goods"),
                         ("clear_gr_gap", "first_clear", "first_goods"),
                         ("clear_invoice_gap", "first_clear", "first_invoice")]:
        delta = (c[a] - c[b]).dt.total_seconds() / 86400
        c[field] = np.sign(delta) * np.log1p(delta.abs())
    # NaN gaps get an explicit missing sentinel, with counts to distinguish absent events.
    c[["invoice_gr_gap", "clear_gr_gap", "clear_invoice_gap"]] = c[["invoice_gr_gap", "clear_gr_gap", "clear_invoice_gap"]].fillna(-20)
    started = c.po_count > 0
    reversal_free = c.rework_count == 0
    c["control_eligible"] = started & reversal_free
    requires = c.goods_receipt_required & c.item_category.isin([AFTER, BEFORE])
    normal_invoice_flow = c.item_category.isin([AFTER, BEFORE, TWO])
    clear = c.clear_count > 0
    eligible = c.control_eligible
    c["clear_without_receipt"] = eligible & requires & clear & c.goods_count.eq(0)
    c["clear_before_receipt"] = eligible & requires & clear & c.goods_count.gt(0) & (c.first_clear < c.first_goods)
    c["clear_without_invoice"] = eligible & normal_invoice_flow & clear & c.invoice_count.eq(0)
    c["clear_before_invoice"] = eligible & normal_invoice_flow & clear & c.invoice_count.gt(0) & (c.first_clear < c.first_invoice)
    c["invoice_before_receipt"] = eligible & c.item_category.eq(AFTER) & c.invoice_count.gt(0) & c.goods_count.gt(0) & (c.first_invoice < c.first_goods)
    c["consignment_invoice"] = eligible & c.item_category.eq(CONSIGNMENT) & (c.invoice_count.gt(0) | clear)
    c["control_count"] = c[list(RULES)].sum(axis=1)
    c["control_flag"] = c.control_count > 0
    c["control_codes"] = [";".join(code for code, value in zip(RULES, row) if value) for row in c[list(RULES)].to_numpy()]
    c["complex_trace"] = ~reversal_free | c.goods_count.gt(1) | c.invoice_count.gt(1) | c.clear_count.gt(1)
    c["time_tie_core"] = (c.first_goods.eq(c.first_invoice) | c.first_invoice.eq(c.first_clear) | c.first_goods.eq(c.first_clear))
    c["out_of_context_event_count"] = ((e.timestamp.dt.year < 2017) | (e.timestamp.dt.year > 2019)).groupby(e.case_id).sum()
    c["rule_status"] = np.where(~eligible, "excluded_rework_or_missing_start",
                                np.where(c.control_flag, "observed_deviation", "no_flag_in_supported_controls"))
    # These are learned exclusively from training traces by ReferenceContext.
    c["variant_surprise"], c["cohort_value_deviation"] = 0., 0.
    return c.reset_index(), e


class ReferenceContext:
    def fit(self, frame):
        self.variant_counts = frame.groupby(["item_category", "variant"]).size().to_dict()
        self.category_counts = frame.item_category.value_counts().to_dict()
        self.global_median = float(frame.log_net.median())
        self.group_medians = frame.groupby(["item_category", "spend_area"]).log_net.median().to_dict()
        residual = np.array([abs(r.log_net - self.group_medians.get((r.item_category, r.spend_area), self.global_median)) for r in frame.itertuples()])
        self.scale = max(float(np.median(residual)), .1)
        return self

    def transform(self, frame):
        out = frame.copy()
        out["variant_surprise"] = [-np.log((self.variant_counts.get((r.item_category, r.variant), 0) + 1) /
                                    (self.category_counts.get(r.item_category, 0) + 2)) for r in out.itertuples()]
        out["cohort_value_deviation"] = [abs(r.log_net - self.group_medians.get((r.item_category, r.spend_area), self.global_median)) / self.scale for r in out.itertuples()]
        return out


def packet_for(row, events, model_scores=None, shap=None):
    evidence = []
    times = {key: None if pd.isna(row[key]) else row[key].isoformat() for key in
             ["first_po", "first_goods", "first_invoice", "first_clear"]}
    for code, spec in RULES.items():
        if bool(row[code]):
            evidence.append({"code": code, "title": spec["title"], "severity": spec["severity"],
                "observed": times, "context": {"item_category": row.item_category,
                    "goods_count": int(row.goods_count), "invoice_count": int(row.invoice_count),
                    "clear_count": int(row.clear_count)}, "meaning": spec["meaning"],
                "basis": {"type": "dataset_process_definition", "url": SOURCE_PAGE},
                "legal_reference": None})
    case_events = events[events.case_id == row.case_id].sort_values(["timestamp", "source_order"])
    event_records = []
    for item in case_events.to_dict("records"):
        item["timestamp"] = item["timestamp"].isoformat()
        event_records.append(item)
    return {"schema_version": "2.0", "data_origin": "BPI_Challenge_2019_original",
            "case_id": row.case_id, "purchase_document": row.purchase_document,
            "process": "purchase_to_pay", "decision": "review_required" if bool(row.control_flag) else "statistical_review_candidate",
            "legal_violation_confirmed": False, "fraud_confirmed": False,
            "currency_note": "Anonymized cumulative net worth: not actual company monetary exposure",
            "evidence": evidence, "model_scores": model_scores or {}, "shap": shap or [],
            "events": event_records, "system2_status": "not_implemented",
            "limitations": ["No invoice/document identities to confirm duplicate invoices.",
                            "Process guideline deviations require document review; there are no expert fraud labels.",
                            "Turkish tax and AML applicability cannot be inferred from this Netherlands-origin log.",
                            "Whole traces were reviewed retrospectively; this is not an online early-warning claim."]}
