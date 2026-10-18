import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit

from sales_audit_v2 import narrative
from sales_audit_v2.context import DistributionContext
from sales_audit_v2.core import PRIMARY


class AmountModel:
    def predict_proba(self, features, **kwargs):
        score = expit(features.log_value.to_numpy() - 4.)
        return np.column_stack([1 - score, score])


def test_explanation_and_sensitivity_never_read_target_or_outcome():
    reference = pd.DataFrame({'Prod': ['p'] * 60, 'Quant': [10.] * 60, 'Val': [100.] * 60})
    cases = pd.DataFrame({'source_row': [1, 2], 'Prod': ['p', 'p'], 'Quant': [10., 10.], 'Val': [10., 1000.],
        'label': [1, 0], 'Insp': ['fraud', 'ok'], 'outcome': ['tp', 'tn']})
    bundle = {'context': DistributionContext().fit(reference), 'chosen': 'recall_catboost', 'models': {'recall_catboost': AmountModel()},
        'thresholds': {PRIMARY: {'calibration_max_f1': .5}}}
    result = narrative.evidence_rows(bundle, cases)
    cases[['label', 'Insp', 'outcome']] = ['arbitrary', 'changed', 'untrusted']
    pd.testing.assert_frame_equal(result, narrative.evidence_rows(bundle, cases))
    np.testing.assert_allclose(result.replacement_value, 100.)
    assert result.score_delta.iloc[0] > 0 and result.score_delta.iloc[1] < 0
    assert not {'label', 'Insp', 'outcome'} & set(result)
    absent = cases.iloc[:1].copy()
    absent.Quant = np.nan
    assert not narrative.evidence_rows(bundle, absent).sensitivity_available.iloc[0]


def test_local_sales_facts_and_sensitivity_replay_every_row_if_installed():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs' / narrative.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full evidence not installed')
    report = narrative.verify(root)
    parent = root / 'outputs/sales_audit_v2'
    rows = narrative.evidence_rows(joblib.load(parent / '11.joblib'), pd.read_parquet(parent / 'cases.parquet'))
    saved_rows = pd.read_parquet(folder / 'evidence.parquet')
    # Parquet object booleans restore None whereas pandas.where emits NaN.
    for frame in [rows, saved_rows]:
        frame['replacement_flagged'] = frame.replacement_flagged.astype('boolean')
    pd.testing.assert_frame_equal(rows, saved_rows)
    with np.load(parent / '11.npz', allow_pickle=False) as scores:
        np.testing.assert_allclose(rows.score, scores[PRIMARY], atol=1e-12, rtol=1e-12)
    assert len(rows) == report['rows'] == 2442
    assert rows.score_delta.gt(1e-12).sum() == report['score_increased']
    record = narrative.read_evidence(root, int(rows.source_row.iloc[0]))
    assert record['source_row'] == int(rows.source_row.iloc[0])
    with pytest.raises(LookupError):
        narrative.read_evidence(root, 9999999)


def test_committed_sales_evidence_hashes_match_parent_shap_and_code():
    from general_benchmark.source import digest
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / narrative.VERSION
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    assert set(manifest['code_sha256']) == set(narrative.CODE)
    assert digest(root / narrative.CODE[0]) == manifest['code_sha256'][narrative.CODE[0]]
    assert digest(root / 'docs/benchmarks/sales_audit_v2/manifest.json') == manifest['parent_manifest_sha256']
    assert digest(root / 'docs/benchmarks/sales_audit_v2_explanations_v1/manifest.json') == manifest['shap_manifest_sha256']
    assert digest(folder / 'report.json') == manifest['files_sha256']['report.json']


def test_combined_reader_rejects_score_disagreement(monkeypatch):
    from general_benchmark.service import sales_v2_explanation
    from sales_audit_v2 import explain
    monkeypatch.setattr(explain, 'read_explanation', lambda *args: {'reconstructed_score': .2})
    monkeypatch.setattr(narrative, 'read_evidence', lambda *args: {'decision': {'score': .8}})
    with pytest.raises(ValueError, match='scores differ'):
        sales_v2_explanation('.', 1)
