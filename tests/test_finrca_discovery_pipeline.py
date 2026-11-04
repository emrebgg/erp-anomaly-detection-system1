import pytest
from finrca_discovery import pipeline
from finrca_benchmark.core import write_once, sha


def test_requires_own_prediction_lock_before_any_labels(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'registered', lambda root: (tmp_path, tmp_path, {}))
    monkeypatch.setattr(pipeline.pd, 'read_csv', lambda *args, **kwargs: pytest.fail('Premature label read'))
    with pytest.raises(FileNotFoundError, match='prediction_lock.json'):
        pipeline.evaluate(tmp_path)


def test_shared_test_remains_sealed_until_joint_experiment_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'locked', lambda root: (tmp_path, tmp_path, {}, {}, tmp_path))
    def not_locked(root):
        raise FileNotFoundError('joint prediction_lock.json')
    monkeypatch.setattr(pipeline.prospective, 'locked', not_locked)
    monkeypatch.setattr(pipeline.pd, 'read_csv', lambda *args, **kwargs: pytest.fail('Premature label read'))
    monkeypatch.setattr(pipeline, 'read', lambda *args: pytest.fail('Premature route read'))
    with pytest.raises(FileNotFoundError, match='joint prediction_lock'):
        pipeline.evaluate(tmp_path)


def test_registration_refuses_already_generated_test(tmp_path):
    folder = tmp_path / 'outputs/joint_finance_v3/worlds' / pipeline.COHORT
    folder.mkdir(parents=True)
    with pytest.raises(ValueError, match='before'):
        pipeline.prepare(tmp_path)
