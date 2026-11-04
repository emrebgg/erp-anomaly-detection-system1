"""GET-only access to verified scope results and existing native explanations."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath

from finrca_benchmark.core import read, sha
from . import core, pipeline


@lru_cache(maxsize=2)
def _frame(path, checksum):
    rows = pd.read_parquet(path)
    if sha(path) != checksum:
        raise ValueError('Pilot cases changed while loading')
    return rows


def frame(root):
    root = Path(root).resolve()
    report = pipeline.verify(root)
    publication = read(root / 'docs/benchmarks' / core.VERSION / 'publication.json')
    path = root / 'outputs' / core.VERSION / 'cases.parquet'
    checksum = publication['local_cases_sha256']
    if sha(path) != checksum:
        raise ValueError('Pilot case projection differs from publication')
    rows = _frame(str(path), checksum)
    if len(rows) != report['source_records']:
        raise ValueError('Pilot row count differs')
    return report, rows


def cases(root, source='finrca', cohort='all', family='all', outcome='fn', page=1, limit=10):
    if source not in core.SOURCES or (cohort != 'all' and cohort not in core.COHORTS[source]):
        raise LookupError('Kaynak veya değerlendirme ağı bu pilotta yok.')
    if family not in ['all', *[f['id'] for f in core.FAMILIES]] or outcome not in ['all', 'tp', 'fp', 'fn', 'tn', 'outside']:
        raise ValueError('Geçersiz kontrol veya sonuç filtresi.')
    if page < 1 or not 1 <= limit <= 100:
        raise ValueError('Geçersiz sayfa sınırı.')
    report, rows = frame(root)
    selected = rows.loc[rows.source.eq(source)]
    if cohort != 'all':
        selected = selected.loc[selected.cohort.eq(cohort)]
    alarm = selected.joint_catboost_alarm
    target, normal = selected.scope.eq('target'), selected.scope.eq('normal')
    masks = {'all': target | normal, 'tp': target & alarm, 'fn': target & ~alarm,
        'fp': normal & alarm, 'tn': normal & ~alarm, 'outside': selected.scope.eq('outside')}
    mask = masks[outcome]
    if family != 'all' and outcome != 'outside':
        mask &= selected.family.eq(family) | normal
    selected = selected.loc[mask].sort_values(['joint_catboost_score', 'cohort', 'case_id'], ascending=[False, True, True], kind='stable')
    columns = ['cohort', 'case_id', 'primary_entity_id', 'primary_entity_type', 'y', 'type', 'scope', 'family', 'joint_catboost_score', 'joint_catboost_alarm']
    return {'version': core.VERSION, 'analysis_id': report['analysis_id'],
        'source': source, 'cohort': cohort, 'family': family, 'outcome': outcome,
        'total': len(selected), 'page': page, 'limit': limit,
        'filter_origin': 'publisher_evaluation_labels_not_operational_model_classification',
        'rows': read_records(selected.iloc[(page - 1) * limit:page * limit][columns])}


def read_records(rows):
    import json
    return json.loads(rows.to_json(orient='records', double_precision=15))


def explanation(root, cohort, identity):
    if cohort not in [c for values in core.COHORTS.values() for c in values]:
        raise LookupError('Değerlendirme ağı bu pilotta yok.')
    report, rows = frame(root)
    selected = rows.loc[rows.cohort.eq(cohort) & rows.case_id.eq(identity)]
    if len(selected) != 1:
        raise LookupError('Kayıt bu değerlendirme ağında bulunamadı.')
    row = selected.iloc[0]
    from joint_finance_v2.service import explanation as original_explanation
    packet = original_explanation(root, cohort, identity)
    if packet['score'] != row.joint_catboost_score or packet['actual_y'] != row.y or packet['actual_type'] != row.type:
        raise ValueError('Pilot record and original explanation differ')
    return {'version': core.VERSION, 'analysis_id': report['analysis_id'],
        'evaluation_scope': row.scope, 'evaluation_family': row.family if pd.notna(row.family) else None,
        'family_origin': 'publisher_evaluation_label_only', 'model_predicts_family': False,
        'legislation': [{'id': item['id'], 'status': 'not_evaluated', 'missing_information': item['needed']} for item in core.LEGISLATION],
        'evidence': packet}


def router(root):
    api = APIRouter(prefix='/api/payables-pilot')

    def serve(fn, *args):
        try:
            return fn(root, *args)
        except KeyError as exc:
            raise HTTPException(503, 'Fatura–ödeme raporunun yapısı doğrulanamadı.') from exc
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (ValueError, OSError, TypeError) as exc:
            raise HTTPException(503, 'Fatura–ödeme raporu veya kaynak kanıtları doğrulanamadı.') from exc

    @api.get('/catalog')
    def catalog():
        return core.catalog()

    @api.get('/report')
    def report():
        return serve(pipeline.verify)

    @api.get('/cases')
    def listing(source: Literal['synb2b', 'finrca'] = 'finrca',
                cohort: str = Query('all', max_length=40),
                family: Literal['all', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching'] = 'all',
                outcome: Literal['all', 'tp', 'fp', 'fn', 'tn', 'outside'] = 'fn',
                page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        return serve(cases, source, cohort, family, outcome, page, limit)

    @api.get('/explanation/{cohort}/{identity}')
    def reason(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(explanation, cohort, identity)

    return api
