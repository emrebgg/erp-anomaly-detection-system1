"""Preparation, training, prediction, evaluation, and verification phases.

The phases are deliberately separate.  ``prepare`` registers a fixed partition;
``train`` may read only train/calibration labels; ``predict`` locks every score;
only ``evaluate`` opens the held-out labels.  Existing artifacts are verified on
resume and are never overwritten.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import core, data, features, models, splits

TOP_FRACTIONS = (0.01, 0.05)
BOOTSTRAP_REPEATS = 200


def paths(root):
    root = Path(root).resolve()
    return root, root / core.OUTPUT_REL


def _doc_paths(root):
    root = Path(root).resolve()
    return root, root / core.DOCS_REL


def _versions():
    names = ('numpy', 'pandas', 'scikit-learn', 'joblib', 'catboost')
    result = {}
    for name in names:
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def _verify_code(root, record):
    core.verify_checksums(root, record['code_sha256'], 'Frozen code')


def _verify_source(root, plan):
    _, _, checksum = data.source(root)
    if checksum != plan['data_sha256']:
        raise ValueError('Pinned labeled cache differs from the registered plan')
    manifest_sha = core.sha(root / core.DATA_MANIFEST_REL)
    if manifest_sha != plan['data_manifest_sha256']:
        raise ValueError('Pinned cache manifest differs from the registered plan')


def _verify_plan(root, out):
    plan = core.read(out / 'plan.json')
    _verify_code(root, plan)
    _verify_source(root, plan)
    core.verify_checksums(out, plan['artifact_sha256'], 'Frozen partition')
    return plan


def _verify_freeze(out, plan, freeze):
    if freeze['plan_sha256'] != core.sha(out / 'plan.json'):
        raise ValueError('Freeze does not belong to the registered plan')
    if freeze['data_sha256'] != plan['data_sha256']:
        raise ValueError('Freeze source differs from the registered source')
    core.verify_checksums(out, freeze['artifacts'], 'Frozen model')
    expected = {(v + '_' + m, int(s)) for v in core.VARIANTS for m in core.LEARNERS for s in core.SEEDS}
    actual = {(entry['candidate'], entry['seed']) for entry in freeze['models']}
    if len(freeze['models']) != len(expected) or actual != expected:
        raise ValueError('Incomplete frozen model set')
    for entry in freeze['models']:
        if entry['file'] not in freeze['artifacts'] or not np.isfinite(entry['threshold']):
            raise ValueError('Unbound model or threshold')
    return freeze


def _verify_lock(out, freeze, lock):
    if lock['freeze_sha256'] != core.sha(out / 'freeze.json'):
        raise ValueError('Prediction lock does not belong to the frozen models')
    if lock.get('test_labels_read') is not False:
        raise ValueError('Prediction lock must have been written before labels')
    core.verify_checksums(out, lock['artifacts'], 'Frozen prediction')
    expected = {f"prediction_{entry['candidate']}_{entry['seed']}.npz" for entry in freeze['models']}
    if set(lock['artifacts']) != expected:
        raise ValueError('Incomplete prediction lock')
    return lock


def _locked(root):
    root, out = paths(root)
    plan = _verify_plan(root, out)
    freeze = _verify_freeze(out, plan, core.read(out / 'freeze.json'))
    lock = _verify_lock(out, freeze, core.read(out / 'prediction_lock.json'))
    return plan, freeze, lock


def _write_parquet_once(path, frame):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError('Preserve frozen partition artifact: ' + str(path))
    frame.to_parquet(path, index=False)


def _save_npz_once(path, **arrays):
    path = Path(path)
    if path.exists():
        raise FileExistsError('Preserve frozen matrix: ' + str(path))
    np.savez_compressed(path, **arrays)


def _ensure_absent(out, names):
    existing = [name for name in names if (out / name).exists()]
    if existing:
        raise FileExistsError('Partial or foreign artifacts exist without a freeze: '
                              + ', '.join(existing))


def _partition_frame(known, name):
    frame = known.loc[known['partition'].eq(name), ['row_id', *features.RAW_REQUIRED]]
    if frame.row_id.duplicated().any():
        raise ValueError('Partition row identities must be unique')
    return frame.reset_index(drop=True)


def _partition_labels(known, name):
    part = known.loc[known['partition'].eq(name)]
    frame = pd.DataFrame({
        'row_id': part['row_id'].to_numpy(),
        'is_cartel': part['is_cartel'].astype(bool).to_numpy(),
        'cartel_id': part['cartel_id'].astype(str).to_numpy(),
    })
    if frame.row_id.duplicated().any():
        raise ValueError('Partition labels must have unique row identities')
    return frame


def _supplier_overlap(known):
    keys = {
        name: set(known.loc[known['partition'].eq(name), 'bidder_id']
                  .dropna().astype(str))
        for name in core.PARTITIONS
    }
    result = {'unit': 'bidder_id', 'pairs': {}}
    for index, left in enumerate(core.PARTITIONS):
        for right in core.PARTITIONS[:index]:
            shared = keys[left] & keys[right]
            result['pairs'][left + '_vs_' + right] = {
                'shared_suppliers': int(len(shared)),
                left + '_suppliers': int(len(keys[left])),
                right + '_suppliers': int(len(keys[right])),
                'test_supplier_share': (float(len(shared) / len(keys['test']))
                                        if 'test' in (left, right) and keys['test'] else None),
            }
    return result


def _label_period(known):
    years = pd.to_numeric(known['tender_year'], errors='coerce')
    finite = years[np.isfinite(years)]
    return {
        'column': 'tender_year',
        'excluded_year': core.EXCLUDED_YEAR,
        'observed_min': None if not len(finite) else float(finite.min()),
        'observed_max': None if not len(finite) else float(finite.max()),
        'date_columns_excluded': list(core.DATE_COLUMNS),
        'meaning': ('tender_year is a retrospective period descriptor, not a validated calendar '
                    'date. Publisher date offsets are excluded. The 2022 period is removed by the '
                    'publisher filter. Evaluation is not a temporal forecast.'),
    }


def _expected_model_names():
    return [f'model_{variant}_{learner}_{seed}'
            for variant in core.VARIANTS
            for learner in core.LEARNERS
            for seed in core.SEEDS]


def prepare(root):
    root, out = paths(root)
    plan_path = out / 'plan.json'
    if plan_path.exists():
        return _verify_plan(root, out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError('Partial artifacts exist without plan.json; refusing overwrite')

    frame, manifest, checksum = data.load_pinned(root)
    filtered, audit = data.filter_frame(frame)
    assigned, split_summary = splits.assign_folds(filtered)
    known = assigned.loc[assigned['partition'].isin(core.PARTITIONS)].copy()
    if len(known) != audit['labeled_rows']:
        raise ValueError('Labeled rows do not all receive a model partition')

    for name in core.PARTITIONS:
        _write_parquet_once(out / f'partition_{name}.parquet', _partition_frame(known, name))
        _write_parquet_once(out / f'labels_{name}.parquet', _partition_labels(known, name))
    assignments = known[['row_id', 'fold', 'partition']].reset_index(drop=True)
    _write_parquet_once(out / 'partitions.parquet', assignments)

    artifact_names = ['partitions.parquet']
    artifact_names += [f'partition_{name}.parquet' for name in core.PARTITIONS]
    artifact_names += [f'labels_{name}.parquet' for name in core.PARTITIONS]
    artifacts = core.checksums(out, artifact_names)

    plan = {
        'version': core.VERSION,
        'source': core.SOURCE,
        'data_rel': core.DATA_REL,
        'data_sha256': checksum,
        'data_manifest_rel': core.DATA_MANIFEST_REL,
        'data_manifest_sha256': core.sha(root / core.DATA_MANIFEST_REL),
        'publisher_code_rel': core.PUBLISHER_CODE_REL,
        'code_sha256': core.checksums(root, core.CODE),
        'artifact_sha256': artifacts,
        'feature_columns': ['row_id', *features.RAW_REQUIRED],
        'filter_audit': audit,
        'split': split_summary,
        'supplier_overlap': _supplier_overlap(known),
        'label_period': _label_period(known),
        'candidates': list(core.CANDIDATES),
        'seeds': list(core.SEEDS),
        'variants': list(core.VARIANTS),
        'learners': list(core.LEARNERS),
        'fit_count': len(core.CANDIDATES) * len(core.SEEDS),
        'parameters': {'catboost': dict(core.CATBOOST_PARAMETERS),
                       'hgb': dict(core.HGB_PARAMETERS)},
        'threshold_rule': ('Calibration only: maximum recall among observed score thresholds with '
                           'precision >= .9; if none, maximum F1. No test threshold selection.'),
        'selection': 'No candidate or seed selection on test. All 12 frozen fits are reported.',
        'scope': ('Grouped cartel-screen comparison on a pinned labeled cache. Not a replication '
                  'of the publisher R pipeline, not state of the art, and not a production '
                  'promotion.'),
        'claims': {'paper_replication': False, 'state_of_the_art': False,
                   'production_promotion': False,
                   'statement': ('Independent grouped benchmark. Results do not reproduce the '
                                 'publisher paper and do not support a production claim.')},
        'versions': _versions(),
    }
    core.write_json_once(plan_path, plan)
    return plan


def _read_partition(out, name):
    path = out / f'partition_{name}.parquet'
    frame = pd.read_parquet(path)
    expected = ['row_id', *features.RAW_REQUIRED]
    if list(frame.columns) != expected:
        raise ValueError('Partition feature schema differs: ' + name)
    if frame.row_id.isna().any() or frame.row_id.duplicated().any():
        raise ValueError('Partition identities must be nonmissing and unique: ' + name)
    # Grouping identifiers are allowed model inputs.  Labels and the cartel
    # grouping target are not.
    if {'is_cartel', 'cartel_id'} & set(frame.columns):
        raise ValueError('Partition contains label columns: ' + name)
    return frame


def _read_labels(out, name, allow_test=False):
    if name == 'test' and not allow_test:
        raise ValueError('Test labels are sealed until predictions are locked')
    if name not in core.PARTITIONS:
        raise ValueError('Unknown label partition: ' + str(name))
    path = out / f'labels_{name}.parquet'
    frame = pd.read_parquet(path)
    if list(frame.columns) != ['row_id', 'is_cartel', 'cartel_id']:
        raise ValueError('Label schema differs: ' + name)
    if frame.row_id.isna().any() or frame.row_id.duplicated().any():
        raise ValueError('Label identities must be nonmissing and unique: ' + name)
    if frame.is_cartel.isna().any() or frame.cartel_id.isna().any():
        raise ValueError('Partition labels must be known and grouped: ' + name)
    return frame


def _aligned_labels(labels, row_ids):
    if pd.Index(row_ids).has_duplicates or labels.row_id.duplicated().any():
        raise ValueError('Duplicate label/prediction identities')
    values = labels.set_index('row_id').reindex(pd.Index(row_ids))
    if values['is_cartel'].isna().any():
        raise ValueError('A partition row has no aligned label')
    y = np.asarray(values['is_cartel'], dtype=bool)
    groups = values['cartel_id'].astype(str).to_numpy()
    return y, groups


def train(root):
    root, out = paths(root)
    freeze_path = out / 'freeze.json'
    if freeze_path.exists():
        plan = _verify_plan(root, out)
        return _verify_freeze(out, plan, core.read(freeze_path))
    plan = _verify_plan(root, out)
    expected = ['preprocessor_base.joblib', 'preprocessor_context.joblib',
                'matrices_train.npz', 'matrices_calibration.npz', 'validation.json']
    expected += [name + ('.cbm' if name.startswith('model_') and '_catboost_' in name else '.joblib')
                 for name in _expected_model_names()]
    _ensure_absent(out, expected)

    train_features = _read_partition(out, 'train')
    calibration_features = _read_partition(out, 'calibration')
    y_train, _ = _aligned_labels(_read_labels(out, 'train'), train_features.row_id)
    y_calibration, _ = _aligned_labels(_read_labels(out, 'calibration'),
                                       calibration_features.row_id)

    x_train = train_features.drop(columns='row_id')
    x_calibration = calibration_features.drop(columns='row_id')
    base, context, matrices = features.matrices(x_train, x_calibration)

    joblib.dump(base, out / 'preprocessor_base.joblib')
    joblib.dump(context, out / 'preprocessor_context.joblib')
    # Matrices are saved for train/calibration only, with labels, and never for
    # the held-out partition.
    _save_npz_once(out / 'matrices_train.npz', **{
        'base': matrices['base'][0].to_numpy(float),
        'context': matrices['context'][0].to_numpy(float),
        'is_cartel': y_train,
    })
    _save_npz_once(out / 'matrices_calibration.npz', **{
        'base': matrices['base'][1].to_numpy(float),
        'context': matrices['context'][1].to_numpy(float),
        'is_cartel': y_calibration,
    })

    model_entries = []
    validation_runs = []
    y_fit = y_train.astype(np.int8)
    y_threshold = y_calibration.astype(np.int8)
    for variant in core.VARIANTS:
        train_matrix, calibration_matrix = matrices[variant]
        x_fit = train_matrix.to_numpy(float)
        x_cal = calibration_matrix.to_numpy(float)
        for learner in core.LEARNERS:
            for seed in core.SEEDS:
                model = models.build(learner, seed)
                start = time.perf_counter()
                with threadpool_limits(limits=4):
                    model.fit(x_fit, y_fit)
                    fit_seconds = time.perf_counter() - start
                    calibration_scores = models.positive_scores(model, x_cal)
                threshold, selection = models.select_threshold(
                    y_threshold, calibration_scores, core.THRESHOLD_PRECISION)
                name = f'model_{variant}_{learner}_{seed}'
                suffix = '.cbm' if learner == 'catboost' else '.joblib'
                filename = name + suffix
                models.save(model, out / filename, learner)
                candidate = variant + '_' + learner
                entry = {'candidate': candidate, 'variant': variant,
                         'learner': learner, 'seed': int(seed),
                         'file': filename, 'threshold': float(threshold),
                         'fit_seconds': fit_seconds,
                         'calibration_selection': selection}
                model_entries.append(entry)
                validation_runs.append(entry)
                print('Fitted and thresholded', candidate, 'seed', seed,
                      'threshold', threshold, flush=True)

    if len(model_entries) != plan['fit_count']:
        raise ValueError('Fit count differs from the registered plan')
    validation = {'version': core.VERSION, 'plan_sha256': core.sha(out / 'plan.json'),
                  'fits': validation_runs, 'fit_count': len(validation_runs),
                  'calibration_rows': int(len(y_calibration)),
                  'calibration_positives': int(y_calibration.sum()),
                  'selection': 'Calibration only. Model and seed selection on test is forbidden.',
                  'test_labels_used': False}
    core.write_json_once(out / 'validation.json', validation)

    artifact_names = ['preprocessor_base.joblib', 'preprocessor_context.joblib',
                      'matrices_train.npz', 'matrices_calibration.npz', 'validation.json']
    artifact_names += [entry['file'] for entry in model_entries]
    artifacts = core.checksums(out, artifact_names)
    thresholds = {f"{entry['candidate']}@{entry['seed']}": entry['threshold']
                  for entry in model_entries}
    freeze = {'version': core.VERSION,
              'plan_sha256': core.sha(out / 'plan.json'),
              'data_sha256': plan['data_sha256'],
              'models': model_entries,
              'thresholds': thresholds,
              'fit_count': len(model_entries),
              'parameters': plan['parameters'],
              'artifacts': artifacts,
              'labels_used': ['train', 'calibration'],
              'test_labels_used': False}
    core.write_json_once(freeze_path, freeze)
    return freeze


def predict(root):
    root, out = paths(root)
    lock_path = out / 'prediction_lock.json'
    if lock_path.exists():
        plan, freeze, lock = _locked(root)
        return lock
    plan = _verify_plan(root, out)
    freeze = _verify_freeze(out, plan, core.read(out / 'freeze.json'))

    prediction_names = [f"prediction_{entry['candidate']}_{entry['seed']}.npz"
                        for entry in freeze['models']]
    _ensure_absent(out, prediction_names)

    base = joblib.load(out / 'preprocessor_base.joblib')
    context = joblib.load(out / 'preprocessor_context.joblib')
    test_features = _read_partition(out, 'test')
    row_ids = test_features.row_id.to_numpy()
    x_test = test_features.drop(columns='row_id')
    base_matrix = base.transform(x_test)
    context_matrix = pd.concat([base_matrix, context.transform(x_test)], axis=1)
    matrices = {'base': base_matrix, 'context': context_matrix}

    artifacts = {}
    for entry in freeze['models']:
        model = models.load(out / entry['file'], entry['learner'])
        with threadpool_limits(limits=4):
            scores = models.positive_scores(model, matrices[entry['variant']].to_numpy(float))
        if len(scores) != len(row_ids):
            raise ValueError('Prediction row count differs')
        name = f"prediction_{entry['candidate']}_{entry['seed']}.npz"
        if (out / name).exists():
            raise FileExistsError('Preserve prediction: ' + name)
        np.savez_compressed(out / name, row_id=row_ids, score=scores,
                            threshold=np.asarray(entry['threshold']))
        artifacts[name] = core.sha(out / name)

    lock = {'version': core.VERSION,
            'plan_sha256': core.sha(out / 'plan.json'),
            'freeze_sha256': core.sha(out / 'freeze.json'),
            'artifacts': artifacts,
            'test_rows': int(len(row_ids)),
            'fit_count': len(freeze['models']),
            'test_labels_read': False,
            'predictions_locked_before_labels': True,
            'statement': 'All 12 fitted models scored the test partition before labels were read.'}
    if len(artifacts) != plan['fit_count']:
        raise ValueError('Prediction count differs from the registered fit count')
    core.write_json_once(lock_path, lock)
    print('Locked', len(artifacts), 'test predictions before opening labels', flush=True)
    return lock


def read_locked_test_labels(root):
    """Open held-out labels only after verifying the prediction lock."""
    root, out = paths(root)
    if not (out / 'prediction_lock.json').is_file():
        raise FileExistsError('Prediction lock is required before test labels')
    _locked(root)
    return _read_labels(out, 'test', allow_test=True)


def _research_metrics():
    import research_metrics
    return research_metrics


def _flat_metrics(run):
    metrics = run['test']
    budgets = run['top_budget']
    return {
        'precision': metrics['precision'],
        'recall': metrics['recall'],
        'f1': metrics['f1'],
        'average_precision': metrics['average_precision'],
        'roc_auc': metrics['roc_auc'],
        'false_alarms_per_10000_negatives': metrics['false_alarms_per_10000_negatives'],
        'top_1pct_precision': budgets['0.01']['precision'],
        'top_1pct_recall': budgets['0.01']['recall'],
        'top_5pct_precision': budgets['0.05']['precision'],
        'top_5pct_recall': budgets['0.05']['recall'],
    }


def _stats(values):
    finite = [float(value) for value in values
              if value is not None and np.isfinite(float(value))]
    if not finite:
        return {'mean': None, 'std': None, 'n': 0}
    return {'mean': float(np.mean(finite)),
            'std': float(np.std(finite, ddof=1)) if len(finite) > 1 else 0.0,
            'n': len(finite)}


def _seed_summary(runs):
    result = {}
    for candidate in core.CANDIDATES:
        rows = [_flat_metrics(run) for run in runs if run['candidate'] == candidate]
        result[candidate] = {key: _stats([row[key] for row in rows])
                             for key in rows[0]} if rows else {}
    return result


def _write_text_doc(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_text(encoding='utf8') != text:
            raise ValueError('Published metadata differs: ' + str(path))
        return
    core.write_text_once(path, text)


def _write_json_doc(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if core.read(path) != core.jsonable(value):
            raise ValueError('Published metadata differs: ' + str(path))
        return
    core.write_json_once(path, value)


def _publish(root, report, manifest):
    root, docs = _doc_paths(root)
    report_path = root / core.OUTPUT_REL / 'report.json'
    manifest_path = root / core.OUTPUT_REL / 'manifest.json'
    report_sha = core.sha(report_path)
    manifest_sha = core.sha(manifest_path)
    readme_path = docs / 'README.md'
    text = '\n'.join([
        '# cartel_grouped_v1',
        '',
        'Small metadata record for a grouped cartel-screen comparison.',
        '',
        '- Report: `' + core.OUTPUT_REL + '/report.json`',
        '- Manifest: `' + core.OUTPUT_REL + '/manifest.json`',
        '- Report SHA256: `' + report_sha + '`',
        '- Manifest SHA256: `' + manifest_sha + '`',
        '- Fits: ' + str(manifest['fit_count']),
        '- Seeds: ' + ', '.join(str(seed) for seed in core.SEEDS),
        '- Unique test rows: ' + str(report['test']['unique_rows']),
        '',
        report['claims']['statement'],
        '',
        'The three seeds score the same unique test rows; they are not independent',
        'datasets. The cartel-group bootstrap is conditional on fixed scores.',
        '',
        'Reports are retrospective, not a publisher replication, not a state-of-the-art',
        'claim, and not a production promotion.',
        '',
    ])
    _write_text_doc(readme_path, text)
    metadata = {
        'version': core.VERSION,
        'report_rel': core.OUTPUT_REL + '/report.json',
        'manifest_rel': core.OUTPUT_REL + '/manifest.json',
        'report_sha256': report_sha,
        'manifest_sha256': manifest_sha,
        'readme_sha256': core.sha(readme_path),
        'fit_count': manifest['fit_count'],
        'unique_test_rows': report['test']['unique_rows'],
        'unique_test_groups': report['test']['unique_groups'],
        'claims': report['claims'],
    }
    _write_json_doc(docs / 'metadata.json', metadata)
    names = ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json', 'manifest.json']
    for name in names:
        target = docs / name
        original = root / core.OUTPUT_REL / name
        if target.exists() and core.sha(target) != core.sha(original):
            raise ValueError('Published snapshot differs: ' + name)
        if not target.exists():
            target.write_bytes(original.read_bytes())
    _write_json_doc(docs / 'publication.json', {'version': core.VERSION, 'promoted': False,
        'metadata_sha256': {name: core.sha(docs / name) for name in names}})
    return metadata


def evaluate(root):
    root, out = paths(root)
    if (out / 'report.json').exists():
        if not (out / 'manifest.json').exists():
            raise FileExistsError('Report exists without a manifest; refusing overwrite')
        report = verify(root)
        _publish(root, report, core.read(out / 'manifest.json'))
        return report

    plan, freeze, lock = _locked(root)
    rm = _research_metrics()
    test_features = _read_partition(out, 'test')
    labels = read_locked_test_labels(root)
    y, groups = _aligned_labels(labels, test_features.row_id)
    row_ids = test_features.row_id.to_numpy()
    y_int = y.astype(int)

    scores_by = {}
    runs = []
    for entry in freeze['models']:
        name = f"prediction_{entry['candidate']}_{entry['seed']}.npz"
        with np.load(out / name, allow_pickle=False) as saved:
            if not np.array_equal(row_ids, saved['row_id']):
                raise ValueError('Prediction identities differ from the test partition')
            scores = np.asarray(saved['score'], dtype=float)
        if not np.isfinite(scores).all():
            raise ValueError('Frozen prediction contains a non-finite score')
        scores_by[(entry['candidate'], entry['seed'])] = scores

        metrics = rm.binary_metrics(y_int, scores, threshold=entry['threshold'])
        budgets = rm.top_budget_metrics(y_int, scores, fractions=TOP_FRACTIONS)
        top_budget = {f'{fraction:.2f}': budgets[fraction] for fraction in TOP_FRACTIONS}
        runs.append({'candidate': entry['candidate'],
                     'variant': entry['variant'],
                     'learner': entry['learner'],
                     'fit_seed': entry['seed'],
                     'threshold': entry['threshold'],
                     'calibration_selection': entry['calibration_selection'],
                     'test': metrics,
                     'top_budget': top_budget})

    bootstraps = []
    comparisons = (('primary_vs_primary_baseline', core.PRIMARY_BASELINE),
                   ('primary_vs_ablation', core.ABLATION_CANDIDATE))
    for seed in core.SEEDS:
        primary = scores_by[(core.PRIMARY_CANDIDATE, seed)]
        for label, other in comparisons:
            bootstrap = rm.paired_ap_bootstrap(
                y_int, primary, scores_by[(other, seed)], groups,
                repeats=BOOTSTRAP_REPEATS, seed=rm.DEFAULT_BOOTSTRAP_SEED)
            bootstrap.update({'comparison': label,
                              'candidate': core.PRIMARY_CANDIDATE,
                              'baseline': other,
                              'fit_seed': int(seed),
                              'bootstrap_seed': int(rm.DEFAULT_BOOTSTRAP_SEED)})
            bootstraps.append(bootstrap)

    summary = _seed_summary(runs)
    report = {
        'version': core.VERSION,
        'promoted': False,
        'source': core.SOURCE,
        'data_sha256': plan['data_sha256'],
        'scope': plan['scope'],
        'claims': plan['claims'],
        'label_period': plan['label_period'],
        'source_filter_counts': plan['filter_audit'],
        'supplier_overlap': plan['supplier_overlap'],
        'split': plan['split'],
        'test': {
            'unique_rows': int(len(y)),
            'unique_groups': int(len(np.unique(groups))),
            'positives': int(y.sum()),
            'negatives': int((~y).sum()),
            'seeds': list(core.SEEDS),
            'fits': len(runs),
            'reuse_statement': ('All ' + str(len(runs)) + ' frozen fits score the same '
                                + str(len(y)) + ' unique test rows. Seeds are repeated fits, '
                                'not independent datasets or multiplied observations.'),
        },
        'frozen': {
            'thresholds': freeze['thresholds'],
            'threshold_rule': plan['threshold_rule'],
            'model_count': len(freeze['models']),
            'plan_sha256': core.sha(out / 'plan.json'),
            'freeze_sha256': core.sha(out / 'freeze.json'),
            'prediction_lock_sha256': core.sha(out / 'prediction_lock.json'),
            'test_labels_used_for_training': False,
        },
        'runs': runs,
        'seed_summary': summary,
        'seed_selection': 'None. Every frozen fit and seed is reported; no test-based selection.',
        'paired_ap_bootstrap': bootstraps,
        'bootstrap_unit': 'cartel group',
        'bootstrap_repeats': BOOTSTRAP_REPEATS,
        'metric_source': 'research_metrics.binary_metrics, top_budget_metrics, paired_ap_bootstrap',
        'limitations': [
            'A single fixed five-fold grouped split; no repeated outer splits.',
            'Three seeds share the same test rows and are not independent datasets.',
            'The group bootstrap is conditional on fixed scores and observed groups.',
            'No publisher R-pipeline replication and no state-of-the-art claim.',
            'Retrospective labeled cache; tender_year is a period descriptor, not a forecast.',
            'No test-selected threshold, no post-test model selection, no production promotion.',
            'Unknown labels remain unknown and are excluded rather than treated as negatives.',
        ],
    }
    core.write_json_once(out / 'report.json', report)

    artifact_names = {'plan.json', 'freeze.json', 'prediction_lock.json', 'report.json'}
    artifact_names.update(plan['artifact_sha256'])
    artifact_names.update(freeze['artifacts'])
    artifact_names.update(lock['artifacts'])
    artifact_names.discard('manifest.json')
    manifest = {
        'version': core.VERSION,
        'code_sha256': plan['code_sha256'],
        'artifacts': {name: core.sha(out / name) for name in sorted(artifact_names)},
        'report_sha256': core.sha(out / 'report.json'),
        'plan_sha256': core.sha(out / 'plan.json'),
        'freeze_sha256': core.sha(out / 'freeze.json'),
        'prediction_lock_sha256': core.sha(out / 'prediction_lock.json'),
        'data_sha256': plan['data_sha256'],
        'fit_count': len(runs),
        'unique_test_rows': int(len(y)),
    }
    core.write_json_once(out / 'manifest.json', manifest)
    _publish(root, report, manifest)
    print('Evaluated', len(runs), 'fits on', len(y), 'unique test rows', flush=True)
    return report


def verify(root):
    root, out = paths(root)
    manifest = core.read(out / 'manifest.json')
    plan = _verify_plan(root, out)
    _verify_code(root, manifest)
    core.verify_checksums(out, manifest['artifacts'], 'Frozen artifact')
    freeze = _verify_freeze(out, plan, core.read(out / 'freeze.json'))
    _verify_lock(out, freeze, core.read(out / 'prediction_lock.json'))
    report = core.read(out / 'report.json')
    if manifest['report_sha256'] != core.sha(out / 'report.json'):
        raise ValueError('Report hash differs from the manifest')
    if manifest['fit_count'] != plan['fit_count']:
        raise ValueError('Manifest fit count differs from the plan')

    _, docs = _doc_paths(root)
    metadata_path = docs / 'metadata.json'
    if metadata_path.exists():
        metadata = core.read(metadata_path)
        if metadata['report_sha256'] != core.sha(out / 'report.json'):
            raise ValueError('Published metadata report hash differs')
        if metadata['manifest_sha256'] != core.sha(out / 'manifest.json'):
            raise ValueError('Published metadata manifest hash differs')
        if core.sha(docs / 'README.md') != metadata['readme_sha256']:
            raise ValueError('Published README differs')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'train', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    result = globals()[args.phase](args.root)
    if args.phase == 'verify':
        print(result['test'])
