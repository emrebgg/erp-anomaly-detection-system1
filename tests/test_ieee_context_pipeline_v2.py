import joblib
import numpy as np
import pandas as pd
import pytest
from ieee_benchmark import pipeline_v2 as pipeline


class ToyContextModel:
    def __init__(self, name, categorical):
        self.name = name

    def fit(self, frame, labels):
        self.ids = frame.index
        return self

    def scores(self, frame):
        assert not frame.index.isin(self.ids).any()
        return frame.V1.to_numpy()

    def save(self, path):
        joblib.dump(self, path)


def test_context_experiment_freezes_before_reused_period_and_marks_scope(monkeypatch, tmp_path):
    source = tmp_path / 'raw.pq'
    source.write_text('synthetic test fixture')
    (tmp_path / 'source_metadata.json').write_text('{}')
    parent = tmp_path / 'docs/benchmarks/ieee_real_recall_v1/report.json'
    parent.parent.mkdir(parents=True)
    parent.write_text('{"test_already_seen":true}')
    code = tmp_path / 'bound.py'
    code.write_text('# fixture')
    y = np.array([int(i % 3 == 0) for i in range(120)])
    frame = pd.DataFrame({'TransactionDT': [10 + i for i in range(40)]
        + [10 + 120 * 86400 + i for i in range(40)] + [10 + 150 * 86400 + i for i in range(40)],
        'isFraud': y, 'V1': np.where(y, .8, .1), 'V2': np.arange(120), 'card1': [1.] * 120,
        'addr1': [20.] * 120, 'P_emaildomain': ['example.org'] * 120,
        'TransactionAmt': np.arange(120) + 1., 'D1': np.arange(120) / 10})
    frame.index.name = 'row_id'
    monkeypatch.setattr(pipeline, 'CODE', ['bound.py'])
    monkeypatch.setattr(pipeline, 'obtain', lambda root: source)
    monkeypatch.setattr(pipeline, 'load_data', lambda path: frame.copy())
    monkeypatch.setattr(pipeline, 'IeeeLearner', ToyContextModel)
    monkeypatch.setattr(pipeline.subprocess, 'check_output', lambda *args, **kw: 'mockGPU')
    output = tmp_path / 'bundle'
    original = pipeline.IeeeFeatures.transform
    events = []

    def transform(builder, values):
        if values.index.min() >= 80:
            frozen = pipeline.read(output / 'freeze.json')
            assert len(frozen['model_sha256']) == len(pipeline.CANDIDATES) + 1
            assert frozen['protocol']['independent_test'] is False
            events.append('test')
        return original(builder, values)

    monkeypatch.setattr(pipeline.IeeeFeatures, 'transform', transform)
    result = pipeline.run(tmp_path, output)
    assert events == ['test']
    assert result['evaluation_kind'] == 'reused_ieee_forward_time_development_v2'
    assert result['protocol']['prior_test_seen'] is True
    assert result['test_metrics']['balanced80']['records'] == 40
    assert result['test_metrics']['balanced80']['fp'] + result['test_metrics']['balanced80']['tn'] == 27
    assert result['source_sha256']['docs/benchmarks/ieee_real_recall_v1/report.json']
    assert result['erp_performance'] is result['legal_compliance'] is None
    assert pipeline.run(tmp_path, output)['analysis_id'] == result['analysis_id']
    (output / 'test_truth.parquet').write_bytes(b'changed')
    with pytest.raises(ValueError):
        pipeline.run(tmp_path, output)
