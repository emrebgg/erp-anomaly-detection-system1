"""Read-only family predictions and label-free System 2 handoff."""
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from catboost import Pool
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath
from scipy.special import softmax

from finrca_benchmark.core import read, sha
from payables_pilot.core import digest
from . import core, evidence, metrics, pipeline


def context(root, cohort):
    root = Path(root).resolve()
    allowed = {f'{kind}_{seed}': (kind, seed) for kind, seed in core.cohorts('test')}
    if cohort not in allowed:
        raise LookupError('Ağ bu yeni model deneyinde bulunmuyor.')
    report = pipeline.verify(root)
    out = root / 'outputs' / core.VERSION
    publication = read(root / 'docs/benchmarks' / core.VERSION / 'publication.json')
    folder = out / 'worlds' / cohort
    paths = [folder / 'predictions.parquet', folder / 'generation.json', out / 'matrices' / cohort / 'features.parquet']
    for path in paths:
        if sha(path) != publication['local_artifacts'][path.relative_to(out).as_posix()]:
            raise ValueError('Prediction, source or matrix differs from publication')
    generation = read(folder / 'generation.json')
    pipeline.check_files(folder, generation['files_sha256'])
    return root, out, folder, allowed[cohort][0], report


def listing(root, source='finrca', family='all', outcome='alarms', page=1, limit=8):
    if source not in ('finrca', 'synb2b'):
        raise LookupError('Kaynak bulunamadı.')
    if family not in ['all', *core.CLASSES, 'insufficient_evidence'] or outcome not in ['all', 'alarms', 'tp', 'normal_fp', 'outside_alarm', 'fn', 'wrong_family']:
        raise ValueError('Invalid model filter')
    if page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid page')
    frames = []
    for kind, seed in core.cohorts('test'):
        if kind != source: continue
        cohort = f'{kind}_{seed}'
        _, out, folder, _, report = context(root, cohort)
        info = read(out / 'freeze.json')['fits'][f'{core.CANDIDATE}_11']
        p = pd.read_parquet(folder / 'predictions.parquet')
        values = p[[f'{core.CANDIDATE}_11__' + c for c in core.CLASSES]].to_numpy(float)
        decoded = metrics.decode(values, np.repeat(kind, len(p)), info['threshold'])
        y, raw = pipeline.target_labels(folder, p.index, kind)
        rows = pd.DataFrame({'cohort': cohort, 'case_id': p.index, 'score': decoded['score'], 'alarm': decoded['alarm'],
            'decision': decoded['decision'], 'actual': y, 'actual_type': raw.type.to_numpy(),
            'available': decoded['available']})
        rows['predicted_class'] = [core.CLASSES[i] if i >= 0 else 'insufficient_evidence' for i in decoded['decision']]
        rows['actual_class'] = [core.CLASSES[i] for i in y]
        target = rows.actual.between(1, 4)
        masks = {'all': np.ones(len(rows), bool), 'alarms': rows.alarm, 'tp': target & rows.alarm,
            'normal_fp': rows.actual.eq(0) & rows.alarm, 'outside_alarm': rows.actual.eq(5) & rows.alarm,
            'fn': target & ~rows.alarm, 'wrong_family': target & rows.alarm & rows.decision.ne(rows.actual)}
        mask = masks[outcome]
        if family != 'all': mask &= rows.predicted_class.eq(family)
        frames.append(rows.loc[mask])
    selected = pd.concat(frames).sort_values(['score', 'cohort', 'case_id'], ascending=[False, True, True], kind='stable')
    import json
    return {'version': core.VERSION, 'prediction_lock_sha256': report['prediction_lock_sha256'],
        'model_predicts_family': True, 'source': source, 'page': page, 'limit': limit, 'total': len(selected),
        'rows': json.loads(selected.iloc[(page - 1) * limit:page * limit].to_json(orient='records', double_precision=15))}


