"""Two-phase development trial; never writes live runs or tunes on assessment labels."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import pickle
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits

from procurement_desktop.dataset_library import analysis, registry, performance
from procurement_desktop.dataset_library.features import OperationalFeatures, partition_key
from procurement_desktop.dataset_library.reference import GroupReference, training_rows
from procurement_desktop.dataset_library.learning import SPECS, SEED, positive_scores, threshold

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ('synb2b', 'sap_accounting', 'sap_changes', 'erpsim', 'eu_cartels')
PROTOCOL = ROOT / 'docs/LIBRARY_MODEL_TRIAL_PROTOCOL_V4.md'
EXTRA = {
    'ExtraTreesUnweighted': ('ExtraTrees', {'n_estimators': 240, 'min_samples_leaf': 1, 'max_features': .8, 'class_weight': None, 'n_jobs': 1, 'random_state': SEED}),
    'ExtraTreesRegularized': ('ExtraTrees', {'n_estimators': 240, 'min_samples_leaf': 8, 'max_features': .8, 'class_weight': 'balanced', 'n_jobs': 1, 'random_state': SEED}),
    'RandomForestBalanced': ('RandomForest', {'n_estimators': 240, 'min_samples_leaf': 2, 'max_features': 'sqrt', 'class_weight': 'balanced_subsample', 'n_jobs': 1, 'random_state': SEED}),
    'HistGradientBoostingUnweighted': ('HistGradientBoosting', {**SPECS['HistGradientBoosting'], 'class_weight': None}),
    'HistGradientBoostingRegularized': ('HistGradientBoosting', {**SPECS['HistGradientBoosting'], 'max_iter': 200, 'max_leaf_nodes': 31, 'min_samples_leaf': 10, 'l2_regularization': 10.}),
    'MeanUnweighted': ('ensemble', {'members': ['ExtraTreesUnweighted', 'HistGradientBoostingUnweighted'], 'weights': [.5, .5]}),
}


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


def identity():
    return {'engine_sha256': analysis.identity(), 'runner_sha256': digest_file(Path(__file__)),
            'protocol_sha256': digest_file(PROTOCOL), 'python': sys.version.split()[0]}


def dump(path, value):
    path.write_text(json.dumps(analysis.wire(value), ensure_ascii=False, indent=2), encoding='utf-8')


def rank(candidate, name):
    return candidate['target_80_met'], candidate['f1'], candidate['average_precision'], candidate['precision'], name


def scores(name, model, matrix):
    if name in ('MeanEnsemble', 'MeanUnweighted'):
        return np.mean([scores(n, m, matrix) for n, m in model.items()], axis=0)
    if name == 'NormalOnlyIsolationForest': return positive_scores(name, model, matrix)
    return model.predict_proba(matrix)[:, list(model.classes_).index(1)]


def development_targets(cases, splits, labels):
    """Projection makes assessment labels inaccessible to every fitting helper."""
    allowed = {cases[i]['id'] for s in ('train', 'calibration') for i in splits[s]}
    return {key: labels[key] for key in allowed if labels.get(key) is not None}


def fit(cases, entry, splits, labels):
    allowed = {cases[i]['id'] for s in ('train', 'calibration') for i in splits[s]}
    if not set(labels) <= allowed or any(type(y) is not bool for y in labels.values()):
        raise ValueError('Fitting accepts only development binary labels')
    groups = {s: {partition_key(cases[i], entry) for i in ids} for s, ids in splits.items()}
    businesses = {s: {cases[i]['group_id'] for i in ids} for s, ids in splits.items()}
    for a, b in (('train', 'calibration'), ('train', 'evaluation'), ('calibration', 'evaluation')):
        if groups[a] & groups[b] or businesses[a] & businesses[b]: raise ValueError('Overlapping groups')
    ids = {s: [i for i in splits[s] if cases[i]['id'] in labels] for s in ('train', 'calibration')}
    y = {s: np.array([labels[cases[i]['id']] for i in items], dtype=int) for s, items in ids.items()}
    if any(min(int(v.sum()), int(len(v) - v.sum())) < 5 for v in y.values()): raise ValueError('Insufficient development classes')
    candidates, models, pipelines = {}, {}, {}
    recipes = ['in_sample_v2'] + (['group_oof_v3'] if entry['id'] in ('synb2b', 'eu_cartels') else [])
    for recipe in recipes:
        train, cal = ([cases[i] for i in ids[s]] for s in ('train', 'calibration'))
        reference = (GroupReference if recipe == 'group_oof_v3' else OperationalFeatures)(entry).fit(train)
        rows = training_rows(cases, entry, ids['train']) if recipe == 'group_oof_v3' else reference.transform(train)
        vectorizer = DictVectorizer(sparse=False, dtype=np.float32)
        imputer = SimpleImputer(strategy='median', add_indicator=True, keep_empty_features=True)
        x = imputer.fit_transform(vectorizer.fit_transform(rows)); del rows
        v = imputer.transform(vectorizer.transform(reference.transform(cal)))
        pipelines[recipe] = (reference, vectorizer, imputer)
        configs = {n: (n, deepcopy(params)) for n, params in SPECS.items()} | EXTRA
        for name, (kind, params) in configs.items():
            if kind in ('MeanEnsemble', 'ensemble'):
                model = {n: models[recipe + '/' + n] for n in params['members']}
            elif name == 'NormalOnlyIsolationForest':
                normal = x[y['train'] == 0]
                model = IsolationForest(**{**params, 'max_samples': min(params['max_samples'], len(normal))}).fit(normal)
            else:
                cls = {'ExtraTrees': ExtraTreesClassifier, 'HistGradientBoosting': HistGradientBoostingClassifier, 'RandomForest': RandomForestClassifier}[kind]
                model = cls(**params).fit(x, y['train'])
            key = recipe + '/' + name; models[key] = model
            candidates[key] = threshold(y['calibration'], scores(name, model, v))
        del x, v
    old = [k for k in candidates if k.split('/')[1] in SPECS]
    selected = {scope: max(keys, key=lambda k: rank(candidates[k], k)) for scope, keys in (('baseline', old), ('expanded', list(candidates)))}
    frozen = {}
    for scope, key in selected.items():
        recipe, name = key.split('/')
        frozen[scope] = (name, models[key], pipelines[recipe], candidates[key]['threshold'])
    summary = {'dataset_id': entry['id'], 'input_sha256': entry['input_sha256'], 'labels_sha256': entry['labels_sha256'],
               'split_ids_sha256': registry.digest({s: [cases[i]['id'] for i in items] for s, items in splits.items()}),
               'split_counts': {s: len(v) for s, v in splits.items()}, 'partition_group_counts': {s: len(g) for s, g in groups.items()},
               'development_class_counts': {s: {'positive': int(v.sum()), 'negative': int(len(v) - v.sum())} for s, v in y.items()},
               'candidates': candidates, 'selected': selected, 'evaluation_labels_used_for_selection': False,
               'evaluation_predictions_computed_during_selection': False}
    return summary, frozen


def develop(output):
    output.mkdir(parents=True, exist_ok=False)
    fingerprint = identity(); summaries = []
    with threadpool_limits(limits=1):
        for dataset in DATASETS:
            entry = registry.spec(dataset); cases = registry.load(entry)['cases']; splits = analysis.group_split(cases, entry)
            labels = development_targets(cases, splits, registry.load(entry, labels=True))
            summary, frozen = fit(cases, entry, splits, labels)
            model_path = output / (dataset + '.pkl'); model_path.write_bytes(pickle.dumps(frozen, protocol=5))
            summary['model_file_sha256'] = digest_file(model_path); summaries.append(summary)
            dump(output / (dataset + '-selection.json'), summary)
            print(json.dumps({'dataset': dataset, 'selected': summary['selected'], 'calibration': {s: summary['candidates'][k] for s, k in summary['selected'].items()}}), flush=True)
    if identity() != fingerprint: raise ValueError('Trial implementation changed during fitting')
    dump(output / 'frozen.json', {'identity': fingerprint, 'datasets': summaries, 'evaluation_opened': False})


def assessment(y, values, cut):
    predicted = values >= cut
    counts = {'tp': int(np.sum(predicted & y)), 'fp': int(np.sum(predicted & ~y)),
              'tn': int(np.sum(~predicted & ~y)), 'fn': int(np.sum(~predicted & y)), 'labeled_scored_cases': len(y)}
    counts['average_precision'] = float(average_precision_score(y, values)) if y.any() and (~y).any() else None
    return performance.rates(counts)


def evaluate(output):
    frozen_path = output / 'frozen.json'; raw = frozen_path.read_bytes(); frozen = json.loads(raw)
    if frozen['identity'] != identity() or frozen['evaluation_opened']: raise ValueError('Trial identity changed')
    if (output / 'evaluation.json').exists(): raise ValueError('Assessment already recorded; never overwrite')
    if [d['dataset_id'] for d in frozen['datasets']] != list(DATASETS): raise ValueError('All selections must be frozen before assessment')
    results = []
    with threadpool_limits(limits=1):
        for summary in frozen['datasets']:
            entry = registry.spec(summary['dataset_id']); cases = registry.load(entry)['cases']; splits = analysis.group_split(cases, entry)
            if any(summary[k] != entry[k] for k in ('input_sha256', 'labels_sha256')): raise ValueError('Source changed')
            if summary['split_ids_sha256'] != registry.digest({s: [cases[i]['id'] for i in items] for s, items in splits.items()}): raise ValueError('Split changed')
            model_path = output / (entry['id'] + '.pkl')
            if digest_file(model_path) != summary['model_file_sha256']: raise ValueError('Frozen model changed')
            # Only locally generated, identity-verified experiment pickles are loaded.
            models = pickle.loads(model_path.read_bytes())
            labels = registry.load(entry, labels=True)
            ids = [i for i in splits['evaluation'] if labels.get(cases[i]['id']) is not None]
            y = np.array([labels[cases[i]['id']] for i in ids], dtype=bool)
            result = {**summary, 'source_name': entry['name'], 'source_kind': entry['kind'], 'evaluation': {}}
            predictions = {}
            for scope, (name, model, pipeline, cut) in models.items():
                reference, vectorizer, imputer = pipeline
                matrix = imputer.transform(vectorizer.transform(reference.transform([cases[i] for i in ids])))
                values = scores(name, model, matrix)
                result['evaluation'][scope] = assessment(y, values, cut)
                predictions[scope] = values.tolist()
            dump(output / (entry['id'] + '-predictions.json'), {'case_ids': [cases[i]['id'] for i in ids], 'scores': predictions})
            result['predictions_sha256'] = digest_file(output / (entry['id'] + '-predictions.json'))
            results.append(result)
            print(json.dumps({'dataset': entry['id'], 'evaluation': analysis.wire(result['evaluation'])}), flush=True)
    if raw != frozen_path.read_bytes() or frozen['identity'] != identity(): raise ValueError('Trial freeze changed during assessment')
    dump(output / 'evaluation.json', {'version': 'development_model_trial_v4', 'frozen_selection_sha256': sha256(raw).hexdigest(),
         'identity': frozen['identity'], 'independent_blind_test': False, 'live_models_changed': False,
         'selection_uses_evaluation_labels': False, 'datasets': results})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('phase', choices=('develop', 'evaluate')); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); (develop if args.phase == 'develop' else evaluate)(args.output.resolve())
