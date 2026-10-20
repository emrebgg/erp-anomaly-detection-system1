"""Read-only study inspection and stateless scoring with the ONE frozen model."""
from typing import Literal
import json

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, Pool
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath
from scipy.special import expit

from . import core, features, pipeline, schema
from .schema import ScoreRequest


def load(root):
    _, out, plan, frozen = pipeline.locked(root)
    model = CatBoostClassifier().load_model(out / 'model.cbm')
    if list(model.feature_names_) != features.COLUMNS or model.tree_count_ != core.PARAMETERS['iterations']:
        raise ValueError('Portable classifier registry differs')
    return out, frozen, model


def score(root, request):
    out, frozen, model = load(root)
    events = schema.frame(request.events)
    x = features.build(events)
    scores = model.predict_proba(x, thread_count=4)[:, 1]
    if not np.isfinite(scores).all():
        raise ValueError('Portable scores are not finite')
    return {'version': core.VERSION, 'schema_version': schema.VERSION, 'model_sha256': frozen['model_sha256'],
        'threshold': frozen['threshold'], 'fit_count': 1, 'refitted': False,
        'rows': [{'record_id': str(identity), 'score': float(s), 'alarm': bool(s >= frozen['threshold'])}
                 for identity, s in zip(x.index, scores)],
        'scope': 'Positive invoice-history screening. No PO/approval/payment/bank reconciliation facts. Score is not calibrated fraud probability. No state is saved or fitted.'}


def context(root, cohort):
    allowed = [f'synb2b_{s}' for s in core.SOURCE_TEST_SEEDS] + [f'finrca_{s}' for s in core.TARGET_SEEDS]
    if cohort not in allowed:
        raise LookupError('Bu kaynak/ağ kayıtlı ortak model deneyinde yok.')
    report = pipeline.verify(root)
    _, out = pipeline.paths(root)
    folder = out / 'worlds' / cohort
    pipeline.verify_world(folder, pipeline.read(out / 'freeze.json'))
    prediction = pipeline.read(folder / 'predictions.json')
    if prediction['model_sha256'] != report['model_sha256'] or prediction['threshold'] != report['threshold']:
        raise ValueError('Cohort uses a different classifier or threshold')
    raw = pd.DataFrame(prediction['rows']).set_index('case_id')
    labels = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
    if set(raw.index) != set(labels.index) or not labels.index.is_unique:
        raise ValueError('Case labels are not aligned')
    raw = raw.join(labels)
    scored = raw.score.notna()
    alarm, y = raw.alarm.eq(True), raw.y.eq(1)
    raw['outcome'] = np.select([~scored & y, ~scored, alarm & y, alarm & ~y, ~alarm & y],
        ['abstained_positive', 'abstained_negative', 'tp', 'fp', 'fn'], default='tn')
    return report, out, folder, raw