def packet(root, cohort, identity):
    root, out, folder, kind, report = context(root, cohort)
    frozen = read(out / 'freeze.json')
    info = frozen['fits'][f'{core.CANDIDATE}_11']
    saved = pd.read_parquet(folder / 'predictions.parquet')
    if identity not in saved.index:
        raise LookupError('Kayıt bu ağda bulunamadı.')
    x = pd.read_parquet(out / 'matrices' / cohort / 'features.parquet').loc[[identity], info['features']]
    model = pipeline.load_model(out, info)
    p = pipeline.probabilities(model, x)[0]
    expected = saved.loc[identity, [f'{core.CANDIDATE}_11__' + c for c in core.CLASSES]].to_numpy(float)
    if not np.allclose(p, expected, atol=1e-7, rtol=0):
        raise ValueError('Native model probability differs from frozen prediction')
    decoded = metrics.decode(p[None, :], [kind], info['threshold'])
    predicted = int(decoded['decision'][0])
    explained = predicted if predicted >= 0 else int(p.argmax())
    alternative = int(np.argmax(np.where(np.arange(6) == explained, -1., p)))
    shap = np.asarray(model.get_feature_importance(Pool(x), type='ShapValues', thread_count=4))[0]
    raw = np.asarray(model.predict(x, prediction_type='RawFormulaVal', thread_count=4))[0]
    if shap.shape != (6, len(x.columns) + 1) or not np.allclose(shap[:, :-1].sum(axis=1) + shap[:, -1], raw, atol=1e-7) or not np.allclose(softmax(raw), p, atol=1e-7):
        raise ValueError('Native multiclass contributions do not reconstruct probabilities')
    difference = shap[explained] - shap[alternative]
    if kind == 'synb2b':
        records, truncated = evidence.syn_records(folder, identity)
        route = {'primary_entity_type': 'invoice', 'primary_entity_id': identity}
    else:
        routes = read(folder / 'routes.json')
        matched = [r for r in routes if r['case_id'] == identity]
        if len(matched) != 1: raise ValueError('Primary route not unique')
        route = {k: matched[0][k] for k in ['primary_entity_type', 'primary_entity_id']}
        records, truncated = evidence.fin_records(folder, route)
    from joint_finance_v2.service import observations
    contributions = [{'feature': name, 'value': float(x[name].iloc[0]) if pd.notna(x[name].iloc[0]) else None,
        'contribution': float(difference[i])} for i, name in enumerate(x.columns)]
    result = {'version': core.VERSION, 'packet_id': digest({'model': info['model_sha256'], 'cohort': cohort, 'primary': route}),
        'purpose': 'system2_interpretation_input_without_evaluator_answers', 'system2_used': False,
        'provenance': {'synthetic': True, 'model_sha256': info['model_sha256'], 'prediction_lock_sha256': report['prediction_lock_sha256']},
        'primary_record': route,
        'system1': {'predicted_class': core.CLASSES[predicted] if predicted >= 0 else 'insufficient_evidence',
            'target_score': float(decoded['score'][0]), 'threshold': info['threshold'],
            'target_alarm': bool(decoded['alarm'][0]), 'evidence_available': bool(decoded['available'][0]),
            'class_scores': {c: float(p[i]) for i, c in enumerate(core.CLASSES)}},
        'observed_signals': observations(x.iloc[0]), 'records': records,
        'retrieval': {'strategy': 'bounded_operational_links_and_same_vendor_candidates', 'truncated': truncated,
            'complete_required_evidence_verified': False},
        'numeric_explanation': {'explained_class': core.CLASSES[explained], 'alternative_class': core.CLASSES[alternative],
            'base_margin_difference': float(difference[-1]), 'raw_margin_difference': float(raw[explained] - raw[alternative]),
            'additivity_error': abs(float(difference.sum() - (raw[explained] - raw[alternative]))),
            'features': sorted(contributions, key=lambda v: abs(v['contribution']), reverse=True),
            'explains': 'class_margin_difference_not_aggregate_target_score_or_causal_fact'},
        'limits': ['Synthetic producer evaluation only; no real-company or expert legal validation.',
            'Predicted classes are model hypotheses, not confirmed causes or violations.',
            'Bounded retrieved records may be incomplete; System2 must identify missing evidence.',
            'Mevzuat retrieval and LLM justification belong to System2 and are not executed here.']}
    evidence.assert_no_answers(result)
    return result


def router(root):
    api = APIRouter(prefix='/api/payables-model')

    def serve(fn, *args):
        try: return fn(root, *args)
        except KeyError as exc: raise HTTPException(503, 'Yeni model raporunun yapısı doğrulanamadı.') from exc
        except LookupError as exc: raise HTTPException(404, str(exc)) from exc
        except (OSError, ValueError, TypeError) as exc: raise HTTPException(503, 'Yeni model veya kaynak kanıtları doğrulanamadı.') from exc

    @api.get('/report')
    def report(): return serve(pipeline.verify)

    @api.get('/cases')
    def cases(source: Literal['synb2b', 'finrca'] = 'finrca',
              family: Literal['all', 'normal', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside', 'insufficient_evidence'] = 'all',
              outcome: Literal['all', 'alarms', 'tp', 'normal_fp', 'outside_alarm', 'fn', 'wrong_family'] = 'alarms',
              page: int = Query(1, ge=1, le=10000), limit: int = Query(8, ge=1, le=100)):
        return serve(listing, source, family, outcome, page, limit)

    @api.get('/system2-packet/{cohort}/{identity}')
    def handoff(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(packet, cohort, identity)

    return api
