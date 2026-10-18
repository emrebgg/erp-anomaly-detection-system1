"""Register source/split/policy, freeze every fit, then score every method."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np

from general_benchmark.pipeline import write
from literature_benchmark.pipeline import hashes
from .source import prepare, datasets, source_files, digest
from .core import SEEDS, PRIMARY, PRIMARY_BASELINE, METHODS, PARAMETERS, fit, predict
from .metrics import evaluate, paired_intervals

VERSION = 'domain_benchmark_v1'
CODE = ['domain_benchmark/' + name for name in ['__init__.py', 'source.py', 'core.py', 'metrics.py', 'pipeline.py']]
CODE += ['invoice_benchmark/' + name for name in ['__init__.py', 'source.py', 'features.py', 'pair_features_v2.py', 'pair_models_v2.py']]
CODE += ['general_benchmark/__init__.py', 'general_benchmark/pipeline.py', 'general_benchmark/source.py', 'literature_benchmark/__init__.py', 'literature_benchmark/pipeline.py']


def make_plan(root, data):
    return {'version': VERSION, 'primary': PRIMARY, 'baseline': PRIMARY_BASELINE, 'methods': METHODS,
        'seeds': SEEDS, 'parameters': PARAMETERS, 'audits': {name: d['audit'] for name, d in data.items()},
        'split': 'SynB2B published chronological70/30 (boundary strict). Shill auction-group70/30, stratify auction any-positive, seed20261018; identifiers excluded.',
        'selection': 'No search, selection or calibration. CatBoost fixed400/depth6/lr.05 for BOTH datasets. Raw CatBoost matched capacity and context HGB same-information controls on SynB2B. Each source retrains weights; NOT cross-source transfer.',
        'features': 'SynB2B raw5 fields stated in paper incl observed first-seen supplier age; primary74 strictly-past features, no labels/IDs/topology as predictors. Shill9 publisher numeric indicators, completed-auction/cohort context, not causal event features.',
        'operating_point': 'Fixed0.5 for precision/recall/F1. AP primary; trapezoid PR-AUC also retained. Interpolated recall@5%FPR is a test ROC ranking statistic, NOT a deployment cutoff.',
        'hypothesis': 'SynB2B mean AP gain >=1pp vs retrained raw HGB with paired95% supplier-cluster interval lower>0; report matched raw CatBoost and context HGB regardless of outcome. Shill is secondary external-source check, all results retained.',
        'freeze': 'Register plan in Git BEFORE fit. Fit ALL 24 models in six bundles before ANY new test score. Three seeds share ONE split; do not pool counts. Separate fit/evaluate.',
        'bootstrap': '500 shared supplier (SynB2B) or auction (Shill) resamples, seed20261018, conditional on fitted models/source cohort.',
        'published_reference': {'paper_url': 'https://doi.org/10.5281/zenodo.21670659', 'data_url': 'https://zenodo.org/records/21668281',
            'split': 'chronological70/30; 30000 test,888 positive',
            'raw_logistic': {'pr_auc': .2916, 'roc_auc': .7551, 'recall_at_5pct_fpr': .4448},
            'raw_hgb': {'pr_auc': .6063, 'roc_auc': .8443, 'recall_at_5pct_fpr': .6104},
            'comparability': 'Reference only: exact baseline hyperparameters, PR integration and ROC interpolation implementation unspecified. Local reruns are NOT exact paper reproductions; no SOTA claim.'},
        'limitations': ['SynB2B is fully synthetic; current70/30 overlaps previously inspected project test rows. Development/reference comparison, NOT a fresh blind result.',
            'Shill is freshly modeled but publisher clustering/behaviour labels are proxies, not adjudicated fraud. Features summarize completed auctions and may use full-cohort statistics. Auction-disjoint does not imply bidder-disjoint.',
            'Different source tasks/feature schemas; no pooled score or claim of cross-company ERP transfer. Fixed.5 is not calibrated population fraud probability.',
            'Frozen code/source/weights are verified; Git stores aggregate metadata only, not raw data, row identities, predictions or models.'],
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, source_files(root)),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'joblib', 'scipy', 'threadpoolctl']}}}


def verify(root, output=None):
    root = Path(root)
    output = Path(output) if output else root / 'outputs' / VERSION
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    if set(manifest['code_sha256']) != set(CODE):
        raise ValueError('Domain benchmark code inventory differs')
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        if hashes(base, manifest[key]) != manifest[key]:
            raise ValueError('Domain benchmark integrity differs: ' + key)
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['primary'] != PRIMARY or set(report['datasets']) != set(METHODS):
        raise ValueError('Domain benchmark report identity differs')
    return report


def run(root, phase):
    root = Path(root).resolve()
    output = root / 'outputs' / VERSION
    if (output / 'manifest.json').exists():
        return verify(root)
    if phase == 'prepare':
        data = prepare(root)
        plan = make_plan(root, data)
        output.mkdir(parents=True, exist_ok=True)
        if (output / 'plan.json').exists() and json.loads((output / 'plan.json').read_text()) != plan:
            raise ValueError('Preserve registered domain plan')
        write(output / 'plan.json', plan)
        return {'status': 'prepared_without_fitting', 'audits': plan['audits']}
    plan = json.loads((output / 'plan.json').read_text(encoding='utf8'))
    if hashes(root, CODE) != plan['code_sha256'] or hashes(root, plan['source_sha256']) != plan['source_sha256']:
        raise ValueError('Registered domain policy/source changed')
    data = datasets(root)
    if make_plan(root, data) != plan:
        raise ValueError('Domain split/environment changed')
    if phase == 'fit':
        artifacts = []
        for name, part in data.items():
            for seed in SEEDS:
                model, checkpoint = output / f'{name}_{seed}.joblib', output / f'{name}_{seed}.fit.json'
                if checkpoint.exists():
                    if digest(model) != json.loads(checkpoint.read_text())['sha256']:
                        raise ValueError('Domain fitted weights changed')
                elif model.exists() or (output / 'freeze.json').exists():
                    raise ValueError('Preserve incomplete domain fits')
                else:
                    started = time.perf_counter()
                    bundle = fit(part, seed)
                    bundle['test_source_ids'] = part['source_id'][part['test']]
                    joblib.dump(bundle, model)
                    write(checkpoint, {'sha256': digest(model), 'methods': METHODS[name], 'seed': seed,
                        'fit_seconds': time.perf_counter() - started, 'test_unscored': True})
                    print('fit', name, seed, round(time.perf_counter() - started, 1), flush=True)
                artifacts.extend([model.name, checkpoint.name])
        frozen = {'plan_sha256': digest(output / 'plan.json'), 'artifacts_sha256': hashes(output, artifacts),
            'all_24_models_frozen': True, 'test_scores_computed': False}
        if (output / 'freeze.json').exists() and json.loads((output / 'freeze.json').read_text()) != frozen:
            raise ValueError('Domain freeze changed')
        write(output / 'freeze.json', frozen)
        return {'status': 'all_models_frozen_before_test'}
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    if frozen['plan_sha256'] != digest(output / 'plan.json') or hashes(output, frozen['artifacts_sha256']) != frozen['artifacts_sha256']:
        raise ValueError('Domain pretest freeze changed')
    summaries = {}
    for name, part in data.items():
        held, runs, values = part['test'], [], []
        y = part['y'][held]
        for seed in SEEDS:
            bundle = joblib.load(output / f'{name}_{seed}.joblib')
            if not np.array_equal(bundle['train_source_ids'], part['source_id'][part['train']]) or not np.array_equal(bundle['test_source_ids'], part['source_id'][held]):
                raise ValueError('Domain fitted row roles differ')
            scores = predict(bundle, part, held)
            np.savez_compressed(output / f'{name}_{seed}.npz', y=y, source_id=part['source_id'][held], groups=part['groups'][held], **scores)
            metrics = {m: evaluate(y, score) for m, score in scores.items()}
            if part['topology'] is not None:
                topology = {t: {'positives': int(mask.sum()), 'detected': int((scores[PRIMARY][mask] >= .5).sum()),
                    'recall': float((scores[PRIMARY][mask] >= .5).mean())}
                    for t in np.unique(part['topology'][held][y == 1]) if (mask := (part['topology'][held] == t)).any()}
            else:
                topology = None
            runs.append({'seed': seed, 'metrics': metrics, 'primary_topology_at_half': topology})
            values.append({'y': y, 'groups': part['groups'][held], **scores})
        keys = [k for k in runs[0]['metrics'][PRIMARY] if k not in ['tp', 'fp', 'fn', 'tn']]
        means = {m: {k: float(np.mean([r['metrics'][m][k] for r in runs])) for k in keys} for m in METHODS[name]}
        controls = [m for m in METHODS[name] if m != PRIMARY]
        ci = paired_intervals(values, PRIMARY, controls)
        delta = {m: 100 * (means[PRIMARY]['average_precision'] - means[m]['average_precision']) for m in controls}
        summaries[name] = {'audit': part['audit'], 'runs': runs, 'mean_metrics': means, 'ap_delta_pp': delta, 'paired_ap_intervals': ci,
            'local_hgb_gate_met': bool(delta[PRIMARY_BASELINE] >= 1 and ci[PRIMARY_BASELINE]['low_pp'] > 0)}
        print('evaluated', name, flush=True)
    report = {'version': VERSION, 'primary': PRIMARY, 'primary_baseline': PRIMARY_BASELINE,
        'datasets': summaries, 'seeds': SEEDS, 'fixed_threshold': .5, 'published_reference': plan['published_reference'],
        'limitations': plan['limitations'], 'preregistered_synb2b_gate_met': summaries['synb2b']['local_hgb_gate_met']}
    write(output / 'report.json', report)
    artifacts = [p.name for p in output.iterdir() if p.is_file() and p.name != 'manifest.json']
    write(output / 'manifest.json', {'code_sha256': plan['code_sha256'], 'source_sha256': plan['source_sha256'], 'files_sha256': hashes(output, artifacts)})
    return verify(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['prepare', 'fit', 'evaluate'], required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.phase), ensure_ascii=False, indent=2))
