from pathlib import Path

import pytest

from erpsim_context import export_grouped_v6 as exporter


def sample_report():
    return {
        "version": "erpsim_grouped_nested_v6",
        "analysis_id": "a" * 64,
        "selected_model": "relation_cb_sqrt",
        "code_sha256": {"pipeline.py": "x"},
        "source_sha256": {"dev.csv": "y"},
        "model_sha256": {"final_model.joblib": "z"},
        "development_sha256": {"truth.parquet": "q"},
        "deployment_selection": {
            "selected_model": "relation_cb_sqrt",
            "thresholds": {"relation_cb_sqrt": 0.73},
            "model_metrics": {"relation_cb_sqrt": {
                "tp": 12, "fp": 4, "fn": 6, "tn": 100,
                "precision": .75, "recall": .6667, "average_precision": .42,
            }},
        },
        "nested": {
            "metrics": {
                "records": 120, "tp": 10, "fp": 7, "fn": 8, "tn": 95,
                "precision": .588, "recall": .555, "positive_group_recall": .5,
                "negative_alert_rate": .068, "both_90_targets_met": False,
            },
            "folds": [
                {"fold": 0, "selected_model": "source_cb_sqrt",
                 "thresholds": {"source_cb_sqrt": .61},
                 "inner_split": {"groups": 40},
                 "outer_metrics": {"records": 40, "tp": 4, "fp": 2, "fn": 2, "tn": 32,
                     "precision": .667, "recall": .667, "positive_group_recall": .6,
                     "negative_alert_rate": .059, "average_precision": .48}},
                {"fold": 1, "selected_model": "relation_cb_sqrt",
                 "thresholds": {"relation_cb_sqrt": .73},
                 "inner_split": {"groups": 42},
                 "outer_metrics": {"records": 40, "tp": 3, "fp": 3, "fn": 3, "tn": 31,
                     "precision": .5, "recall": .5, "positive_group_recall": .5,
                     "negative_alert_rate": .088, "average_precision": .39}},
            ],
        },
        "grouping": {
            "documents": 120, "groups": 91, "positive_groups": 17,
            "groups_spanning_folds": 0, "documents_in_spanning_groups": 0,
            "mixed_label_groups": 0,
            "folds": {"0": {"documents": 40, "groups": 35, "positive_documents": 6, "negative_documents": 34},
                      "1": {"documents": 40, "groups": 30, "positive_documents": 6, "negative_documents": 34}},
        },
        "limitations": ["Önceki araştırmalarda kullanılmış geliştirme verisi."],
    }


def test_renderer_is_standalone_and_separates_nested_from_deployment_selection():
    markup = exporter.render_html(sample_report(), "outputs/erpsim_grouped_v6")
    assert "Birincil sonuç · dış kat kararları" in markup
    assert "Geliştirme modeli ve eşiği" in markup
    assert "Bu ölçüm seçimde kullanıldığı" in markup
    assert "Average precision (AP)" in markup
    assert "harici" in markup.lower() or "bağımsız şirket doğrulaması değildir" in markup
    assert "source_cb_sqrt" not in markup
    assert "<script" not in markup.lower()
    assert "<link" not in markup.lower()
    assert "src=\"http" not in markup.lower()


def test_dynamic_report_text_is_escaped_and_missing_metrics_are_shown_as_dash():
    report = sample_report()
    report["analysis_id"] = "<script>alert('bad')</script>"
    report["limitations"] = ["<img src=x onerror=alert(1)>"]
    report["nested"]["metrics"]["precision"] = None
    report["nested"]["folds"][0]["outer_metrics"]["average_precision"] = None
    markup = exporter.render_html(report)
    assert "<script>alert" not in markup
    assert "&lt;script&gt;alert(&#x27;bad&#x27;)&lt;/script&gt;" in markup
    assert "&lt;img src=x onerror=alert(1)&gt;" in markup
    assert "precision" in markup and "—" in markup
    assert "—" in exporter._pct(None)
    assert "—" in exporter._num(float("nan"))


def test_export_verifies_before_writing_and_emits_utf8(monkeypatch, tmp_path):
    report = sample_report()
    calls = []

    def verified(root, experiment):
        calls.append((root, experiment))
        return report

    monkeypatch.setattr(exporter.pipeline_grouped_v6, "verify", verified)
    root = tmp_path / "repo"
    root.mkdir()
    destination = exporter.export_report(root, Path("bundle"), Path("report.html"))
    assert calls == [(root.resolve(), (root / "bundle").resolve())]
    assert destination == (root / "report.html").resolve()
    contents = destination.read_text(encoding="utf-8")
    assert "Grup ayrımlı doğrulama · ERPsim V6" in contents
    assert "lang=\"tr\"" in contents


def test_integrity_failure_does_not_create_html(monkeypatch, tmp_path):
    def rejected(*args):
        raise ValueError("integrity rejected")

    monkeypatch.setattr(exporter.pipeline_grouped_v6, "verify", rejected)
    destination = tmp_path / "report.html"
    with pytest.raises(ValueError, match="integrity rejected"):
        exporter.export_report(tmp_path, Path("experiment"), destination)
    assert not destination.exists()
