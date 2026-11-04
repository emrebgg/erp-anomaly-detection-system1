import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from finrca_benchmark.core import write_once, sha
from joint_finance_v2 import core as old
from joint_finance_v3 import core, features, pipeline, worlds
from invoice_benchmark.features import NUMERIC_COLUMNS
from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS


def frame():
    columns = [*[f'history__{n}' for n in range(41)],
               *[f'relation__{n}' for n in range(117)], 'relations_observed',
               *['context__' + c for c in NUMERIC_COLUMNS],
               *['context__' + c for c in PAIR_COLUMNS], 'context_observed']
    return pd.DataFrame(np.ones((3, 232)), columns=columns, index=['a', 'b', 'c'])


def test_ablation_groups_share_identical_base_and_never_mutate_input():
    x = frame()
    definitions = features.groups(x.columns)
    assert {k: len(v) for k, v in definitions.items()} == {'base': 159, 'pairs': 182, 'history': 210, 'full': 232}
    base = features.select(x, 'base', definitions)
    for view in core.VIEWS:
        pd.testing.assert_frame_equal(base, features.select(x, view, definitions)[base.columns])
    removed = features.without_context(x)
    assert removed.filter(like='context__').isna().all().all()
    assert removed.context_observed.eq(0).all()
    pd.testing.assert_frame_equal(base, removed[base.columns])
    assert x.eq(1).all().all()


def test_feature_whitelist_rejects_poisoned_schema_and_nonfinite_values():
    x = frame()
    with pytest.raises(ValueError, match='schema'):
        features.groups([*x.columns, 'fraud_injected'])
    x.iloc[0, 0] = np.inf
    with pytest.raises(ValueError, match='Infinite'):
        features.select(x, 'full', features.groups(x.columns))


def test_new_roles_are_disjoint_and24_methods_predeclared():
    proposed = [s for role in ['calibration', 'test'] for _, s in core.cohorts(role)]
    used = old.SOURCE_CAL + old.FIN_CAL + old.SOURCE_TEST + old.FIN_TEST + old.SOURCE_TRAIN + old.FIN_TRAIN
    assert len(proposed) == len(set(proposed)) == 10
    assert not set(proposed) & set(used)
    assert len(core.methods()) == 24
    assert len({name for name, *_ in core.methods()}) == 24
    with pytest.raises(ValueError):
        core.cohorts('train')


def test_test_generation_requires_freeze_before_creating_directory(tmp_path):
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_TEST[0], 'test')
    assert not (out / 'worlds').exists()


def test_calibration_cannot_change_after_fitting_starts(tmp_path):
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    write_once(out / 'fits' / 'first.json', {})
    with pytest.raises(ValueError, match='fitting'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_CAL[0], 'calibration')
    assert not (out / 'worlds').exists()


def test_label_alignment_rejects_duplicate_missing_and_nonbinary(tmp_path):
    path = tmp_path / 'evaluation_labels.csv'
    path.write_text('case_id,y,type\nb,0,NORMAL\na,1,F01\n', encoding='utf8')
    assert pipeline.targets(tmp_path, ['a', 'b']).y.tolist() == [1, 0]
    for text in ['case_id,y,type\na,1,F01\na,0,NORMAL\n',
                 'case_id,y,type\na,2,F01\nb,0,NORMAL\n']:
        path.write_text(text, encoding='utf8')
        with pytest.raises(ValueError, match='labels|label'):
            pipeline.targets(tmp_path, ['a', 'b'])


def test_integrity_rejects_tampering_and_path_escape(tmp_path):
    path = tmp_path / 'feature.bin'
    path.write_bytes(b'original')
    entries = {'feature.bin': sha(path)}
    pipeline.check_files(tmp_path, entries)
    path.write_bytes(b'modified')
    with pytest.raises(ValueError, match='differs'):
        pipeline.check_files(tmp_path, entries)
    with pytest.raises(ValueError, match='differs'):
        pipeline.check_files(tmp_path, {'../outside': 'irrelevant'})


def test_evaluation_requires_prediction_lock_before_label_read(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'frozen', lambda root: (tmp_path, tmp_path, {}, {}))
    monkeypatch.setattr(pipeline, 'targets', lambda *args: pytest.fail('Labels opened before lock'))
    with pytest.raises(FileNotFoundError, match='prediction_lock.json'):
        pipeline.evaluate(tmp_path)


def test_modified_world_labels_fail_source_integrity(tmp_path):
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {})
    folder = out / 'worlds' / 'finrca_example'
    folder.mkdir(parents=True)
    path = folder / 'evaluation_labels.csv'
    path.write_text('case_id,y,type\na,1,F01\n', encoding='utf8')
    write_once(folder / 'generation.json', {'role': 'calibration', 'plan_sha256': sha(out / 'plan.json'),
        'files_sha256': {'evaluation_labels.csv': sha(path)}})
    pipeline.verify_world(tmp_path, folder, 'calibration')
    path.write_text('case_id,y,type\na,0,NORMAL\n', encoding='utf8')
    with pytest.raises(ValueError, match='differs'):
        pipeline.verify_world(tmp_path, folder, 'calibration')
