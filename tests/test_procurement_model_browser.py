"""Focused tests for the answer-free procurement model browser."""
import json
from pathlib import Path

import pandas as pd
import pytest

from procurement_legal import model_browser

PROFILE = 'fake_profile'
COHORTS = [('synb2b', 101), ('synb2b', 102), ('finrca', 201)]

# Six valid class probabilities: normal, invoice_repeat, payment_validity,
# payment_balance, account_matching, outside.
ROWS = {
    'synb2b_101': [
        ('ALPHA-1', (.10, .80, 0., 0., .10, 0.)),
        ('BETA_2', (.10, 0., 0., 0., .80, .10)),
        ('gamma[3]', (.25, .30, 0., 0., .20, .25)),
        ('delta(regex)', (.25, .20, 0., 0., .30, .25)),
        ('no-alarm-1', (.60, .20, 0., 0., .10, .10)),
        ('no-alarm[2]', (.10, .10, 0., 0., .10, .70)),
        ('unavailable-1', (.10, .20, .50, 0., .10, .10)),
    ],
    'synb2b_102': [
        ('ALPHA-9', (.10, .80, 0., 0., .05, .05)),
        ('OMEGA-1', (.20, .10, 0., 0., .10, .60)),
        ('unavailable-2', (.10, .10, .60, 0., .10, .10)),
    ],
    'finrca_201': [
        ('FIN-1', (.10, .20, .10, .50, .05, .05)),
    ],
}


@pytest.fixture(autouse=True)
def clear_decode_cache():
    model_browser._decoded.cache_clear()
    yield
    model_browser._decoded.cache_clear()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True), encoding='utf-8')


def write_predictions(path, rows, profile):
    columns = [f'{profile}_11__{family}' for family in model_browser.CLASSES]
    frame = pd.DataFrame(
        [list(probabilities) for _, probabilities in rows],
        index=[case_id for case_id, _ in rows],
        columns=columns,
    )
    frame['actual_class'] = 'SECRET_TRUTH'  # must never reach the browser output
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path)


def build_fixture(tmp_path, monkeypatch, overrides=None):
    root = tmp_path / 'repo'
    version = model_browser.core.VERSION
    published = root / 'docs' / 'benchmarks' / version
    artifacts = {}
    worlds = []
    for kind, seed in COHORTS:
        key = f'{kind}_{seed}'
        rows = (overrides or {}).get(key, ROWS[key])
        profile = PROFILE if kind == 'synb2b' else 'retained_v2'
        path = root / 'outputs' / version / 'worlds' / key / 'predictions.parquet'
        write_predictions(path, rows, profile)
        relative = f'worlds/{key}/predictions.parquet'
        artifacts[relative] = model_browser.sha(path)
        worlds.append({'kind': kind, 'seed': seed, 'records': len(rows)})

    write_json(published / 'freeze.json', {'fits': {
        f'{PROFILE}_11': {'threshold': .5}, 'retained_v2_11': {'threshold': .5}}})
    report = {
        'version': version, 'selected_profile': PROFILE, 'synthetic': True,
        'system2_used': False, 'promoted': False,
        'freeze_sha256': model_browser.sha(published / 'freeze.json'), 'worlds': worlds,
    }
    write_json(published / 'prediction_lock.json', {
        'freeze_sha256': report['freeze_sha256'], 'artifacts': artifacts})
    report['prediction_lock_sha256'] = model_browser.sha(published / 'prediction_lock.json')
    write_json(published / 'publication.json', {'version': version, 'local_artifacts': artifacts})
    write_json(published / 'report.json', report)
    monkeypatch.setattr(model_browser.pipeline, 'verify', lambda _root: report)
    monkeypatch.setattr(model_browser.core, 'cohorts', lambda role: COHORTS)
    return root, report


