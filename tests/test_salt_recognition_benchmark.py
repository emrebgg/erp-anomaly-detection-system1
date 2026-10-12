from pathlib import Path

import pytest

from salt_audit.recognition_benchmark import verify_benchmark


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not (ROOT / "outputs/salt_recognition_v1/manifest.json").exists(), reason="Real source experiment is not distributed with Git")
def test_frozen_controlled_labels_are_separate_from_real_source_accuracy():
    report = verify_benchmark(ROOT)
    metrics = report["controlled_metrics"]
    assert report["real_precision"] is None and report["real_recall"] is None
    assert report["source_audit"]["population"] == {"orders": 500908, "items": 2319540}
    assert metrics["records"] == 3520 and metrics["unique_base_orders"] == 2400
    assert metrics["exact_type_matches"] == metrics["records"]
    assert metrics["tp"] == 1120 and metrics["tn"] == 2400
    assert (ROOT / "outputs/salt_recognition_v1/labels.jsonl").exists()
    assert (ROOT / "outputs/salt_recognition_v1/predictions.jsonl").exists()


@pytest.mark.skipif(not (ROOT / "outputs/salt_recognition_v1/manifest.json").exists(), reason="Real source experiment is not distributed with Git")
def test_controlled_packets_preserve_full_source_item_fields_and_show_scope():
    import json

    verify_benchmark(ROOT)
    examples = json.loads((ROOT / "outputs/salt_recognition_v1/examples.json").read_text(encoding="utf-8"))
    expected = {"ID", "SALESDOCUMENT", "SALESDOCUMENTITEM", "PLANT", "SHIPPINGPOINT", "PRODUCT",
                "SALESDOCUMENTITEMCATEGORY", "ITEMINCOTERMSCLASSIFICATION", "CREATIONTIMESTAMP",
                "SOLDTOPARTY", "SHIPTOPARTY", "BILLTOPARTY", "PAYERPARTY"}
    assert len(examples) == 37
    for example in examples:
        assert all(set(row) == expected for row in example["items"])
        assert "master_context_projection" in example
        observed = [finding for finding in example["findings"] if finding["evidence_status"] == "observed_deviation"]
        assert bool(observed) == (example["label_kind"] == "controlled_injected_deviation")
