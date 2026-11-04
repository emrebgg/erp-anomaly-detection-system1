"""Read-only V3 results and answer-free operational evidence."""
from pathlib import Path
import json
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha
from payables_model import metrics as decisions, evidence
from payables_model_v2.service import contributions, OUTCOMES
from payables_pilot.core import digest
from . import core, pipeline, features

CLASSES = pipeline.CLASSES


def context(root, cohort):
    root = Path(root).resolve()
    allowed = {f'{k}_{s}': k for k, s in core.cohorts('test')}
    if cohort not in allowed:
        raise LookupError('Ağ V3 testinde bulunmuyor.')
    report = pipeline.verify(root)
    out = root / 'outputs' / core.VERSION
    folder = out / 'worlds' / cohort
    pub = read(root / 'docs/benchmarks' / core.VERSION / 'publication.json')
    for path in [folder / 'predictions.parquet', folder / 'generation.json', out / 'matrices' / cohort / 'features.parquet']:
        if sha(path) != pub['local_artifacts'][path.relative_to(out).as_posix()]:
            raise ValueError('V3 evidence differs')
    pipeline.v1.check_files(folder, read(folder / 'generation.json')['files_sha256'])
    return root, out, folder, allowed[cohort], report


def listing(root, source='synb2b', family='all', outcome='alarms', page=1, limit=8):
    if source not in core.KINDS or family not in ['all', *CLASSES, 'insufficient_evidence'] or outcome not in OUTCOMES:
        raise ValueError('Invalid V3 filter')
    if page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid pagination')
    frames = []
    for kind, seed in core.cohorts('test'):
        if kind != source:
            continue
        cohort = f'{kind}_{seed}'
        root, out, folder, _, report = context(root, cohort)
        frozen = read(out / 'freeze.json')
        selected = report['selected_profile'] if kind == 'synb2b' else 'retained_v2'
        previous = 'v2_catboost_fixed' if kind == 'synb2b' else 'retained_v2'
        p = pd.read_parquet(folder / 'predictions.parquet')
        def decode(profile):
            name = f'{profile}_11'
            values = p[[name + '__' + c for c in CLASSES]].to_numpy(float)
            return decisions.decode(values, np.repeat(kind, len(p)), frozen['fits'][name]['threshold'])
        d, ref = decode(selected), decode(previous)
        y, _ = pipeline.v1.target_labels(folder, p.index, kind)
        target = (y >= 1) & (y <= 4)
        masks = {'all': np.ones(len(y), bool), 'alarms': d['alarm'], 'tp': target & d['alarm'],
                 'normal_fp': (y == 0) & d['alarm'], 'outside_alarm': (y == 5) & d['alarm'],
                 'fn': target & ~d['alarm'], 'wrong_family': target & d['alarm'] & (d['decision'] != y),
                 'gained': target & d['alarm'] & ~ref['alarm'], 'lost': target & ~d['alarm'] & ref['alarm'],
                 'gained_type': target & (d['decision'] == y) & (ref['decision'] != y),
                 'lost_type': target & (d['decision'] != y) & (ref['decision'] == y)}
        rows = pd.DataFrame({'cohort': cohort, 'case_id': p.index, 'score': d['score'], 'alarm': d['alarm'],
            'predicted_class': [CLASSES[i] if i >= 0 else 'insufficient_evidence' for i in d['decision']],
            'previous_class': [CLASSES[i] if i >= 0 else 'insufficient_evidence' for i in ref['decision']],
            'actual_class': [CLASSES[i] for i in y], 'previous_alarm': ref['alarm']})
        mask = masks[outcome]
        if family != 'all':
            mask &= rows.predicted_class.eq(family).to_numpy()
        frames.append(rows.loc[mask])
    rows = pd.concat(frames).sort_values(['score', 'cohort', 'case_id'], ascending=[False, True, True], kind='stable')
    return {'version': core.VERSION, 'selected_profile': selected, 'model_predicts_family': True,
        'prediction_lock_sha256': report['prediction_lock_sha256'], 'total': len(rows), 'page': page, 'limit': limit,
        'rows': json.loads(rows.iloc[(page - 1) * limit:page * limit].to_json(orient='records', double_precision=15))}


