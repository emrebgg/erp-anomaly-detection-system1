"""First50k training, next20k calibration; freeze, then generate fresh networks."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd

from domain_benchmark.pipeline import CODE as PARENT_CODE, verify as verify_parent
from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from invoice_benchmark.source import load, RAW_COLUMNS, TOPOLOGIES
from invoice_benchmark.features import RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_models_v2 import COLUMNS
from invoice_benchmark.pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256
from .features import build, EXTRA
from .core import SEEDS, FRESH_SEEDS, METHODS, CANDIDATES, POINTS, PRIMARY, ALL_COLUMNS, T2, fit, predict, cuts, choose
from .metrics import evaluate, paired_recall

VERSION = 'repeat_benchmark_v1'
CODE = PARENT_CODE + ['repeat_benchmark/' + f for f in ['__init__.py', 'features.py', 'core.py', 'metrics.py', 'pipeline.py']]


def source_paths():
    return ['data/synb2b/raw/synb2b_fraud.parquet', 'data/domain_benchmark/derived/synb2b_features.parquet',
        GENERATOR_PATH, 'data/repeat_benchmark/source_features.parquet']


def text_values(series):
    # pandas string arrays with missing values can truncate to <U1 when dtype=str
    # is passed directly. Materialize object values first, then infer full width.
    return series.fillna('').to_numpy(dtype=object).astype(str)


def source(root):
    raw = load(root / source_paths()[0])
    x = pd.read_parquet(root / source_paths()[-1]).loc[raw.transaction_id, ALL_COLUMNS]
    if len(x) != 100000 or not x.index.equals(pd.Index(raw.transaction_id, name='transaction_id')):
        raise ValueError('Repeat source features misaligned')
    if raw.timestamp.iloc[49999] >= raw.timestamp.iloc[50000] or raw.timestamp.iloc[69999] >= raw.timestamp.iloc[70000]:
        raise ValueError('Repeat split crosses timestamp peers')
    return raw, x


def plan(root):
    raw, _ = source(root)
    return {'version': VERSION, 'parent_manifest_sha256': digest(root / 'outputs/domain_benchmark_v1/manifest.json'),
        'roles': {'train': [0, 50000], 'calibration': [50000, 70000], 'seen_development_test': [70000, 100000]},
        'calibration_counts': {name: int((raw.fraud_topology.iloc[50000:70000] == name).sum()) for name in TOPOLOGIES},
        'train_rows': 50000, 'calibration_rows': 20000, 'seeds': SEEDS, 'fresh_seeds': FRESH_SEEDS,
        'fresh_args': {'n_target': 100000, 'fraud_rate': .015, 'span_days': 540, 'start': '2024-01-01'},
        'features': {'parent': COLUMNS, 'extra': EXTRA}, 'methods': METHODS, 'candidates': CANDIDATES,
        'training': 'Same first50000 for every new method. Four fixed CatBoost400/depth6/lr.05 learners (control74,repeat90,weighted90,T2-specialist90) plus HGB100. SqrtBalanced on weighted/specialist only. No refit on calibration. Labels/topology/IDs never predictors; T2 topology is specialist training TARGET only.',
        'selection': 'Use seed11 calibration only, maximize recall among candidates meeting pooledprecision>=.95, EACH10000-row temporal-half precision>=.90 and>=10TP; tie F1 then AP then declared order. Threshold maximizes recall with highest-cutoff tie. If no threshold meets gate, per-model maxF1 fallback; if all models fail gate select maxF1 then recall/AP. No test candidate/cutoff selection.',
        'points': POINTS, 'primary': PRIMARY, 'fresh_generation_requires_complete_freeze': True,
        'hypothesis': 'Primary precision-policy: each fresh network three-model-seed mean precision>=.90; macro recall>=.90; macroT2 recall gain vs matched control>=5pp and paired95% lower>0; AP loss<=1pp. All conditions required; never pick another model after test.',
        'limits': ['Synthetic data with known publisher injection mechanisms; fresh seeds are NOT real companies or external-generator OOD.',
            'Source last30000 seen in V1, and former V1 training includes current calibration. V2 source evaluation is development comparison. Fresh networks generated ONLY after all weights/selection/cutoffs frozen.',
            'Matched control shares first50000 training and same calibration policy. V1 reference was trained on70000 and retains fixed0.5; diagnostic only, not a matched training comparison.',
            'Three model seeds share each cohort; counts never pooled across seeds. Macro means weight three generated networks equally; bootstrap conditional on these networks/models.',
            'Calibration has only65 T2 positives; precision constraints are empirical, not a deployment guarantee. No score calibration to real fraud probability. System2/LLM unused.'],
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, source_paths()),
        'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'joblib']}}


def check(root, output):
    verify_parent(root)
    saved = json.loads((output / 'plan.json').read_text(encoding='utf8'))
    if plan(root) != saved:
        raise ValueError('Repeat registered policy, source, parent or code changed')
    return saved


def verify(root):
    root = Path(root)
    folder = root / 'outputs' / VERSION
    check(root, folder)
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if manifest['code_sha256'] != hashes(root, CODE) or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Repeat fitted/evaluation evidence differs')
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['chosen'] not in CANDIDATES:
        raise ValueError('Repeat report identity differs')
    return report


def fresh(root, folder, seed, frozen):
    if seed not in FRESH_SEEDS or frozen.get('all_models_frozen_before_fresh_generation') is not True:
        raise ValueError('Fresh repeat generation requires registered seed and completed freeze')
    destination = folder / 'networks' / str(seed)
    inventory = destination / 'inputs.json'
    if inventory.exists():
        saved = json.loads(inventory.read_text())
        if hashes(destination, saved) != saved:
            raise ValueError('Fresh repeat inputs changed')
        return pd.read_parquet(destination / 'source.parquet'), pd.read_parquet(destination / 'features.parquet')
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('Preserve incomplete fresh inputs')
    if digest(root / GENERATOR_PATH) != GENERATOR_SHA256:
        raise ValueError('Publisher generator differs')
    spec = importlib.util.spec_from_file_location('repeat_pinned_generator', root / GENERATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
    if list(raw) != RAW_COLUMNS or len(raw) != 100000 or raw.fraud_topology.value_counts().to_dict() != {t: 300 for t in TOPOLOGIES}:
        raise ValueError('Fresh publisher source schema/count differs')
    inputs = raw[['transaction_id', *RAW_FIELDS]]
    x = build_features(inputs).join(build_pair_features(inputs)[0])[COLUMNS].join(build(inputs))
    destination.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(destination / 'source.parquet', index=False)
    x.to_parquet(destination / 'features.parquet')
    write(inventory, hashes(destination, ['source.parquet', 'features.parquet']))
    return raw, x


def score_cohort(root, folder, name, raw, x, frozen):
    y, topology = raw.fraud_injected.to_numpy(int), text_values(raw.fraud_topology)
    runs, pairs = [], []
    for seed in SEEDS:
        bundle = joblib.load(folder / f'{seed}.joblib')
        scores = predict(bundle, x)
        scores[PRIMARY] = scores[frozen['chosen']]
        thresholds = {**bundle['thresholds'], PRIMARY: bundle['thresholds'][frozen['chosen']]}
        metrics = {point: {m: evaluate(y, s, thresholds[m][point], topology) for m, s in scores.items()} for point in POINTS}
        previous = joblib.load(root / f'outputs/domain_benchmark_v1/synb2b_{seed}.joblib')['models']['system1_catboost']
        old_scores = previous.predict_proba(x[COLUMNS])[:, 1]
        np.savez_compressed(folder / f'{name}_{seed}.npz', source_id=raw.transaction_id.to_numpy(str), groups=raw.supplier_id.to_numpy(str), y=y,
            topology=topology, **scores, v1_reference=old_scores)
        runs.append({'seed': seed, 'metrics': metrics, 'v1_reference': evaluate(y, old_scores, .5, topology)})
        pairs.append({'groups': raw.supplier_id.to_numpy(str), 'y': y, 'topology': topology,
            'primary': scores[PRIMARY] >= thresholds[PRIMARY]['precision_policy'],
            'control': scores['control_catboost'] >= thresholds['control_catboost']['precision_policy']})
    keys = ['precision', 'recall', 'f1', 'average_precision', 'review_fraction']
    mean = {p: {m: {k: float(np.mean([r['metrics'][p][m][k] for r in runs])) for k in keys} for m in [*METHODS, PRIMARY]} for p in POINTS}
    t2 = {m: float(np.mean([r['metrics']['precision_policy'][m]['per_topology'][T2]['recall'] for r in runs])) for m in [*METHODS, PRIMARY]}
    return {'cohort': name, 'rows': len(raw), 'positives': int(y.sum()), 't2_positives': int((topology == T2).sum()),
        'runs': runs, 'mean_metrics': mean, 't2_recall': t2,
        'v1_reference_mean': {k: float(np.mean([r['v1_reference'][k] for r in runs])) for k in keys}}, pairs


def run(root, phase):
    root = Path(root).resolve()
    folder = root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify(root)
    if phase == 'prepare':
        verify_parent(root)
        if digest(root / GENERATOR_PATH) != GENERATOR_SHA256:
            raise ValueError('Publisher generator differs')
        path = root / source_paths()[-1]
        if not path.exists():
            raw = load(root / source_paths()[0])
            old = pd.read_parquet(root / source_paths()[1])
            x = old.join(build(raw[['transaction_id', *RAW_FIELDS]]))
            path.parent.mkdir(parents=True, exist_ok=True)
            x.to_parquet(path)
        registration = plan(root)
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / 'plan.json').exists() and json.loads((folder / 'plan.json').read_text()) != registration:
            raise ValueError('Preserve registered repeat plan')
        write(folder / 'plan.json', registration)
        return {'status': 'prepared_without_training', 'calibration_counts': registration['calibration_counts']}
    registration = check(root, folder)
    raw, x = source(root)
    if phase == 'fit':
        if (folder / 'networks').exists():
            raise ValueError('Fresh sources must not exist before fit/freeze')
        cal = slice(50000, 70000)
        y, halves = raw.fraud_injected.iloc[cal].to_numpy(int), np.repeat([0, 1], 10000)
        artifacts, checkpoints = [], []
        for seed in SEEDS:
            path, checkpoint = folder / f'{seed}.joblib', folder / f'{seed}.fit.json'
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_text())
                if digest(path) != saved['sha256']:
                    raise ValueError('Repeat fitted bundle changed')
            elif path.exists() or (folder / 'freeze.json').exists():
                raise ValueError('Preserve incomplete repeat fits')
            else:
                started = time.perf_counter()
                bundle = fit(x.iloc[:50000], raw.fraud_injected.iloc[:50000].to_numpy(int), text_values(raw.fraud_topology.iloc[:50000]), seed)
                scores = predict(bundle, x.iloc[cal])
                thresholds, gates = {}, {}
                for m in METHODS:
                    thresholds[m], gates[m] = cuts(y, scores[m], halves)
                chosen = choose(y, scores, thresholds, gates)
                bundle.update(thresholds=thresholds, source_train_ids=raw.transaction_id.iloc[:50000].to_numpy(str))
                joblib.dump(bundle, path)
                saved = {'sha256': digest(path), 'seed': seed, 'fit_seconds': time.perf_counter() - started, 'thresholds': thresholds,
                    'calibration_gates': gates, 'calibration_choice': chosen, 'test_unscored': True,
                    'calibration_metrics': {m: evaluate(y, scores[m], thresholds[m]['precision_policy'], text_values(raw.fraud_topology.iloc[cal])) for m in METHODS}}
                write(checkpoint, saved)
                print('fit', seed, round(saved['fit_seconds'], 1), flush=True)
            artifacts.extend([path.name, checkpoint.name])
            checkpoints.append(saved)
        frozen = {'plan_sha256': digest(folder / 'plan.json'), 'artifacts_sha256': hashes(folder, artifacts),
            'chosen': checkpoints[0]['calibration_choice'], 'selection_seed': 11, 'all_models_frozen_before_fresh_generation': True,
            'test_scored': False, 'new_test_generated': False, 'source_test_previously_seen': True}
        if (folder / 'freeze.json').exists() and json.loads((folder / 'freeze.json').read_text()) != frozen:
            raise ValueError('Repeat freeze differs')
        write(folder / 'freeze.json', frozen)
        return {'status': 'all15_models_frozen', 'chosen': frozen['chosen'], 'calibration': checkpoints[0]['calibration_metrics']}
    frozen = json.loads((folder / 'freeze.json').read_text())
    if frozen['plan_sha256'] != digest(folder / 'plan.json') or hashes(folder, frozen['artifacts_sha256']) != frozen['artifacts_sha256']:
        raise ValueError('Repeat pretest freeze changed')
    cohorts, pairs = [], []
    summary, _ = score_cohort(root, folder, 'seen_source', raw.iloc[70000:], x.iloc[70000:], frozen)
    cohorts.append(summary)
    for seed in FRESH_SEEDS:
        generated, features = fresh(root, folder, seed, frozen)
        summary, draws = score_cohort(root, folder, f'fresh_{seed}', generated, features, frozen)
        cohorts.append(summary)
        pairs.append(draws)
        print('evaluated fresh', seed, flush=True)
    intervals = paired_recall(pairs)
    fresh_cohorts = cohorts[1:]
    macro = {m: {k: float(np.mean([c['mean_metrics']['precision_policy'][m][k] for c in fresh_cohorts]))
        for k in ['precision', 'recall', 'f1', 'average_precision', 'review_fraction']} for m in [*METHODS, PRIMARY]}
    t2 = {m: float(np.mean([c['t2_recall'][m] for c in fresh_cohorts])) for m in [*METHODS, PRIMARY]}
    main, control = macro[PRIMARY], macro['control_catboost']
    gate = bool(all(c['mean_metrics']['precision_policy'][PRIMARY]['precision'] >= .90 for c in fresh_cohorts) and main['recall'] >= .90
        and t2[PRIMARY] - t2['control_catboost'] >= .05 and intervals['t2_recall']['low_pp'] > 0 and main['average_precision'] - control['average_precision'] >= -.01)
    report = {'version': VERSION, 'primary': PRIMARY, 'chosen': frozen['chosen'], 'model_seeds': SEEDS,
        'selection': json.loads((folder / '11.fit.json').read_text(encoding='utf8')),
        'cohorts': cohorts, 'macro_fresh': macro, 'macro_t2_recall': t2, 'paired_recall_delta': intervals, 'fresh_adoption_gate_met': gate,
        'macro_delta_pp': {k: 100 * (main[k] - control[k]) for k in ['precision', 'recall', 'f1', 'average_precision']},
        't2_delta_pp': 100 * (t2[PRIMARY] - t2['control_catboost']), 'limits': registration['limits'],
        'deployment': 'Separate research profile only. Existing default invoice V3 and published domainV1 weights/results are preserved.'}
    write(folder / 'report.json', report)
    artifacts = [p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'manifest.json']
    write(folder / 'manifest.json', {'code_sha256': registration['code_sha256'], 'files_sha256': hashes(folder, artifacts)})
    return verify(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['prepare', 'fit', 'evaluate'], required=True)
    args = parser.parse_args()
    result = run(args.root, args.phase)
    print(json.dumps(result if args.phase != 'evaluate' else {key: result[key] for key in ['version', 'chosen', 'macro_fresh', 'macro_t2_recall', 'fresh_adoption_gate_met']}, ensure_ascii=False, indent=2))
