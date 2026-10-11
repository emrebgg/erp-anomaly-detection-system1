import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import joblib

from ledger_benchmark.core import (
    CENTS_NUMERIC_POLICY,
    build_features,
)
from ledger_benchmark.advanced import score_batch, transform
from ledger_benchmark.context import build_context_features, fit_context
from ledger_benchmark.review_metrics import (
    cluster_confidence,
    profile_slice_metrics,
    reference_component_ids,
)
from ledger_cents_v1 import _check_freeze_inputs, _verify_existing_report


def _lines():
    rows = [
        ('doc-b', '2023-02-01', '100.10', 'D', 'a', '0'),
        ('doc-b', '2023-02-01', '100.10', 'C', 'b', 'doc-a'),
        ('doc-b', '2023-02-01', '0.20', 'D', 'a', '0'),
        ('doc-a', '2023-01-01', '0.10', 'D', 'a', '0'),
        ('doc-a', '2023-01-01', '0.10', 'C', 'b', '0'),
        ('doc-c', '2023-03-01', '18.25', 'D', 'c', 'doc-b'),
        ('doc-c', '2023-03-01', '18.25', 'C', 'd', '0'),
    ]
    return pd.DataFrame(rows, columns=['posting_id','entered_date','amount','cd_flag','gl_account','ref_id']).assign(
        document_date=lambda x: x.entered_date,
        posting_date=lambda x: x.entered_date,
        user=lambda x: x.gl_account.map({'a':'u1','b':'u2','c':'u1','d':'u2'}),
        tax_rate=0.19,
    )


def test_cents_v1_fit_and_inference_are_row_order_invariant_and_exact():
    lines = _lines()
    fit_x, reference = build_features(lines, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)
    score_x, same_reference = build_features(
        lines.sample(frac=1, random_state=17), reference, numeric_policy=CENTS_NUMERIC_POLICY
    )
    pd.testing.assert_frame_equal(fit_x.sort_index(), score_x.sort_index(), check_exact=True)
    assert same_reference is reference
    assert reference.numeric_policy == CENTS_NUMERIC_POLICY
    assert fit_x.loc['doc-b', 'signed_net'] == 0.20
    assert fit_x.loc['doc-b', 'debit_sum'] == 100.30
    assert fit_x.loc['doc-b', 'credit_sum'] == 100.10
    assert fit_x.loc['doc-b', 'balance_abs'] == 0.20


def test_cents_v1_rejects_subcent_values_and_policy_mismatch():
    lines = _lines()
    lines.loc[0, 'amount'] = '10.001'
    with pytest.raises(ValueError, match='cent precision'):
        build_features(lines, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)

    clean = _lines()
    _, cents_reference = build_features(clean, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)
    with pytest.raises(ValueError, match='does not match fitted reference'):
        build_features(clean, cents_reference, numeric_policy='legacy')


@pytest.mark.parametrize('bad_amount', [float('nan'), float('inf'), -float('inf'), 1e20])
def test_cents_v1_rejects_nonfinite_and_out_of_range_before_integer_cast(bad_amount):
    lines = _lines()
    lines['amount'] = lines['amount'].astype(object)
    lines.loc[0, 'amount'] = bad_amount
    with pytest.raises(ValueError, match='finite|range|safe int64'):
        build_features(lines, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)


def test_cents_v1_many_line_totals_remain_safe_and_deterministic():
    lines = _lines().iloc[[0]].copy()
    lines = pd.concat([lines] * 100, ignore_index=True)
    lines['posting_id'] = 'one-document'
    lines['amount'] = 10_000_000_000.00
    features, _ = build_features(lines, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)
    assert np.isfinite(features.to_numpy(dtype=float)).all()
    assert features.loc['one-document', 'amount_sum'] == 1_000_000_000_000.0


def test_advanced_transform_dispatches_by_persisted_preprocessing_version():
    lines = _lines()
    base, train_reference = build_features(lines, fit=True, numeric_policy=CENTS_NUMERIC_POLICY)
    context_reference = fit_context(lines)
    context = build_context_features(lines, context_reference, as_of='2023-03-01')
    expected = base.join(context, validate='one_to_one').sort_index()
    bundle = {
        'preprocessing_version': CENTS_NUMERIC_POLICY,
        'train_reference': train_reference,
        'context_reference': context_reference,
        'feature_columns': list(expected.columns),
    }
    actual = transform(lines.sample(frac=1, random_state=34), bundle, as_of='2023-03-01')
    pd.testing.assert_frame_equal(expected, actual.sort_index(), check_exact=True)