def packet(root, cohort, identity):
    root, out, folder, kind, report = context(root, cohort)
    frozen = read(out / 'freeze.json')
    profile = report['selected_profile'] if kind == 'synb2b' else 'retained_v2'
    name = f'{profile}_11'
    info = frozen['fits'][name]
    saved = pd.read_parquet(folder / 'predictions.parquet')
    if identity not in saved.index:
        raise LookupError('Kayıt V3 testinde bulunamadı.')
    all_x = pd.read_parquet(out / 'matrices' / cohort / 'features.parquet').loc[[identity]]
    x = all_x[info['features']]
    model = pipeline.load(root, info)
    with threadpool_limits(limits=4):
        p = pipeline.v2.probabilities(model, x)[0]
    if not np.allclose(p, saved.loc[identity, [name + '__' + c for c in CLASSES]].to_numpy(float), atol=1e-7, rtol=0):
        raise ValueError('V3 prediction reconstruction differs')
    d = decisions.decode(p[None, :], [kind], info['threshold'])
    predicted = int(d['decision'][0])
    if kind == 'synb2b':
        records, truncated = evidence.syn_records(folder, identity)
        route = {'primary_entity_type': 'invoice', 'primary_entity_id': identity}
    else:
        matches = [r for r in read(folder / 'routes.json') if r['case_id'] == identity]
        if len(matches) != 1:
            raise ValueError('Unique primary route required')
        route = {k: matches[0][k] for k in ['primary_entity_type', 'primary_entity_id']}
        records, truncated = evidence.fin_records(folder, route)
    from joint_finance_v2.service import observations
    result = {'version': core.VERSION, 'packet_id': digest({'model': info['model_sha256'], 'cohort': cohort, 'primary': route}),
        'purpose': 'system2_interpretation_input_without_evaluator_answers', 'system2_used': False,
        'provenance': {'synthetic': True, 'model_sha256': info['model_sha256'], 'prediction_lock_sha256': report['prediction_lock_sha256']},
        'primary_record': route, 'system1': {'selected_profile': profile,
            'predicted_class': CLASSES[predicted] if predicted >= 0 else 'insufficient_evidence',
            'target_score': float(d['score'][0]), 'threshold': info['threshold'], 'target_alarm': bool(d['alarm'][0]),
            'class_scores': {c: float(p[i]) for i, c in enumerate(CLASSES)}},
        'observed_signals': observations(x.iloc[0]),
        'sequence_signals': {c: float(all_x.iloc[0][c]) for c in features.COLUMNS} if kind == 'synb2b' else {},
        'time_policy': 'strictly_prior_event_time_with_same_timestamp_batching' if kind == 'synb2b' else 'existing_retrospective_financial_snapshot',
        'records': records, 'retrieval': {'strategy': 'bounded_operational_links_and_same_vendor_candidates',
            'truncated': truncated, 'complete_required_evidence_verified': False},
        'numeric_explanation': contributions(model, x, info, p, predicted),
        'limits': ['Synthetic producer evaluation; no real-company or legal validation.',
            'Predicted family is a hypothesis, not a confirmed cause.',
            'Bounded retrieved records may not cover all historical sequence inputs.',
            'System2 LLM interpretation and legislative justification are deferred.']}
    evidence.assert_no_answers(result)
    return result


def router(root):
    api = APIRouter(prefix='/api/payables-model-v3')
    def serve(fn, *args):
        try:
            return fn(root, *args)
        except KeyError as exc:
            raise HTTPException(503, 'V3 rapor yapısı doğrulanamadı.') from exc
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (OSError, ValueError, TypeError) as exc:
            raise HTTPException(503, 'V3 raporu veya kanıtları doğrulanamadı.') from exc
    @api.get('/report')
    def report():
        return serve(pipeline.verify)
    @api.get('/cases')
    def cases(source: Literal['synb2b', 'finrca'] = 'synb2b',
              family: Literal['all', 'normal', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside', 'insufficient_evidence'] = 'all',
              outcome: Literal['all', 'alarms', 'tp', 'normal_fp', 'outside_alarm', 'fn', 'wrong_family', 'gained', 'lost', 'gained_type', 'lost_type'] = 'alarms',
              page: int = Query(1, ge=1, le=10000), limit: int = Query(8, ge=1, le=100)):
        return serve(listing, source, family, outcome, page, limit)
    @api.get('/system2-packet/{cohort}/{identity}')
    def handoff(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(packet, cohort, identity)
    return api
