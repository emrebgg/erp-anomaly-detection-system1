"""Frozen learner scores, honest error queues and native single-model SHAP."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit
from xgboost import DMatrix

from .core import VERSION, METHODS, POINTS, TEST_SEEDS, COLUMNS, encoded, text, predict
from .pipeline import verify, load_model


def context(root, cohort, point):
    root = Path(root)
    if cohort not in TEST_SEEDS or point not in POINTS:
        raise LookupError('Bu ağ veya karar profili kayıtlı deneyde yok.')
    report = verify(root)
    folder = root / 'outputs' / VERSION
    raw = pd.read_parquet(folder / f'networks/{cohort}/source.parquet')
    cohort_report = next(c for c in report['cohorts'] if c['seed'] == cohort)
    runs = [r for r in cohort_report['runs'] if r['seed'] == 11]
    if len(runs) != 1:
        raise ValueError('Learner seed11 metrics missing or duplicated')
    metrics = runs[0]['metrics'][point]
    with np.load(folder / f'{cohort}_11.npz', allow_pickle=False) as saved:
        if not np.array_equal(text(raw.transaction_id), saved['source_id']) or not np.array_equal(raw.fraud_injected, saved['y']):
            raise ValueError('Learner source and score rows differ')
        for method in METHODS:
            raw[method + '_score'] = saved[method]
            raw[method + '_threshold'] = metrics[method]['threshold']
            raw[method + '_alarm'] = saved[method] >= metrics[method]['threshold']
    chosen = report['selected_family']
    primary, control, y = raw[chosen + '_alarm'], raw.catboost_alarm, raw.fraud_injected.eq(1)
    raw['score'], raw['threshold'], raw['alarm'] = raw[chosen + '_score'], raw[chosen + '_threshold'], primary
    raw['outcome'] = np.select([primary & y, primary & ~y, ~primary & y], ['tp', 'fp', 'fn'], default='tn')
    raw['change'] = np.select([primary & ~control & y, ~primary & control & y, primary & ~control & ~y, ~primary & control & ~y],
        ['new_tp', 'lost_tp', 'new_fp', 'removed_fp'], default='same')
    for key in ['tp', 'fp', 'fn', 'tn']:
        if int(raw.outcome.eq(key).sum()) != metrics[chosen][key]:
            raise ValueError('Learner queue confusion counts differ')
    return report, folder, raw


def cases(root, cohort=TEST_SEEDS[0], point='precision92', change='flagged', page=1, limit=10):
    if change not in ['all', 'flagged', 'fp', 'fn', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp', 't2'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid learner queue filter')
    report, _, raw = context(root, cohort, point)
    mask = np.ones(len(raw), dtype=bool)
    if change == 'flagged':
        mask = raw.alarm
    elif change in ['fp', 'fn']:
        mask = raw.outcome.eq(change)
    elif change in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp']:
        mask = raw.change.eq(change)
    elif change == 't2':
        mask = raw.fraud_topology.eq('T2_invoice_cycling')
    selected = raw.loc[mask].sort_values(['score', 'transaction_id'], ascending=[False, True], kind='stable')
    fields = ['transaction_id', 'amount', 'fraud_injected', 'fraud_topology', 'outcome', 'change', 'score', 'threshold',
        *[m + suffix for m in METHODS for suffix in ['_score', '_threshold', '_alarm']]]
    rows = selected.iloc[(page - 1) * limit:page * limit][fields]
    return {'version': VERSION, 'selected_family': report['selected_family'], 'cohort': cohort, 'point': point,
        'model_seed': 11, 'filter': change, 'page': page, 'limit': limit, 'total': len(selected),
        'rows': json.loads(rows.to_json(orient='records', double_precision=15))}


def attribution(model, method, x, levels):
    if len(x) != 1 or not x.index.is_unique:
        raise ValueError('Attribution requires exactly one unique transaction row')
    if method == 'catboost':
        pool = Pool(x[COLUMNS], cat_features=model.get_cat_feature_indices())
        shap = model.get_feature_importance(pool, type='ShapValues', thread_count=4)[0]
        margin = float(model.predict(pool, prediction_type='RawFormulaVal', thread_count=4)[0])
    elif method == 'lightgbm':
        inputs = encoded(x, levels)
        shap = np.asarray(model.booster_.predict(inputs, pred_contrib=True, num_threads=4))[0]
        margin = float(model.booster_.predict(inputs, raw_score=True, num_threads=4)[0])
    elif method == 'xgboost':
        inputs = DMatrix(encoded(x, levels), enable_categorical=True)
        shap = model.get_booster().predict(inputs, pred_contribs=True)[0].astype(float)
        margin = float(model.get_booster().predict(inputs, output_margin=True)[0])
    else:
        raise ValueError('Unknown attribution learner')
    score = float(predict(model, method, x, levels)[0])
    error = float(abs(float(shap[-1]) + shap[:-1].sum() - margin))
    tolerance = 2e-4 if method == 'xgboost' else 1e-7
    if len(shap) != len(COLUMNS) + 1 or not np.isfinite(shap).all() or error > tolerance or abs(expit(margin) - score) > 1e-6:
        raise ValueError('Learner native attribution fails margin/score check')
    values = json.loads(x[COLUMNS].to_json(orient='records', double_precision=15))[0]
    return {'score': score, 'expected_margin': float(shap[-1]), 'raw_margin': margin, 'additivity_error': error,
        'tolerance': tolerance, 'features': [{'feature': name, 'input_value': values[name], 'contribution': float(shap[i])} for i, name in enumerate(COLUMNS)]}


def explanation(root, cohort, identity, point='precision92'):
    report, folder, raw = context(root, cohort, point)
    row = raw.loc[raw.transaction_id.eq(identity)]
    if len(row) != 1:
        raise LookupError('Bu işlem kayıtlı deneyde bulunamadı.')
    x = pd.read_parquet(folder / f'networks/{cohort}/features.parquet').loc[[identity], COLUMNS]
    levels = json.loads((folder / 'categories.json').read_text())
    models = {}
    for method in METHODS:
        result = attribution(load_model(folder, 11, method), method, x, levels)
        if abs(result['score'] - float(row[method + '_score'].iloc[0])) > 1e-7:
            raise ValueError('Learner attribution differs from frozen score')
        models[method] = {**result, 'threshold': float(row[method + '_threshold'].iloc[0])}
    facts = json.loads(row[['amount', 'payment_terms_days', 'datetime_utc', 'buyer_id', 'supplier_id']].to_json(orient='records', double_precision=15))[0]
    return {'version': VERSION, 'selected_family': report['selected_family'], 'cohort': cohort, 'point': point,
        'model_seed': 11, 'transaction_id': identity, 'facts': facts, 'models': models,
        'scope': 'Separate native single-model TreeSHAP, raw log-odds. Finite precision tolerance disclosed, never causal/legal evidence. Label/topology never attribution inputs. No LLM. Score is not calibrated fraud probability.'}
