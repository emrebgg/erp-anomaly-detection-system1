"""Focused tests for the cartel benchmark package.

These tests use small synthetic frames only.  They never download data, touch
the pinned cache, or train the real models.
"""
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
import pytest

from cartel_benchmark import core, data, features, models, pipeline, splits


def _source_row(row_id):
    """One row containing every pinned-source column with inert defaults."""
    row = {name: None for name in data.REQUIRED_COLUMNS}
    row.update({
        'row_id': row_id,
        'country': 'DE',
        'tender_year': 2020,
        'buyer_id': 'B1',
        'bidder_id': 'S1',
        'main_cpv_2': '11',
        'main_cpv_3': '111',
        'main_cpv_3x': '111000',
        'main_cpv_4': '1110',
        'cartel_id': None,
        'is_cartel': pd.NA,
        'bid_iswinning': False,
        'lot_bidscount': 3,
        'singleb': False,
        'bid_isconsortium': False,
        'bid_issubcontracted': False,
        'bid_price': 100.0,
        'lot_estimatedprice': 100.0,
        'tender_estimatedprice': 1000.0,
        'tender_finalprice': 100.0,
    })
    for name in core.DATE_COLUMNS:
        row[name] = '2020-01-01'
    return row


def _source_frame(overrides):
    rows = []
    for index, values in enumerate(overrides):
        row = _source_row('R%d' % index)
        row.update(values)
        rows.append(row)
    return pd.DataFrame(rows, columns=list(data.REQUIRED_COLUMNS))


def _filter_fixture():
    losing = sorted(core.LOSING_COUNTRIES)
    overrides = []
    for index, country in enumerate(losing):
        overrides.append({
            'row_id': 'losing_' + country,
            'country': country,
            'bid_iswinning': False,
            'is_cartel': bool(index % 2),
            'cartel_id': 'LOSS%d' % index,
            'tender_year': 2020,
        })
    overrides.extend([
        {'row_id': 'keep_win', 'country': 'HU', 'bid_iswinning': True,
         'is_cartel': True, 'cartel_id': 'A', 'tender_year': 2020},
        {'row_id': 'keep_unknown', 'country': 'HU', 'bid_iswinning': pd.NA,
         'is_cartel': pd.NA, 'cartel_id': None, 'tender_year': 2020},
        {'row_id': 'keep_other', 'country': 'DE', 'bid_iswinning': False,
         'is_cartel': False, 'cartel_id': 'B', 'tender_year': 2020},
        {'row_id': 'year_losing', 'country': 'HU', 'bid_iswinning': False,
         'is_cartel': True, 'cartel_id': 'C', 'tender_year': core.EXCLUDED_YEAR},
        {'row_id': 'year_winning', 'country': 'DE', 'bid_iswinning': True,
         'is_cartel': False, 'cartel_id': 'D', 'tender_year': core.EXCLUDED_YEAR},
    ])
    return _source_frame(overrides), len(losing)


def test_filter_removes_only_exact_hu_se_pt_losers_and_excluded_year():
    frame, losing_count = _filter_fixture()
    assert sorted(core.LOSING_COUNTRIES) == ['HU', 'PT', 'SE']

    kept, audit = data.filter_frame(frame)

    assert set(kept['row_id']) == {'keep_win', 'keep_unknown', 'keep_other'}
    assert audit['losing_bid_rows_removed'] == losing_count + 1
    assert audit['excluded_2022_rows_removed'] == 2
    assert audit['rows_after_filters'] == 3
    assert core.EXCLUDED_YEAR not in set(kept['tender_year'])

    indexed = kept.set_index('row_id')
    # A winning bid in HU survives; an explicitly missing winning flag also
    # survives because only an explicit False is removed.
    assert indexed.loc['keep_win', 'bid_iswinning'] is True or bool(
        indexed.loc['keep_win', 'bid_iswinning'])
    assert pd.isna(indexed.loc['keep_unknown', 'bid_iswinning'])
    assert indexed.loc['keep_other', 'country'] == 'DE'


def test_unknown_labels_stay_unknown_and_are_not_negatives():
    frame, _ = _filter_fixture()
    kept, audit = data.filter_frame(frame)

    unknown = kept.set_index('row_id').loc['keep_unknown', 'is_cartel']
    assert pd.isna(unknown)
    assert audit['unknown_label_rows'] == 1
    assert audit['labeled_rows'] == 2
    assert audit['positive_rows'] == 1
    assert audit['negative_rows'] == 1

    labels = data.labels_for(kept, ['keep_win', 'keep_other'])
    assert labels.tolist() == [True, False]
    with pytest.raises(ValueError, match='Unknown or missing label'):
        data.labels_for(kept, ['keep_unknown'])