def test_reference_component_bootstrap_is_reproducible_and_uses_link_components():
    lines = pd.DataFrame({
        'posting_id': ['p1','p2','p3','n1','n2','n3'],
        'ref_id':      ['p2','0','0','n2','n3','0'],
    })
    ids = ['p1','p2','p3','n1','n2','n3']
    clusters = reference_component_ids(lines, ids)
    assert clusters[0] == clusters[1]
    assert clusters[3] == clusters[4]
    assert len(set(clusters)) == 3

    y = np.array([1,0,1,0,0,0])
    pred = np.array([1,1,0,0,1,0], dtype=bool)
    first = cluster_confidence(y, pred, clusters, seed=21, n=200)
    second = cluster_confidence(y, pred, clusters, seed=21, n=200)
    assert first == second
    assert first['method'].startswith('stratified reference-component bootstrap')
    assert first['positive_components'] == 2
    assert first['negative_only_components'] == 1
    assert 0 <= first['precision'][0] <= first['precision'][1] <= 1
    assert 0 <= first['recall'][0] <= first['recall'][1] <= 1


def test_aggregated_cluster_bootstrap_matches_original_reference_fixture():
    clusters = np.asarray(['a','a','b','c','d','d','e','f'])
    y = np.asarray([1,0,1,0,0,0,1,0])
    pred = np.asarray([1,1,0,0,1,0,1,0], dtype=bool)
    seed, n = 731, 100
    first = cluster_confidence(y, pred, clusters, seed=seed, n=n)

    groups = {key: np.flatnonzero(clusters == key) for key in np.unique(clusters)}
    positive = [idx for idx in groups.values() if np.any(y[idx] == 1)]
    negative = [idx for idx in groups.values() if not np.any(y[idx] == 1)]
    rng = np.random.default_rng(seed)
    precisions, recalls = [], []
    for _ in range(n):
        sample = [positive[i] for i in rng.integers(0, len(positive), len(positive))]
        sample += [negative[i] for i in rng.integers(0, len(negative), len(negative))]
        indices = np.concatenate(sample)
        tp = int(np.sum((y[indices] == 1) & pred[indices]))
        fp = int(np.sum((y[indices] == 0) & pred[indices]))
        precisions.append(tp / (tp + fp) if tp + fp else 0.0)
        recalls.append(tp / int(np.sum(y[indices] == 1)))
    assert first['precision'] == [float(np.quantile(precisions, .025)), float(np.quantile(precisions, .975))]
    assert first['recall'] == [float(np.quantile(recalls, .025)), float(np.quantile(recalls, .975))]


def test_profile_slices_are_fixed_threshold_descriptions_with_support_counts():
    features = pd.DataFrame({
        'account_unseen_mean': [0.0, 0.5, 1.0, 0.0],
        'user_unseen_mean': [0.0, 0.0, 1.0, 0.5],
        'line_count': [2, 3, 5, 4],
        'context_ref_resolved_count': [0, 1, 0, 2],
    })
    report = profile_slice_metrics(features, [1, 0, 1, 0], [.8, .6, .4, .9], .7)
    assert report['threshold'] == .7
    assert report['dimensions']['account_unseen']['groups']['all']['entries'] == 1
    assert report['dimensions']['entry_line_count']['groups']['5_or_more']['false_negative'] == 1
    assert report['dimensions']['reference_resolvability']['groups']['none_resolved']['positives'] == 2
    assert 'not a new-company estimate' in report['scope']


def test_freeze_verification_rejects_mutated_plan_or_same_name_different_bundle(tmp_path):
    output = tmp_path
    bundle = {
        'preprocessing_version': 'cents_v1', 'model_name': 'selected', 'threshold': .6,
        'operating_thresholds': {'balanced': .6}, 'h1_history_sha256': 'history',
        'model': {'weights': [1, 2, 3]},
    }
    bundle_path = output / 'models.joblib'
    joblib.dump(bundle, bundle_path)
    files = {'development_sha256': 'development.json',
             'operating_points_sha256': 'operating_points.json',
             'validation_scores_sha256': 'validation_scores.parquet'}
    for filename in files.values():
        (output / filename).write_bytes(filename.encode())
    import hashlib
    frozen = {
        'model_bundle_sha256': hashlib.sha256(bundle_path.read_bytes()).hexdigest(),
        **{key: hashlib.sha256((output / filename).read_bytes()).hexdigest()
           for key, filename in files.items()},
        'preprocessing_version': 'cents_v1', 'selected_model': 'selected', 'threshold': .6,
        'operating_thresholds': {'balanced': .6}, 'h1_history_sha256': 'history',
    }
    assert _check_freeze_inputs(output, frozen)['incident'] is False

    # Simulate a no-op serialization incident with an extra pickle-level
    # marker while keeping all estimator state identical.
    post = dict(bundle, serialization_marker='joblib rewrite')
    joblib.dump(post, bundle_path)
    import json
    post_hash = hashlib.sha256(bundle_path.read_bytes()).hexdigest()
    incident = {
        'incident': 'post_freeze_noop_reserialization_during_operating_mode_export',
        'freeze_sha256': 'freeze-sha', 'frozen_bundle_sha256': frozen['model_bundle_sha256'],
        'post_evaluation_bundle_sha256': post_hash, 'bundle_bytes_identical': False,
        'development_sha256': frozen['development_sha256'],
        'operating_points_sha256': frozen['operating_points_sha256'],
        'validation_scores_sha256': frozen['validation_scores_sha256'],
        'selected_model_and_thresholds_match_freeze': True,
        'h1_history_sha256_matches_freeze': True,
    }
    (output / 'evaluation_integrity.json').write_text(json.dumps(incident))
    assert _check_freeze_inputs(output, frozen, 'freeze-sha')['incident'] is True
    joblib.dump(dict(post, model={'weights': [9, 9, 9]}), bundle_path)
    with pytest.raises(ValueError, match='serialization incident'):
        _check_freeze_inputs(output, frozen, 'freeze-sha')


