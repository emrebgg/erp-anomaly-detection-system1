"""Score all supported ledger roots before opening any benchmark case routes."""
import argparse
from pathlib import Path
import time

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from finrca_benchmark import source
from finrca_benchmark.core import read, sha, write_once
from joint_finance_v2 import core as old_core, features, pipeline as old
from joint_finance_v3 import pipeline as prospective
from .enumerate import enumerate_roots

VERSION = 'finrca_discovery_v1'
COHORT = 'finrca_2026102241'
CODE = ['finrca_discovery/__init__.py', 'finrca_discovery/enumerate.py', 'finrca_discovery/pipeline.py']


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / VERSION


def prepare(root):
    root, out = paths(root)
    if (root / 'outputs/joint_finance_v3/worlds' / COHORT).exists():
        raise ValueError('Register discovery before its new test world is generated')
    _, parent, _, frozen = old.locked(root)
    info = frozen['models']['joint_catboost']
    own = {name: sha(root / name) for name in CODE}
    own.update(read(parent / 'plan.json')['code_sha256'])
    write_once(out / 'plan.json', {'version': VERSION, 'cohort': COHORT,
        'code_sha256': own, 'prospective_plan_sha256': sha(root / 'outputs/joint_finance_v3/plan.json'),
        'model_path': f'outputs/{old_core.VERSION}/' + info['filename'],
        'model_sha256': info['model_sha256'], 'threshold': info['threshold'],
        'scope': 'One new synthetic FinRCA ledger, all invoice/payment/bank/journal roots. No given-case routes for enumeration or scoring. Fixed V2 classifier/cut, no fitting/tuning.',
        'evaluation': 'Known benchmark primary roots matched ONLY after both discovery and jointV3 prediction locks. Other operational roots are UNLABELED, not normals. Whole-ledger precision/recall cannot be computed from this case annotation.',
        'acceptance': 'Every supported unique operational root enumerated once; all scores finite; every annotated primary root covered. Coverage is a software/annotation alignment check, not fraud accuracy.',
        'promoted': False})
    print('Registered full ledger discovery before new world generation', flush=True)


def registered(root):
    root, out = paths(root)
    plan = read(out / 'plan.json')
    prospective.check_files(root, plan['code_sha256'])
    if sha(root / plan['model_path']) != plan['model_sha256']:
        raise ValueError('Frozen discovery model differs')
    if sha(root / 'outputs/joint_finance_v3/plan.json') != plan['prospective_plan_sha256']:
        raise ValueError('New-world source protocol differs')
    return root, out, plan


def predict(root):
    root, out, plan = registered(root)
    folder = root / 'outputs/joint_finance_v3/worlds' / COHORT
    prospective.verify_world(root, folder, 'test')
    if (out / 'prediction_lock.json').exists() or (out / 'predictions.parquet').exists():
        raise FileExistsError('Preserve full-ledger predictions')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    roots = enumerate_roots(folder / 'full')
    start = time.perf_counter()
    print('Enumerated', len(roots), 'roots WITHOUT case routes or labels', flush=True)
    x, audit = features.finrca(folder / 'full', roots, COHORT.replace('finrca_', 'finrca_ledger_'), modules)
    if x.index.tolist() != [r['case_id'] for r in roots]:
        raise ValueError('Discovery feature alignment differs')
    model = CatBoostClassifier().load_model(root / plan['model_path'])
    scores = model.predict_proba(x)[:, 1]
    if not np.isfinite(scores).all():
        raise ValueError('Nonfinite whole-ledger scores')
    rows = pd.DataFrame(roots).set_index('case_id')
    rows['score'] = scores
    rows['alarm'] = scores >= plan['threshold']
    x.to_parquet(out / 'features.parquet')
    rows.to_parquet(out / 'predictions.parquet')
    write_once(out / 'access_audit.json', audit)
    write_once(out / 'prediction_lock.json', {'plan_sha256': sha(out / 'plan.json'),
        'source_generation_sha256': sha(folder / 'generation.json'),
        'artifacts': {n: sha(out / n) for n in ['features.parquet', 'predictions.parquet', 'access_audit.json']},
        'seconds': time.perf_counter() - start, 'given_case_routes_used_for_prediction': False,
        'test_labels_parsed': False, 'roots': len(rows)})
    print('Locked all operational roots without case routes', len(rows), flush=True)