def test_filter_requires_at_least_two_cartel_groups():
    frame = _source_frame([
        {'row_id': 'a', 'is_cartel': True, 'cartel_id': 'ONLY',
         'country': 'DE', 'bid_iswinning': False},
        {'row_id': 'b', 'is_cartel': False, 'cartel_id': 'ONLY',
         'country': 'DE', 'bid_iswinning': False},
    ])
    with pytest.raises(ValueError, match='At least two cartel groups'):
        data.filter_frame(frame)


def _split_frame(n_groups=40, per_group=2):
    rows = []
    for group in range(n_groups):
        for member in range(per_group):
            rows.append({
                'row_id': 'G%03d_%d' % (group, member),
                'cartel_id': 'G%03d' % group,
                'is_cartel': bool(group % 2 == 0),
                'tender_year': 2018 + (group % 4),
            })
    return pd.DataFrame(rows)


def test_grouped_split_is_cartel_disjoint_with_both_classes():
    frame = _split_frame()
    result, summary = splits.assign_folds(frame)

    assert set(result['partition']) == set(core.PARTITIONS)
    spanning = result.groupby('cartel_id')['fold'].nunique()
    assert int(spanning.max()) == 1
    assert summary['groups_spanning_folds'] == 0

    group_sets = {
        name: set(result.loc[result['partition'].eq(name), 'cartel_id'])
        for name in core.PARTITIONS
    }
    for left_index, left in enumerate(core.PARTITIONS):
        for right in core.PARTITIONS[:left_index]:
            assert not (group_sets[left] & group_sets[right])

    for name in core.PARTITIONS:
        part = result.loc[result['partition'].eq(name)]
        assert part['is_cartel'].nunique() == 2
        assert summary['partitions'][name]['positives'] > 0
        assert summary['partitions'][name]['negatives'] > 0

    assert set(result.loc[result['fold'].eq(core.TEST_FOLD), 'partition']) == {'test'}
    assert set(result.loc[result['fold'].eq(core.CALIBRATION_FOLD), 'partition']) == {
        'calibration'}
    train_fold_rows = result.loc[result['fold'].isin(core.TRAIN_FOLDS), 'partition']
    assert set(train_fold_rows) == {'train'}


def test_grouped_split_rejects_single_class_frame():
    frame = _split_frame()
    frame['is_cartel'] = True
    with pytest.raises(ValueError, match='Both labels are required'):
        splits.assign_folds(frame)


def _feature_row(row_id, **overrides):
    values = {
        'row_id': row_id,
        'country': 'AA',
        'main_cpv_2': '11',
        'bidder_id': 'S1',
        'buyer_id': 'B1',
        'tender_year': 2020,
        'bid_price': 100.0,
        'lot_estimatedprice': 100.0,
    }
    values.update(overrides)
    row = _source_row(row_id)
    row.update(values)
    return row


def _feature_frames():
    train = pd.DataFrame([
        _feature_row('t1', bidder_id='S1', buyer_id='B1', bid_price=100.0),
        _feature_row('t2', bidder_id='S1', buyer_id='B2', bid_price=100.0),
        _feature_row('t3', bidder_id='S2', buyer_id='B1', bid_price=120.0),
        _feature_row('t4', bidder_id='S2', buyer_id='B2', bid_price=80.0),
    ], columns=list(data.REQUIRED_COLUMNS))
    heldout = pd.DataFrame([
        _feature_row('h1', bidder_id='NEW', buyer_id='B1', bid_price=60.0),
        _feature_row('h2', bidder_id='NEW', buyer_id='B1', bid_price=60.0),
        _feature_row('h3', bidder_id='NEW', buyer_id='B1', bid_price=60.0),
        _feature_row('h4', bidder_id='NEW', buyer_id='B1', bid_price=60.0),
        _feature_row('h5', bidder_id='S1', buyer_id='NEWB', country='ZZ',
                      main_cpv_2='99', bid_price=60.0),
    ], columns=list(data.REQUIRED_COLUMNS))
    return train, heldout


def test_context_features_are_train_only_and_unchanged_by_heldout_values():
    train, heldout = _feature_frames()
    context = features.ContextFeatures()
    train_context = context.fit_transform(train)

    heldout_context = context.transform(heldout)
    train_context_again = context.transform(train)

    pd.testing.assert_frame_equal(train_context, train_context_again)
    assert (train_context_again['ctx__country_cpv_relative_median'] == 1.0).all()

    # Heldout rows all use 0.6, which would lower the median if they leaked
    # into fitting.  The training-only median remains 1.0.
    assert (heldout_context.iloc[:4]['ctx__country_cpv_relative_median'] == 1.0).all()
    assert (heldout_context.iloc[:4]['ctx__relative_above_country_cpv_median'] == 0.0).all()
    assert heldout_context.iloc[0]['ctx__supplier_count'] == 0.0
    assert heldout_context.iloc[0]['ctx__buyer_count'] == 2.0
    assert heldout_context.iloc[4]['ctx__country_cpv_median_missing'] == 1.0
    assert pd.isna(heldout_context.iloc[4]['ctx__country_cpv_relative_median'])
    assert heldout_context.iloc[4]['ctx__supplier_count'] == 2.0
    assert heldout_context.iloc[4]['ctx__supplier_market_diversity'] == 1.0


