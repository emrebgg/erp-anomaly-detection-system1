import json
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from domain_benchmark import core, metrics, pipeline
from domain_benchmark.source import SHILL_FEATURES, datasets, digest


def test_weighted_ap_ties_zero_weights_matches_sklearn():
    y = np.array([1, 0, 1, 0, 1, 0])
    score = np.array([.8, .8, .3, .1, .3, .4])
    weights = np.array([0., 3., 2., 1., 2., 1.])
    assert metrics.weighted_ap(metrics.ap_cache(y, score), weights) == pytest.approx(average_precision_score(y, score, sample_weight=weights))


def test_fixed_operating_point_does_not_optimize_test_threshold():
    y, score = np.array([0, 1, 1, 0]), np.array([.1, .4, .9, .8])
    result = metrics.evaluate(y, score)
    assert (result['tp'], result['fp'], result['fn'], result['tn']) == (1, 1, 1, 1)
    assert result['precision'] == result['recall'] == .5
    assert result['average_precision'] == pytest.approx(average_precision_score(y, score))


@pytest.mark.parametrize('changed', ['code.py', 'source.bin', 'report.json'])
def test_domain_verification_fails_closed_on_changed_evidence(tmp_path, monkeypatch, changed):
    monkeypatch.setattr(pipeline, 'CODE', ['code.py'])
    folder = tmp_path / 'outputs' / pipeline.VERSION
    folder.mkdir(parents=True)
    (tmp_path / 'code.py').write_text('code')
    (tmp_path / 'source.bin').write_bytes(b'source')
    (folder / 'report.json').write_text(json.dumps({'version': pipeline.VERSION, 'primary': core.PRIMARY, 'datasets': {'synb2b': {}, 'shill': {}}}))
    (folder / 'manifest.json').write_text(json.dumps({'code_sha256': {'code.py': digest(tmp_path / 'code.py')},
        'source_sha256': {'source.bin': digest(tmp_path / 'source.bin')}, 'files_sha256': {'report.json': digest(folder / 'report.json')}}))
    assert pipeline.verify(tmp_path)['version'] == pipeline.VERSION
    target = folder / changed if changed == 'report.json' else tmp_path / changed
    target.write_bytes(target.read_bytes() + b' ')
    with pytest.raises(ValueError, match='integrity differs'):
        pipeline.verify(tmp_path)


def test_two_source_roles_and_target_free_predictor_schemas_if_installed():
    root = Path(__file__).resolve().parents[1]
    if not (root / 'data/domain_benchmark/derived/synb2b_features.parquet').exists():
        pytest.skip('Pinned full sources not installed')
    data = datasets(root)
    for name, part in data.items():
        assert not set(part['train']) & set(part['test'])
        assert len(part['train']) + len(part['test']) == len(part['y'])
        assert not {'Class', 'Record_ID', 'Auction_ID', 'Bidder_ID', 'fraud_injected', 'fraud_topology', 'transaction_id'} & set(part['raw'])
        assert not {'fraud_injected', 'fraud_topology', 'invoice_id', 'transaction_id'} & set(part['context'])
    assert not set(data['shill']['groups'][data['shill']['train']]) & set(data['shill']['groups'][data['shill']['test']])
    assert list(data['shill']['context']) == SHILL_FEATURES
    assert data['synb2b']['audit']['test_positives'] == 888


def test_committed_domain_registration_and_result_hashes():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / pipeline.VERSION
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    assert set(plan['code_sha256']) == set(pipeline.CODE)
    assert plan['seeds'] == core.SEEDS and plan['parameters'] == core.PARAMETERS
    assert plan['audits']['synb2b']['test_previously_seen'] is True
    assert plan['audits']['shill']['shared_auctions'] == 0
    for path, checksum in plan['code_sha256'].items():
        assert digest(root / path) == checksum
    if (folder / 'manifest.json').exists():
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
        for path in folder.glob('*.json'):
            if path.name in manifest['files_sha256']:
                assert digest(path) == manifest['files_sha256'][path.name]


def test_local_full_prediction_replay_if_installed():
    import joblib
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs' / pipeline.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full domain weights not installed')
    report = pipeline.verify(root)
    for name, part in datasets(root).items():
        for seed in core.SEEDS:
            scores = core.predict(joblib.load(folder / f'{name}_{seed}.joblib'), part, part['test'])
            run = next(r for r in report['datasets'][name]['runs'] if r['seed'] == seed)
            with np.load(folder / f'{name}_{seed}.npz', allow_pickle=False) as saved:
                np.testing.assert_array_equal(saved['source_id'], part['source_id'][part['test']])
                for method, score in scores.items():
                    np.testing.assert_allclose(score, saved[method], atol=1e-12, rtol=1e-12)
                    assert metrics.evaluate(saved['y'], saved[method]) == run['metrics'][method]