def locked(root):
    root, out, plan = registered(root)
    lock = read(out / 'prediction_lock.json')
    if lock['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Discovery lock plan differs')
    folder = root / 'outputs/joint_finance_v3/worlds' / COHORT
    prospective.verify_world(root, folder, 'test')
    if lock['source_generation_sha256'] != sha(folder / 'generation.json'):
        raise ValueError('Discovery source differs')
    prospective.check_files(out, lock['artifacts'])
    return root, out, plan, lock, folder


def evaluate(root):
    root, out, plan, lock, folder = locked(root)
    # The shared test must stay sealed until the OTHER experiment has locked too.
    prospective.locked(root)
    rows = pd.read_parquet(out / 'predictions.parquet')
    routes = read(folder / 'routes.json')
    labels = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
    if labels.index.has_duplicates or {r['case_id'] for r in routes} != set(labels.index):
        raise ValueError('Discovery evaluation labels/routes differ')
    lookup = {(r.primary_entity_type, r.primary_entity_id): (identity, float(r.score), bool(r.alarm))
              for identity, r in rows.iterrows()}
    if len(lookup) != len(rows):
        raise ValueError('Discovery duplicate operational roots')
    positive, normal, detected, false_alarms, covered = 0, 0, 0, 0, 0
    by_type = {}
    for route in routes:
        target = lookup.get((route['primary_entity_type'].lower(), route['primary_entity_id']))
        covered += target is not None
        label = labels.loc[route['case_id']]
        alarm = target is not None and target[2]
        if int(label.y) == 1:
            positive += 1
            detected += alarm
            result = by_type.setdefault(str(label.type), {'positive_cases': 0, 'detected': 0})
            result['positive_cases'] += 1
            result['detected'] += alarm
        elif int(label.y) == 0:
            normal += 1
            false_alarms += alarm
        else:
            raise ValueError('Nonbinary discovery evaluation label')
    scored = rows.reset_index().sort_values(['score', 'case_id'], ascending=[False, True], kind='stable')
    report = {'version': VERSION, 'promoted': False, 'cohort': COHORT,
        'operational_roots': len(rows), 'alarms': int(rows.alarm.sum()), 'review_fraction': float(rows.alarm.mean()),
        'by_entity': {kind: {'roots': int(len(group)), 'alarms': int(group.alarm.sum())}
                      for kind, group in rows.groupby('primary_entity_type')},
        'annotated_cases': len(routes), 'annotated_primary_roots_covered': int(covered),
        'known_positive_cases': positive, 'known_positive_cases_detected': int(detected),
        'known_positive_case_detection': detected / positive if positive else None,
        'annotated_legitimate_exception_cases': normal, 'alarms_on_annotated_legitimate_exceptions': int(false_alarms),
        'whole_ledger_precision': None, 'whole_ledger_recall': None,
        'scope': plan['scope'], 'evaluation': plan['evaluation'], 'by_failure_type': by_type,
        'model_sha256': plan['model_sha256'], 'threshold': plan['threshold'],
        'prediction_seconds': lock['seconds'], 'queue': scored.head(20).to_dict(orient='records'),
        'limitations': [plan['scope'], plan['evaluation'],
            'Case coverage is not all-error recall; unannotated roots may contain additional discrepancies.',
            'The frozen model was trained/calibrated on supplied cases; its precision is NOT calibrated for full ledgers.',
            'Single synthetic ledger, no real-company or causal/legal claim. No production promotion.'],
        'plan_sha256': sha(out / 'plan.json'), 'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    names = ['plan.json', 'prediction_lock.json', 'report.json']
    write_once(out / 'manifest.json', {'code_sha256': plan['code_sha256'],
        'artifacts': {**lock['artifacts'], **{n: sha(out / n) for n in names}}})
    published = root / 'docs/benchmarks' / VERSION
    published.mkdir(parents=True, exist_ok=False)
    for name in [*names, 'manifest.json']:
        (published / name).write_bytes((out / name).read_bytes())
    write_once(published / 'publication.json', {'version': VERSION, 'promoted': False,
        'metadata_sha256': {n: sha(published / n) for n in [*names, 'manifest.json']}})
    print('Full ledger:', len(rows), 'roots;', int(covered), 'case roots covered;', detected, '/', positive, 'known positives detected', flush=True)


def verify(root):
    root, out, _, _, _ = locked(root)
    manifest = read(out / 'manifest.json')
    prospective.check_files(out, manifest['artifacts'])
    return read(out / 'report.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    result = globals()[args.phase](args.root)
    if args.phase == 'verify':
        print('Verified', result['version'], result['operational_roots'], 'operational roots')
