"""Read-only paired errors and native TreeSHAP for model seed11."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit

from .core import VERSION, FRESH_SEEDS, METHODS, FEATURES, text, predict
from .pipeline import verify


def context(root, cohort):
    root = Path(root)
    if cohort not in FRESH_SEEDS:
        raise LookupError('Bu ağ eşleşmiş deneyde yok.')
    report = verify(root)
    folder = root / 'outputs' / VERSION
    source = pd.read_parquet(folder / f'networks/{cohort}/source.parquet')
    runs = next(c for c in report['cohorts'] if c['seed'] == cohort)['runs']
    selected = [run for run in runs if run['seed'] == 11]
    if len(selected) != 1:
        raise ValueError('Matched seed11 metrics missing or duplicated')
    metrics = selected[0]['metrics']
    with np.load(folder / f'{cohort}_11.npz', allow_pickle=False) as saved:
        if not np.array_equal(text(source.transaction_id), saved['source_id']) or not np.array_equal(source.fraud_injected, saved['y']):
            raise ValueError('Matched cases misaligned')
        for method in METHODS:
            source[method + '_score'] = saved[method]
            source[method + '_threshold'] = metrics[method]['threshold']
            source[method + '_alarm'] = saved[method] >= metrics[method]['threshold']
    y, primary, control = source.fraud_injected.eq(1), source.repeat90_alarm, source.control74_alarm
    source['outcome'] = np.select([primary & y, primary & ~y, ~primary & y], ['tp', 'fp', 'fn'], default='tn')
    for name in ['tp', 'fp', 'fn', 'tn']:
        if int(source.outcome.eq(name).sum()) != metrics['repeat90'][name]:
            raise ValueError('Matched case counts differ')
    source['change'] = np.select([primary & ~control & y, ~primary & control & y,
        primary & ~control & ~y, ~primary & control & ~y], ['new_tp', 'lost_tp', 'new_fp', 'removed_fp'], default='same')
    return folder, source


def cases(root, cohort=FRESH_SEEDS[0], change='all', page=1, limit=10):
    if change not in ['all', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp', 'fp', 'fn', 't2'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid matched filter')
    _, source = context(root, cohort)
    mask = source.index == source.index
    if change in ['fp', 'fn']:
        mask = source.outcome.eq(change)
    elif change == 't2':
        mask = source.fraud_topology.eq('T2_invoice_cycling')
    elif change != 'all':
        mask = source.change.eq(change)
    selected = source.loc[mask].sort_values(['repeat90_score', 'transaction_id'], ascending=[False, True], kind='stable')
    fields = ['transaction_id', 'amount', 'fraud_injected', 'fraud_topology', 'outcome', 'change',
        *[method + suffix for method in METHODS for suffix in ['_score', '_threshold', '_alarm']]]
    rows = selected.iloc[(page - 1) * limit:page * limit][fields]
    return {'version': VERSION, 'cohort': cohort, 'model_seed': 11, 'filter': change, 'page': page, 'limit': limit,
        'total': len(selected), 'rows': json.loads(rows.to_json(orient='records', double_precision=15))}


def explanation(root, cohort, identity):
    folder, source = context(root, cohort)
    row = source.loc[source.transaction_id.eq(identity)]
    if len(row) != 1:
        raise LookupError('Bu işlem eşleşmiş ağda bulunamadı.')
    x = pd.read_parquet(folder / f'networks/{cohort}/features.parquet').loc[[identity]]
    models = {}
    for method in METHODS:
        model = joblib.load(folder / f'11_{method}.joblib')
        score = float(row[method + '_score'].iloc[0])
        if abs(float(predict(model, x, method)[0]) - score) > 1e-10:
            raise ValueError('Matched explanation frozen score differs')
        inputs = x[FEATURES[method]]
        pool = Pool(inputs, cat_features=model.get_cat_feature_indices())
        shap = model.get_feature_importance(pool, type='ShapValues', thread_count=4)[0]
        margin = float(model.predict(pool, prediction_type='RawFormulaVal', thread_count=4)[0])
        error = float(abs(shap[-1] + shap[:-1].sum() - margin))
        if error > 1e-7 or abs(expit(margin) - score) > 1e-10 or not np.isfinite(shap).all():
            raise ValueError('Matched native attribution fails additivity/score check')
        values = json.loads(inputs.to_json(orient='records', double_precision=15))[0]
        models[method] = {'score': score, 'threshold': float(row[method + '_threshold'].iloc[0]),
            'expected_margin': float(shap[-1]), 'raw_margin': margin, 'additivity_error': error,
            'features': [{'feature': name, 'input_value': values[name], 'contribution': float(shap[i])} for i, name in enumerate(inputs)]}
    facts = json.loads(row[['amount', 'payment_terms_days', 'datetime_utc', 'buyer_id', 'supplier_id']].to_json(orient='records', double_precision=15))[0]
    return {'version': VERSION, 'cohort': cohort, 'transaction_id': identity, 'model_seed': 11,
        'facts': facts, 'models': models, 'scope': 'Native TreeSHAP for each exact frozen model separately; raw log-odds contributions, not causal/legal evidence. Labels/topologies never explanation inputs. Scores are not calibrated fraud probabilities.'}