def test_base_features_ignore_unseen_categories_without_new_columns():
    train, heldout = _feature_frames()
    base = features.BaseFeatures()
    train_base = base.fit_transform(train)
    heldout_base = base.transform(heldout)

    assert list(heldout_base.columns) == list(train_base.columns)
    assert 'country=AA' in train_base.columns
    assert 'main_cpv_2=11' in train_base.columns
    assert 'country=ZZ' not in train_base.columns
    assert 'main_cpv_2=99' not in train_base.columns
    one_hot = heldout_base.filter(like='country=').iloc[4]
    assert one_hot.sum() == 0.0
    assert heldout_base.filter(like='main_cpv_2=').iloc[4].sum() == 0.0


def test_target_identifiers_are_poison_for_but_absent_from_matrices():
    train, heldout = _feature_frames()

    def poison(frame, flip):
        result = frame.copy()
        result['is_cartel'] = [bool((index + flip) % 2)
                               for index in range(len(result))]
        result['cartel_id'] = ['C%d_%d' % (flip, index)
                               for index in range(len(result))]
        return result

    train_a, heldout_a = poison(train, 0), poison(heldout, 0)
    train_b, heldout_b = poison(train, 1), poison(heldout, 1)

    _, _, matrices_a = features.matrices(train_a, heldout_a)
    _, _, matrices_b = features.matrices(train_b, heldout_b)

    for variant in ('base', 'context'):
        for matrix in matrices_a[variant] + matrices_b[variant]:
            assert 'is_cartel' not in matrix.columns
            assert 'cartel_id' not in matrix.columns
            assert not (set(matrix.columns) & set(core.FORBIDDEN_FEATURE_COLUMNS))
        pd.testing.assert_frame_equal(matrices_a[variant][0],
                                      matrices_b[variant][0])
        pd.testing.assert_frame_equal(matrices_a[variant][1],
                                      matrices_b[variant][1])


def test_source_rejects_checksum_mismatch_and_preserves_pinned_bytes(tmp_path):
    root = tmp_path / 'root'
    manifest_path = root / core.DATA_MANIFEST_REL
    data_path = root / core.DATA_REL
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.parent.mkdir(parents=True, exist_ok=True)

    payload = b'pinned-cache-bytes'
    data_path.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    manifest_path.write_text(json.dumps({
        'files': {'cartels_labeled.parquet': {'sha256': digest, 'rows': 1}},
    }), encoding='utf8')

    resolved, loaded_manifest, actual = data.source(root)
    assert resolved == data_path.resolve()
    assert loaded_manifest['files']['cartels_labeled.parquet']['sha256'] == digest
    assert actual == digest

    data_path.write_bytes(payload + b'-tampered')
    with pytest.raises(ValueError, match='SHA256'):
        data.source(root)


def test_frozen_artifacts_are_never_overwritten(tmp_path):
    matrix_path = tmp_path / 'matrix.npz'
    pipeline._save_npz_once(matrix_path, a=np.array([1, 2]))
    with pytest.raises(FileExistsError):
        pipeline._save_npz_once(matrix_path, a=np.array([9, 9]))
    with np.load(matrix_path) as saved:
        assert saved['a'].tolist() == [1, 2]

    model_path = tmp_path / 'model.joblib'
    models.save({'weight': 1}, model_path, 'hgb')
    with pytest.raises(FileExistsError):
        models.save({'weight': 2}, model_path, 'hgb')
    assert joblib.load(model_path) == {'weight': 1}


def test_threshold_is_selected_on_calibration_scores_only():
    threshold, audit = models.select_threshold(
        [True, False, False, False], [0.9, 0.8, 0.1, 0.05], 0.9)
    assert threshold == pytest.approx(0.9)
    assert audit['selected_on'] == 'calibration'
    assert audit['rule'] == 'precision_floor_max_recall'
    with pytest.raises(ValueError, match='both classes'):
        models.select_threshold([True, True], [0.9, 0.8])


def test_evaluation_requires_prediction_lock_before_reading_labels(tmp_path, monkeypatch):
    with pytest.raises(FileExistsError):
        pipeline.read_locked_test_labels(tmp_path)

    root = tmp_path / 'run'
    _, out = pipeline.paths(root)
    out.mkdir(parents=True)
    (out / 'labels_test.parquet').write_bytes(b'not read without a lock')
    with pytest.raises(FileExistsError):
        pipeline.read_locked_test_labels(root)

    opened = {'labels': False}

    def poisoned_read_labels(*args, **kwargs):
        opened['labels'] = True
        raise AssertionError('test labels opened before a prediction lock')

    monkeypatch.setattr(pipeline, '_read_labels', poisoned_read_labels)
    with pytest.raises((FileNotFoundError, ValueError, KeyError)):
        pipeline.evaluate(root)
    assert opened['labels'] is False
