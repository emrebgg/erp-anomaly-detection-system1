from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest
from procurement.analysis import extract, AFTER, BEFORE, TWO, CONSIGNMENT, PO, GR, IR, CI, NUMERIC, CATEGORICAL
from procurement.benchmark import split_documents, scores_from
from procurement.reviews import save_review, load_reviews


def trace(category=BEFORE, activities=None):
    c = pd.DataFrame([dict(case_id="case", purchase_document="po", item="1", item_type="Standard", item_category=category,
        company="co", vendor="v", vendor_name="v", source_system="s", spend_area="area", sub_spend_area="sub",
        spend_classification="NPR", document_type="PO", goods_receipt_required=category in [AFTER, BEFORE, CONSIGNMENT],
        gr_based_invoice=category == AFTER)])
    activities = activities or [(PO, 0), (IR, 1), (GR, 2), (CI, 3)]
    e = pd.DataFrame([dict(case_id="case", event_id=f"case:{i}", activity=a,
        timestamp=pd.Timestamp("2018-02-01", tz="UTC") + pd.Timedelta(days=day),
        resource="user_001", user="user_001", cumulative_net=100., source_order=i) for i, (a, day) in enumerate(activities)])
    return c, e


def test_invoice_before_gr_is_valid_only_in_the_matching_flow():
    before = extract(*trace(BEFORE))[0].iloc[0]
    after = extract(*trace(AFTER))[0].iloc[0]
    assert not before.control_flag
    assert after.invoice_before_receipt


def test_two_way_does_not_require_receipt():
    c, e = trace(TWO, [(PO, 0), (IR, 1), (CI, 2)])
    assert not extract(c, e)[0].iloc[0].control_flag


def test_missing_receipt_at_clear_requires_review():
    c, e = trace(BEFORE, [(PO, 0), (IR, 1), (CI, 2)])
    assert extract(c, e)[0].iloc[0].clear_without_receipt


def test_equal_timestamps_are_not_definite_early_events():
    c, e = trace(AFTER, [(PO, 0), (IR, 1), (GR, 1), (CI, 1)])
    r = extract(c, e)[0].iloc[0]
    assert r.time_tie_core and not r.control_flag


def test_reversal_is_excluded_from_automatic_order_decision():
    c, e = trace(AFTER, [(PO, 0), (IR, 1), (GR, 2), (CI, 3), ("Cancel Invoice Receipt", 4)])
    r = extract(c, e)[0].iloc[0]
    assert not r.control_eligible and not r.control_flag


def test_consignment_invoice_and_normal_consignment():
    assert extract(*trace(CONSIGNMENT))[0].iloc[0].consignment_invoice
    assert not extract(*trace(CONSIGNMENT, [(PO, 0), (GR, 1)]))[0].iloc[0].control_flag


def test_repeated_receipts_do_not_sum_snapshot_values():
    c, e = trace(BEFORE, [(PO, 0), (GR, 1), (GR, 2), (IR, 3), (IR, 4), (CI, 5)])
    r = extract(c, e)[0].iloc[0]
    assert r.goods_value == 100 and r.invoice_value == 100
    assert r.snapshot_spread_ratio == 0 and not r.control_flag


def test_document_split_purges_crossing_traces():
    frames = []
    for phase, start, end in [("train", "2018-02-01", "2018-04-01"),
                               ("validation", "2018-08-02", "2018-09-01"),
                               ("test", "2018-11-02", "2018-12-01")]:
        for i in range(120):
            frames.append(dict(case_id=f"{phase}{i}", purchase_document=f"{phase}_po{i//2}",
                               start=pd.Timestamp(start, tz="UTC"), end=pd.Timestamp(end, tz="UTC")))
    frames.append(dict(case_id="cross", purchase_document="crosspo", start=pd.Timestamp("2018-07-01", tz="UTC"), end=pd.Timestamp("2018-09-01", tz="UTC")))
    split, summary = split_documents(pd.DataFrame(frames))
    assert summary["purged"]["cases"] == 1
    assert set(split["train"].purchase_document).isdisjoint(split["test"].purchase_document)


def test_review_upsert_keeps_latest_human_verdict(tmp_path):
    db = tmp_path / "reviews.sqlite3"
    save_review(db, "case", "uncertain", "Belge gerekli", "Emre")
    save_review(db, "case", "normal", "Kısmi kayıt açıklandı", "Emre")
    labels = load_reviews(db)
    assert len(labels) == 1 and labels.iloc[0].verdict == "normal"


def test_real_artifact_counts_and_no_label_features():
    root = Path(__file__).resolve().parents[1]
    manifest = root / "data/bpi2019/normalized/manifest.json"
    if not manifest.exists():
        pytest.skip("BPI 2019 indirilmedi")
    m = json.loads(manifest.read_text(encoding="utf-8"))
    assert (m["cases"], m["events"], m["purchase_documents"], m["activities"]) == (251734, 1595923, 76349, 42)
    assert m["publisher_md5_verified"]
    assert not set(NUMERIC + CATEGORICAL) & {"is_injected", "scenario", "control_flag", "control_count", "case_id", "source_case_id"}
    phases = [pd.read_csv(root / f"outputs/bpi2019/{name}_experiment_labels.csv") for name in ["train", "validation", "test"]]
    for i in range(3):
        for j in range(i):
            assert set(phases[i].purchase_document).isdisjoint(set(phases[j].purchase_document))
            assert set(phases[i].source_case_id).isdisjoint(set(phases[j].source_case_id))


def test_shap_adds_up_to_model_score():
    import joblib
    from xgboost import DMatrix
    root = Path(__file__).resolve().parents[1]
    path = root / "outputs/bpi2019/models.joblib"
    if not path.exists():
        pytest.skip("Model eğitilmedi")
    bundle = joblib.load(path)
    frame = pd.read_parquet(root / "outputs/bpi2019/test_experiment_cases.parquet").iloc[:5]
    scores, _, matrix = scores_from(bundle, frame)
    contrib = bundle["models"]["xgboost"].get_booster().predict(DMatrix(matrix), pred_contribs=True)
    reconstructed = 1 / (1 + np.exp(-contrib.sum(axis=1)))
    np.testing.assert_allclose(reconstructed, scores["xgboost"], rtol=1e-5, atol=1e-6)
