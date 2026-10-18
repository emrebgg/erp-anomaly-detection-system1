"""Native SHAP of the selected frozen binary model or active max-score branch."""
import json

import joblib
import numpy as np
from catboost import Pool
from scipy.special import expit

from .service import InvoiceCaseNotFound
from .source import digest

COMPONENTS = ['aug_catboost_d6', 't2_specialist']


def active_contributions(models, features, expected_score, names=None):
    names = COMPONENTS if names is None else names
    if len(models) != len(names) or not models:
        raise ValueError('Invoice explanation component inventory differs')
    if len(features) != 1:
        raise ValueError('Explain exactly one transaction')
    scores = [float(model.predict_proba(features, thread_count=4)[0, 1]) for model in models]
    if abs(max(scores) - expected_score) > 1e-10:
        raise ValueError('Active component differs from saved ensemble score')
    active = int(np.argmax(scores))  # Stable ties: first component.
    model = models[active]
    if list(model.feature_names_) != list(features):
        raise ValueError('Invoice SHAP feature ordering differs')
    pool = Pool(features, cat_features=model.get_cat_feature_indices())
    values = np.asarray(model.get_feature_importance(pool, type='ShapValues', thread_count=4))[0]
    raw = float(model.predict(pool, prediction_type='RawFormulaVal', thread_count=4)[0])
    error = abs(values[-1] + values[:-1].sum() - raw)
    if not np.isfinite(values).all() or error > 1e-7 or abs(expit(raw) - expected_score) > 1e-10:
        raise ValueError('Invoice SHAP fails raw margin/score reconstruction')
    inputs = json.loads(features.to_json(orient='records', double_precision=15))[0]
    return {'active_component': names[active], 'component_scores': dict(zip(names, scores)),
        'expected_margin': float(values[-1]), 'raw_margin': raw, 'reconstructed_score': float(expit(raw)), 'additivity_error': float(error),
        'features': [{'feature': name, 'input_value': inputs[name], 'contribution': float(values[i])} for i, name in enumerate(features)]}


def read_explanation(service, identity):
    service.assert_unchanged()
    selected = service.report['selected_model']
    if selected not in ['aug_t2_max', *COMPONENTS]:
        raise ValueError('No unverified invoice ensemble explanation fallback')
    if identity not in service.events.index:
        raise InvoiceCaseNotFound(identity)
    event = service.events.loc[identity]
    features = service.features.loc[[identity]]
    names = COMPONENTS if selected == 'aug_t2_max' else [selected]
    models = [joblib.load(service.augmented_output / (name + '.joblib')).model for name in names]
    result = active_contributions(models, features, float(event.score), names)
    return {'version': 'invoice_active_shap_v3', 'analysis_id': service.report['analysis_id'], 'transaction_id': identity,
        'selected_model': selected, 'threshold': service.report['selected_threshold'],
        'flagged': bool(event.score >= service.report['selected_threshold']), **result,
        'explanation_code_sha256': digest(service.root / 'invoice_benchmark/active_explanation_v3.py'),
        'interpretation': ('Native TreeSHAP of the selected binary model.' if selected != 'aug_t2_max' else
            'Ensemble score = max(two binary scores). Native TreeSHAP of active branch only, NOT global SHAP of max ensemble; inactive branch and branch switching not attributed.') +
            ' Label/topology/outcome never enter reasons. Contributions are not causal effects; scores are not calibrated fraud probabilities.'}
