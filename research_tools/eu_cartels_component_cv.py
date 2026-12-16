"""Leave-one-component-out evaluation for eu_cartels (development evidence only).

The frozen 60/20/20 hash split of eu_cartels has only 11 connected
buyer/cartel components; in practice train = BG, ES+FR, HU, PT,
calibration = SE and evaluation = LV. A single held-out country therefore
decides the reported V5 number. This tool holds out each large component in
turn, trains on the others, picks the threshold on an inner held-out
component (never the test component) and reports per-component results.

No live model, catalog or frozen artifact is changed. Labels of the test
component are only read after scoring.
"""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from procurement_desktop.dataset_library import registry  # noqa: E402
from procurement_desktop.dataset_library.features import OperationalFeatures  # noqa: E402
from procurement_desktop.dataset_library.learning import SPECS, threshold  # noqa: E402

MIN_COMPONENT = 300


def components(cases):
    groups = defaultdict(list)
    for i, case in enumerate(cases):
        groups[case['group_id']].append(i)
    large = {g: ids for g, ids in groups.items() if len(ids) >= MIN_COMPONENT}
    return dict(sorted(large.items()))


def label_of(component, cases):
    countries = sorted({str(cases[i]['values'].get('country')) for i in component})
    return '+'.join(countries)


def fit_score(train_cases, y_train, score_sets, entry):
    reference = OperationalFeatures(entry).fit(train_cases)
    vectorizer = DictVectorizer(sparse=False, dtype=np.float32)
    imputer = SimpleImputer(strategy='median', add_indicator=True, keep_empty_features=True)
    x = imputer.fit_transform(vectorizer.fit_transform(reference.transform(train_cases)))
    model = XGBClassifier(**SPECS['XGBoostUnweighted']).fit(x, y_train)
    return [model.predict_proba(imputer.transform(vectorizer.transform(reference.transform(s))))[:, 1]
            for s in score_sets]


def evaluate():
    entry = registry.spec('eu_cartels')
    cases = registry.load(entry)['cases']
    labels = registry.load(entry, labels=True)
    y = np.array([int(labels[c['id']]) for c in cases])
    comps = components(cases)
    names = list(comps)
    rows = []
    with threadpool_limits(limits=1):
        for k, test in enumerate(names):
            # Inner validation component: next large component, never the test one.
            inner = names[(k + 1) % len(names)]
            train = [i for g in names if g not in (test, inner) for i in comps[g]]
            val, tst = comps[inner], comps[test]
            s_val, = fit_score([cases[i] for i in train], y[train], [[cases[i] for i in val]], entry)
            chosen = threshold(y[val], s_val)
            # Refit on train+validation, keep the validation-chosen threshold.
            refit = train + val
            s_test, = fit_score([cases[i] for i in refit], y[refit], [[cases[i] for i in tst]], entry)
            yt = y[tst]
            pred = s_test >= chosen['threshold']
            tp = int((pred & (yt == 1)).sum()); fp = int((pred & (yt == 0)).sum()); fn = int((~pred & (yt == 1)).sum())
            rows.append({'test_component': label_of(tst, cases), 'validation_component': label_of(val, cases),
                         'cases': len(tst), 'positives': int(yt.sum()), 'prevalence': float(yt.mean()),
                         'threshold': chosen['threshold'], 'tp': tp, 'fp': fp, 'fn': fn,
                         'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn) if tp + fn else None,
                         'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
                         'average_precision': float(average_precision_score(yt, s_test))})
    f1 = [r['f1'] for r in rows if r['f1'] is not None]
    ap = [r['average_precision'] for r in rows]
    return {'version': 'eu_cartels_component_cv_v1', 'model': 'XGBoostUnweighted', 'features': 'OperationalFeatures',
            'protocol': 'leave_one_large_component_out; threshold from a different held-out component; refit on train+validation',
            'independent_blind_test': False, 'labels_used_for_selection': 'validation_component_only',
            'components': rows, 'mean_f1': float(np.mean(f1)), 'mean_average_precision': float(np.mean(ap))}


def main():
    out = evaluate()
    target = ROOT / 'docs/benchmarks/eu_cartels_component_cv_v1/result.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for r in out['components']:
        print(f"{r['test_component']:8s} n={r['cases']:5d} pos={r['prevalence']:.2f} "
              f"P={r['precision'] or 0:.3f} R={r['recall'] or 0:.3f} F1={r['f1'] or 0:.3f} AP={r['average_precision']:.3f}")
    print(f"mean F1={out['mean_f1']:.3f} mean AP={out['mean_average_precision']:.3f}")


if __name__ == '__main__':
    main()
