"""Read-only frozen case queues and checked, native multiclass TreeSHAP."""
from pathlib import Path

import numpy as np
from catboost import CatBoostClassifier, Pool
from scipy.special import softmax

from . import core
from .pipeline import feature_frame, labels, paths, verify


def context(root, split):
    if split not in ['test', 'challenge_test']:
        raise ValueError('Bu deneyde test ve challenge_test kullanılabilir.')
    report = verify(root)
    root, out = paths(root)
    plan = core.read(out / 'plan.json')
    frame = feature_frame(out, plan, split)
    actual = labels(root, out, split, frame.case_id.tolist())
    saved = {}
    for method in core.METHODS:
        with np.load(out / f'{split}_{method}_11.npz', allow_pickle=False) as data:
            if not np.array_equal(frame.case_id.to_numpy(str), data['case_id']):
                raise ValueError('Case and prediction rows differ')
            saved[method] = {key: data[key].copy() for key in ['predicted', 'anomaly_score', 'probabilities', 'classes']}
    return report, out, plan, frame, actual, saved


def cases(root, split='test', outcome='flagged', page=1, limit=10):
    if outcome not in ['all', 'flagged', 'fp', 'fn', 'wrong_type'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Geçersiz mutabakat vaka filtresi.')
    _, _, _, frame, actual, saved = context(root, split)
    primary = saved['catboost']
    alarm, y = primary['predicted'] != core.NORMAL, actual != core.NORMAL
    outcomes = np.select([alarm & y, alarm & ~y, ~alarm & y], ['tp', 'fp', 'fn'], default='tn')
    mask = np.ones(len(frame), dtype=bool)
    if outcome == 'flagged':
        mask = alarm
    elif outcome in ['fp', 'fn']:
        mask = outcomes == outcome
    elif outcome == 'wrong_type':
        mask = alarm & y & (primary['predicted'] != actual)
    order = np.flatnonzero(mask)
    order = sorted(order, key=lambda i: (-primary['anomaly_score'][i], str(frame.case_id.iloc[i])))
    rows = [{'case_id': str(frame.case_id.iloc[i]), 'actual': str(actual[i]), 'predicted': str(primary['predicted'][i]),
             'publisher_prediction': str(saved['publisher_ml']['predicted'][i]), 'outcome': str(outcomes[i]),
             'score': float(primary['anomaly_score'][i])} for i in order[(page - 1) * limit:page * limit]]
    return {'version': core.VERSION, 'split': split, 'model_seed': 11, 'filter': outcome, 'page': page, 'limit': limit,
            'total': len(order), 'rows': rows}


def native_attribution(model, x):
    if len(x) != 1 or not x.columns.is_unique or list(x) != list(model.feature_names_):
        raise ValueError('Exactly one row with registered model features required')
    pool = Pool(x, cat_features=model.get_cat_feature_indices())
    shap = np.asarray(model.get_feature_importance(pool, type='ShapValues', thread_count=4), float)[0]
    margins = np.asarray(model.predict(pool, prediction_type='RawFormulaVal', thread_count=4), float)[0]
    probabilities = np.asarray(model.predict_proba(pool, thread_count=4), float)[0]
    if shap.shape != (len(model.classes_), len(x.columns) + 1) or not np.isfinite(shap).all():
        raise ValueError('Invalid multiclass attribution shape or values')
    error = float(np.max(np.abs(shap[:, :-1].sum(axis=1) + shap[:, -1] - margins)))
    if error > 1e-7 or np.max(np.abs(softmax(margins) - probabilities)) > 1e-7:
        raise ValueError('Multiclass attribution fails margin/probability check')
    predicted = int(np.argmax(probabilities))
    normal = list(model.classes_).index(core.NORMAL)
    # For an alarm explain chosen error type vs normal; for normal explain
    # normal vs its strongest alternative. All 147 terms reconstruct the gap.
    runner = int(np.argsort(probabilities)[-2])
    reference = normal if predicted != normal else runner
    differences = shap[predicted] - shap[reference]
    margin_gap = float(margins[predicted] - margins[reference])
    gap_error = abs(float(differences[:-1].sum() + differences[-1]) - margin_gap)
    if gap_error > 1e-7:
        raise ValueError('Contrast attribution fails additivity')
    return {'predicted': str(model.classes_[predicted]), 'reference': str(model.classes_[reference]),
            'probabilities': {str(c): float(p) for c, p in zip(model.classes_, probabilities)},
            'score': float(1 - probabilities[normal]), 'expected_margin_gap': float(differences[-1]),
            'raw_margin_gap': margin_gap, 'additivity_error': max(error, gap_error), 'tolerance': 1e-7,
            'contributions': differences[:-1].tolist()}


def explanation(root, split, identity):
    _, out, plan, frame, actual, saved = context(root, split)
    positions = np.flatnonzero(frame.case_id.to_numpy(str) == identity)
    if len(positions) != 1:
        raise LookupError('Bu vaka seçilen test bölümünde yok.')
    i = int(positions[0])
    x = frame.iloc[[i]].drop(columns='case_id')
    model = CatBoostClassifier().load_model(out / 'catboost_11.cbm')
    result = native_attribution(model, x)
    if result['predicted'] != saved['catboost']['predicted'][i] or abs(result['score'] - saved['catboost']['anomaly_score'][i]) > 1e-7:
        raise ValueError('Explanation differs from frozen predictions')
    registry = {f['name']: f for f in plan['features']}
    values = __import__('json').loads(x.to_json(orient='records', double_precision=15))[0]
    features = [{'feature': name, 'input_value': values[name], 'contribution': contribution,
                 'definition': registry[name]['definition'], 'source_tables': registry[name]['source_tables'],
                 'feature_type': registry[name]['feature_type'], 'missing_handling': registry[name]['missing_handling']}
                for name, contribution in zip(x.columns, result.pop('contributions'))]
    route = next(r for r in core.read(out / 'routes.json')[split] if r['case_id'] == identity)
    return {'version': core.VERSION, 'split': split, 'case_id': identity, 'model_seed': 11,
            'actual': str(actual[i]), 'publisher_prediction': str(saved['publisher_ml']['predicted'][i]),
            'route': route, **result, 'features': features,
            'scope': 'Native multiclass TreeSHAP: predicted class raw margin minus reference class margin. All147 features reconstruct the gap. Model association, not causal/legal proof. No LLM. Labels are evaluation-only; score is not calibrated fraud probability.'}