def test_views_report_counts_and_row_shape(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    all_rows = model_browser.browse(root, view='all', limit=50)
    assert all_rows['source_records'] == 10 and all_rows['total'] == 10
    assert all_rows['cohorts'] == ['synb2b_101', 'synb2b_102']
    assert all_rows['legal_labels_available'] is False

    alarms = model_browser.browse(root, view='alarms', limit=50)
    without = model_browser.browse(root, view='without_alarm', limit=50)
    assert alarms['total'] == 5 and without['total'] == 5
    assert all(row['alarm'] is True for row in alarms['rows'])
    assert all(row['alarm'] is False for row in without['rows'])
    assert {row['case_id'] for row in alarms['rows']} | {row['case_id'] for row in without['rows']} == {
        row['case_id'] for row in all_rows['rows']}
    assert all(set(row) == {'cohort', 'case_id', 'score', 'alarm', 'predicted_class'}
               for row in all_rows['rows'])


def test_predicted_family_filter(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    expected = {
        'invoice_repeat': 3, 'account_matching': 2, 'normal': 1,
        'outside': 2, 'insufficient_evidence': 2,
        'payment_validity': 0, 'payment_balance': 0,
    }
    for family, count in expected.items():
        result = model_browser.browse(root, family=family, view='all', limit=50)
        assert result['total'] == count, family
        assert all(row['predicted_class'] == family for row in result['rows']), family


def test_query_is_literal_and_case_insensitive(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    assert model_browser.browse(root, query='.*', view='all', limit=50)['total'] == 0
    bracket = model_browser.browse(root, query='[3]', view='all', limit=50)
    assert [row['case_id'] for row in bracket['rows']] == ['gamma[3]']
    alpha = model_browser.browse(root, query='alpha', view='all', limit=50)
    assert alpha['total'] == 2
    assert {row['case_id'] for row in alpha['rows']} == {'ALPHA-1', 'ALPHA-9'}


def test_cohort_filter_and_source_cohort_mismatch(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    result = model_browser.browse(root, cohort='synb2b_101', view='all', limit=50)
    assert result['total'] == 7 and result['source_records'] == 10
    assert {row['cohort'] for row in result['rows']} == {'synb2b_101'}
    with pytest.raises(ValueError, match='invalid_source_cohort'):
        model_browser.browse(root, cohort='finrca_201', view='all')


def test_pagination_is_stable_and_last_page_is_partial(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    full = model_browser.browse(root, view='all', limit=10)['rows']
    pages = [model_browser.browse(root, view='all', page=page, limit=3) for page in range(1, 5)]
    assert [len(result['rows']) for result in pages] == [3, 3, 3, 1]
    assert [row for result in pages for row in result['rows']] == full
    assert [row['case_id'] for row in model_browser.browse(root, view='all', page=1, limit=3)['rows']] == [
        row['case_id'] for row in pages[0]['rows']]
    scores = [row['score'] for row in full]
    assert scores == sorted(scores, reverse=True)
    assert pages[-1]['page'] == pages[-1]['pages'] == 4


def test_out_of_range_and_page_beyond_old_cap(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    with pytest.raises(model_browser.PageOutOfRange):
        model_browser.browse(root, view='all', page=5, limit=3)
    # Large positive pages are still valid requests until the range check.
    with pytest.raises(model_browser.PageOutOfRange):
        model_browser.browse(root, view='all', page=10001, limit=3)
    with pytest.raises(ValueError, match='invalid_prediction_page'):
        model_browser.browse(root, view='all', page=0)


def test_decode_cache_reads_unchanged_artifacts_once(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    calls = []
    original = model_browser.pd.read_parquet

    def counting(*args, **kwargs):
        calls.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(model_browser.pd, 'read_parquet', counting)
    model_browser.browse(root, view='all')
    assert len(calls) == 2  # one synb2b cohort artifact each, finrca is not requested
    model_browser.browse(root, view='all')
    assert len(calls) == 2


def test_changed_prediction_after_cache_fails_closed(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    model_browser.browse(root, view='all')
    changed = list(ROWS['synb2b_101'])
    changed[0] = ('ALPHA-1', (.10, .70, 0., 0., .20, 0.))
    write_predictions(
        root / 'outputs' / model_browser.core.VERSION / 'worlds/synb2b_101/predictions.parquet',
        changed, PROFILE)
    with pytest.raises(ValueError, match='prediction_integrity_failed'):
        model_browser.browse(root, view='all')


def test_malformed_probabilities_fail_closed(tmp_path, monkeypatch):
    root, _ = build_fixture(
        tmp_path, monkeypatch, overrides={'synb2b_101': [('bad', (.5, .5, .5, .5, .5, .5))]})
    with pytest.raises(ValueError, match='six finite class probabilities'):
        model_browser.browse(root, view='all')


def test_duplicate_identifiers_fail_closed(tmp_path, monkeypatch):
    duplicate = [('dup', ROWS['synb2b_101'][0][1]), ('dup', ROWS['synb2b_101'][1][1])]
    root, _ = build_fixture(tmp_path, monkeypatch, overrides={'synb2b_101': duplicate})
    with pytest.raises(ValueError, match='invalid_prediction_index'):
        model_browser.browse(root, view='all')


def test_record_count_mismatch_fails_closed(tmp_path, monkeypatch):
    root, report = build_fixture(tmp_path, monkeypatch)
    report['worlds'][0]['records'] += 1
    with pytest.raises(ValueError, match='invalid_prediction_index'):
        model_browser.browse(root, view='all')


def test_browse_never_needs_ground_truth(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)

    def forbidden(*_args, **_kwargs):
        raise AssertionError('ground truth must not be read')

    monkeypatch.setattr(model_browser.pipeline.v1, 'target_labels', forbidden)
    assert model_browser.browse(root, view='all')['total'] == 10


def test_output_does_not_leak_answer_columns(tmp_path, monkeypatch):
    root, _ = build_fixture(tmp_path, monkeypatch)
    result = model_browser.browse(root, view='all', limit=50)
    rendered = json.dumps(result)
    assert 'actual_class' not in rendered
    assert 'SECRET_TRUTH' not in rendered
    assert all('actual_class' not in row for row in result['rows'])
