"""Read-only case and native contribution readers for the frozen repeat profile."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit

from .core import FRESH_SEEDS, PRIMARY, ALL_COLUMNS
from invoice_benchmark.pair_models_v2 import COLUMNS
from .pipeline import VERSION, verify


def context(root, cohort):
    root = Path(root)
    if cohort not in FRESH_SEEDS:
        raise LookupError('Bu ağ kayıtlı değerlendirmede yok.')
    report = verify(root)
    folder = root / 'outputs' / VERSION
    source = pd.read_parquet(folder / f'networks/{cohort}/source.parquet')
    with np.load(folder / f'fresh_{cohort}_11.npz', allow_pickle=False) as saved:
        ids, scores, y = saved['source_id'].copy(), saved[PRIMARY].copy(), saved['y'].copy()
    if not np.array_equal(source.transaction_id.to_numpy(str), ids) or not np.array_equal(source.fraud_injected.to_numpy(), y):
        raise ValueError('Repeat cases misaligned')
    fit = json.loads((folder / '11.fit.json').read_text(encoding='utf8'))
    cutoff = fit['thresholds'][report['chosen']]['precision_policy']
    flagged = scores >= cutoff
    source['score'], source['threshold'] = scores, cutoff
    source['outcome'] = np.select([flagged & (y == 1), flagged & (y == 0), ~flagged & (y == 1)], ['tp', 'fp', 'fn'], default='tn')
    counts = {name: int(source.outcome.eq(name).sum()) for name in ['tp', 'fp', 'fn', 'tn']}
    row = next(c for c in report['cohorts'] if c['cohort'] == f'fresh_{cohort}')['runs'][0]['metrics']['precision_policy'][PRIMARY]
    if any(counts[key] != row[key] for key in counts):
        raise ValueError('Repeat case counts differ from reported model')
    return report, folder, source


def cases(root, cohort=FRESH_SEEDS[0], outcome='tp', page=1, limit=20):
    if outcome not in ['all', 'tp', 'fp', 'fn', 'tn'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid repeat case filter')
    report, _, source = context(root, cohort)
    selected = source if outcome == 'all' else source.loc[source.outcome.eq(outcome)]
    selected = selected.sort_values(['score', 'transaction_id'], ascending=[False, True], kind='stable')
    fields = ['transaction_id', 'datetime_utc', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days', 'fraud_injected', 'fraud_topology', 'score', 'threshold', 'outcome']
    rows = selected.iloc[(page - 1) * limit:page * limit][fields]
    return {'version': VERSION, 'cohort': cohort, 'model_seed': 11, 'chosen': report['chosen'], 'point': 'precision_policy',
        'total': len(selected), 'page': page, 'limit': limit, 'rows': json.loads(rows.to_json(orient='records', double_precision=15))}


def explanation(root, cohort, transaction_id):
    report, folder, source = context(root, cohort)
    row = source.loc[source.transaction_id.eq(transaction_id)]
    if len(row) != 1:
        raise LookupError('Bu işlem kayıtlı ağda bulunamadı.')
    chosen = report['chosen']
    bundle = joblib.load(folder / '11.joblib')
    names = ['repeat_catboost', 't2_specialist'] if chosen == 'repeat_or_specialist' else [chosen]
    columns = COLUMNS if chosen == 'control_catboost' else ALL_COLUMNS
    x = pd.read_parquet(folder / f'networks/{cohort}/features.parquet').loc[[transaction_id], columns]
    models = [bundle['models'][name] for name in names]
    scores = [float(m.predict_proba(x, thread_count=4)[0, 1]) for m in models]
    score = float(row.score.iloc[0])
    if abs(max(scores) - score) > 1e-10:
        raise ValueError('Repeat explanation differs from frozen score')
    active = int(np.argmax(scores))
    model = models[active]
    if list(model.feature_names_) != list(x):
        raise ValueError('Repeat attribution columns differ')
    pool = Pool(x, cat_features=model.get_cat_feature_indices())
    shap = model.get_feature_importance(pool, type='ShapValues', thread_count=4)[0]
    margin = float(model.predict(pool, prediction_type='RawFormulaVal', thread_count=4)[0])
    error = float(abs(shap[-1] + shap[:-1].sum() - margin))
    if error > 1e-7 or abs(expit(margin) - score) > 1e-10 or not np.isfinite(shap).all():
        raise ValueError('Repeat native attribution fails additivity/score check')
    values = json.loads(x.to_json(orient='records', double_precision=15))[0]
    facts = json.loads(row[['amount', 'payment_terms_days', 'datetime_utc', 'buyer_id', 'supplier_id']].to_json(orient='records', double_precision=15))[0]
    return {'version': VERSION, 'cohort': cohort, 'transaction_id': transaction_id, 'model_seed': 11,
        'chosen': chosen, 'active_component': names[active], 'component_scores': dict(zip(names, scores)),
        'score': score, 'threshold': float(row.threshold.iloc[0]), 'facts': facts,
        'expected_margin': float(shap[-1]), 'raw_margin': margin, 'additivity_error': error,
        'features': [{'feature': name, 'input_value': values[name], 'contribution': float(shap[i])} for i, name in enumerate(x)],
        'scope': 'Native TreeSHAP of selected single model, or ACTIVE BRANCH ONLY if max-score pair selected. Not global SHAP of max, not causal/legal evidence. Ground-truth label/topology never reason inputs. Scores not calibrated fraud probabilities.'}