def test_evaluation_verification_requires_matching_output_sidecar(tmp_path):
    import hashlib
    import json
    output = tmp_path
    bundle = {
        'preprocessing_version': 'cents_v1', 'model_name': 'selected', 'threshold': .6,
        'operating_thresholds': {'balanced': .6}, 'h1_history_sha256': 'history',
    }
    joblib.dump(bundle, output / 'models.joblib')
    for filename in ('development.json', 'operating_points.json', 'validation_scores.parquet'):
        (output / filename).write_bytes(filename.encode())
    report = {'cents_v1_freeze_sha256': 'freeze-sha', 'selected_model': 'selected',
              'thresholds': {'selected': .6}}
    report_path = output / 'benchmark.json'
    report_path.write_text(json.dumps(report))
    (output / 'predictions.parquet').write_bytes(b'fixed predictions')
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    frozen = {
        'model_bundle_sha256': digest(output / 'models.joblib'),
        'development_sha256': digest(output / 'development.json'),
        'operating_points_sha256': digest(output / 'operating_points.json'),
        'validation_scores_sha256': digest(output / 'validation_scores.parquet'),
        'preprocessing_version': 'cents_v1', 'selected_model': 'selected', 'threshold': .6,
        'operating_thresholds': {'balanced': .6}, 'h1_history_sha256': 'history',
    }
    sidecar = {
        'incident': 'none', 'freeze_sha256': 'freeze-sha',
        'frozen_bundle_sha256': frozen['model_bundle_sha256'],
        'post_evaluation_bundle_sha256': frozen['model_bundle_sha256'],
        'bundle_bytes_identical': True,
        'development_sha256': frozen['development_sha256'],
        'operating_points_sha256': frozen['operating_points_sha256'],
        'validation_scores_sha256': frozen['validation_scores_sha256'],
        'predictions_sha256': digest(output / 'predictions.parquet'),
        'benchmark_sha256': digest(report_path),
    }
    (output / 'evaluation_integrity.json').write_text(json.dumps(sidecar))
    _verify_existing_report(output, frozen, 'freeze-sha', report)
    (output / 'predictions.parquet').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='integrity sidecar'):
        _verify_existing_report(output, frozen, 'freeze-sha', report)


@pytest.mark.skipif(
    not Path('outputs/ledger2026_cents_v1_ensemble_controls/models.joblib').is_file(),
    reason='cents_v1 model artifact is not available',
)
def test_frozen_cents_v1_bundle_reproduces_label_free_h1_scores_and_order():
    root = Path(__file__).resolve().parents[1]
    output = root / 'outputs/ledger2026_cents_v1_ensemble_controls'
    bundle = joblib.load(output / 'models.joblib')
    source = pd.read_csv(root / 'outputs/ledger2026/journal_entries_4203.csv', sep=';',
                         dtype={'posting_id': str, 'ref_id': str})
    plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
    cut = pd.Timestamp(plan['audit_cutoffs']['validation'])
    times = pd.to_datetime(source.entered_date)
    by_entry = times.groupby(source.posting_id).max()
    chosen = set(by_entry.index[by_entry.between('2024-01-01', '2024-06-30 23:59:59')][:6])
    lines = source.loc[source.posting_id.isin(chosen)].drop(
        columns=['label','marking','promptly','weekend','nwh','top_n','high_cash'], errors='ignore')
    reference = pd.read_parquet(output / 'validation_scores.parquet').set_index('entry_id')
    expected = reference.loc[sorted(chosen), plan['selected_model']].astype(float)
    first = score_batch(lines, bundle, as_of=cut)
    shuffled = score_batch(lines.sample(frac=1, random_state=81), bundle, as_of=cut)
    np.testing.assert_allclose(first.loc[expected.index, 'score'], expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(shuffled.loc[expected.index, 'score'], expected, rtol=0, atol=1e-12)
    assert first.loc[expected.index, 'flag'].equals(expected.ge(bundle['threshold']).rename('flag'))
    integrity = json.loads((output / 'evaluation_integrity.json').read_text(encoding='utf-8'))
    parent = joblib.load(root / 'outputs/ledger2026_cents_v1_ensemble/models.joblib')
    current_state = joblib.hash(bundle['model'].models['counterpart_ensemble'], hash_name='sha1')
    parent_state = joblib.hash(parent['model'].models['counterpart_ensemble'], hash_name='sha1')
    assert integrity['counterpart_model_state_sha1'] == current_state == parent_state