def cases(root, cohort, outcome='flagged', page=1, limit=10):
    if outcome not in ['all', 'flagged', 'fp', 'fn', 'abstained'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Geçersiz ortak model vaka filtresi.')
    report, _, _, raw = context(root, cohort)
    mask = pd.Series(True, index=raw.index)
    if outcome == 'flagged':
        mask = raw.alarm.eq(True)
    elif outcome in ['fp', 'fn']:
        mask = raw.outcome.eq(outcome)
    elif outcome == 'abstained':
        mask = raw.score.isna()
    selected = raw.loc[mask].reset_index().sort_values(['score', 'case_id'], ascending=[False, True], na_position='last', kind='stable')
    fields = ['case_id', 'primary_entity_type', 'primary_entity_id', 'score', 'alarm', 'abstention', 'y', 'type', 'outcome']
    rows = json.loads(selected.iloc[(page-1)*limit:page*limit][fields].to_json(orient='records', double_precision=15))
    return {'version': core.VERSION, 'cohort': cohort, 'model_sha256': report['model_sha256'], 'threshold': report['threshold'],
            'filter': outcome, 'page': page, 'limit': limit, 'total': len(selected), 'rows': rows}


def attribution(model, x):
    if len(x) != 1 or list(x) != list(model.feature_names_):
        raise ValueError('Exactly one registered portable feature row required')
    shap = np.asarray(model.get_feature_importance(Pool(x), type='ShapValues', thread_count=4), float)[0]
    margin = float(model.predict(x, prediction_type='RawFormulaVal', thread_count=4)[0])
    probability = float(model.predict_proba(x, thread_count=4)[0, 1])
    error = abs(float(shap[:-1].sum() + shap[-1]) - margin)
    if len(shap) != len(features.COLUMNS) + 1 or not np.isfinite(shap).all() or error > 1e-7 or abs(expit(margin) - probability) > 1e-7:
        raise ValueError('Portable model attribution fails reconstruction')
    return {'score': probability, 'raw_margin': margin, 'expected_margin': float(shap[-1]), 'additivity_error': error,
            'features': [{'feature': name, 'input_value': float(x[name].iloc[0]), 'contribution': float(shap[i])} for i, name in enumerate(x)]}


def explanation(root, cohort, identity):
    report, _, folder, raw = context(root, cohort)
    if identity not in raw.index:
        raise LookupError('Vaka seçilen kaynakta bulunamadı.')
    row = raw.loc[identity]
    result = {'version': core.VERSION, 'cohort': cohort, 'case_id': identity, 'model_sha256': report['model_sha256'],
        'threshold': report['threshold'], 'actual_type': str(row['type']), 'actual_y': int(row.y),
        'status': 'abstained' if pd.isna(row.score) else 'scored', 'abstention': row.abstention if pd.isna(row.score) else None}
    if result['status'] == 'abstained':
        return result
    _, frozen, model = load(root)
    x = pd.read_parquet(folder / 'features.parquet').loc[[row.primary_entity_id], features.COLUMNS]
    reason = attribution(model, x)
    if abs(reason['score'] - row.score) > 1e-7:
        raise ValueError('Portable attribution differs from frozen prediction')
    event = pd.read_parquet(folder / 'events.parquet').set_index('record_id').loc[row.primary_entity_id]
    return {**result, **reason, 'facts': {'record_id': str(row.primary_entity_id), 'observed_at': str(event.observed_at),
            'amount': str(event.amount), 'currency': str(event.currency), 'payment_terms_days': None if pd.isna(event.payment_terms_days) else float(event.payment_terms_days)},
            'scope': 'Native41-feature binary TreeSHAP. Same frozen classifier across sources; no LLM or label input. Association is not legal/causal proof.'}


def router(root):
    api = APIRouter(prefix='/portable-invoices')
    def serve(fn, *args):
        try:
            return fn(root, *args)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (OSError, ValueError, TypeError) as exc:
            raise HTTPException(503, 'Ortak model paketi doğrulanamadı: ' + str(exc)) from exc

    @api.get('')
    def report():
        def verified(base):
            result = pipeline.verify(base)
            _, out = pipeline.paths(base)
            for cohort in result['cohorts']:
                pipeline.verify_world(out / 'worlds' / f"{cohort['kind']}_{cohort['seed']}", pipeline.read(out / 'freeze.json'))
            return result
        return serve(verified)

    @api.get('/schema')
    def contract():
        return ScoreRequest.model_json_schema()

    @api.get('/cases')
    def queue(cohort: str = Query('finrca_2026102051', max_length=40),
              outcome: Literal['all', 'flagged', 'fp', 'fn', 'abstained'] = 'flagged',
              page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        return serve(cases, cohort, outcome, page, limit)

    @api.get('/explanation/{cohort}/{identity}')
    def reason(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(explanation, cohort, identity)

    @api.post('/score')
    def infer(payload: ScoreRequest):
        return serve(score, payload)
    return api
