"""Inspect the separately frozen V2 candidate. No training or production promotion."""
import json
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from catboost import Pool
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath
from scipy.special import expit
from invoice_benchmark.features import RAW_FIELDS
from invoice_benchmark.pair_features_v2 import build_pair_features, PAIR_COLUMNS

from joint_finance.service import observations as previous_observations, source_records
from . import core, pipeline


def observations(row):
    facts = previous_observations(row)
    if row.get('context_observed') != 1:
        return facts + ['Fatura anındaki banka ve ayrıntılı işlem geçmişi bu kaynakta doğrulanmadı; ek bağlam bilinmiyor.']
    if row.get('context__supplier_bank_changed') == 1:
        facts.append('Satıcının bu kayıttaki hesabı daha önce gözlenen hesabından farklı; meşru hesap değişimi ayrıca kontrol edilmeli.')
    if row.get('context__pair_same_context_7d_count', 0) > 0:
        facts.append(f"Son 7 günde aynı alıcı–satıcı, banka ve vadede yakın tutarlı {int(row['context__pair_same_context_7d_count'])} geçmiş kayıt var.")
    if row.get('context__bank_prior_supplier_count', 0) > 1:
        facts.append(f"Bu banka hesabı daha önce {int(row['context__bank_prior_supplier_count'])} farklı satıcıda gözlendi.")
    return facts


def related_history(raw, identity, frozen_features):
    """Reproduce pair evidence from the same operational inputs, never evaluation labels."""
    inputs = raw.loc[:, ['transaction_id', *RAW_FIELDS]].copy()
    row = inputs.loc[inputs.transaction_id.eq(identity)]
    if len(row) != 1:
        raise ValueError('V2 primary transaction not unique')
    current = row.iloc[0]
    expected = np.asarray([frozen_features['context__' + c] for c in PAIR_COLUMNS], float)
    if any(pd.isna(v) or v == '' for v in [current.buyer_id, current.supplier_id]):
        if not np.all(expected == 0):
            raise ValueError('V2 missing entity has unexpected pair context')
        return []
    pair = inputs.loc[inputs.buyer_id.eq(current.buyer_id) & inputs.supplier_id.eq(current.supplier_id)
                      & inputs.timestamp.le(current.timestamp)]
    values, trace = build_pair_features(pair)
    if not np.allclose(values.loc[identity, PAIR_COLUMNS].to_numpy(float), expected, rtol=1e-10, atol=1e-10):
        raise ValueError('V2 pair evidence differs from frozen input')
    references = {}
    for field, label in [('nearest_reference_id', 'Son 7 gündeki en yakın tutar'),
                         ('same_context_reference_id', 'Aynı banka ve vadedeki karşılaştırma')]:
        reference = trace.loc[identity, field]
        if pd.notna(reference):
            references.setdefault(reference, []).append(label)
    evidence = []
    for reference, reasons in references.items():
        matched = inputs.loc[inputs.transaction_id.eq(reference)]
        if len(matched) != 1 or float(matched.iloc[0].timestamp) >= float(current.timestamp):
            raise ValueError('V2 evidence must be a unique strictly earlier transaction')
        evidence.append({'reasons': reasons, 'record': json.loads(matched.to_json(orient='records'))[0]})
    return evidence


def context(root, cohort):
    allowed = [f'{kind}_{seed}' for kind, seeds in [('synb2b', core.SOURCE_TEST), ('finrca', core.FIN_TEST)] for seed in seeds]
    if cohort not in allowed:
        raise LookupError('Bu grup V2 testinde bulunmuyor.')
    report = pipeline.verify(root)
    folder = Path(root) / 'outputs' / core.VERSION / 'worlds' / cohort
    saved = pipeline.read(folder / 'predictions.json')
    for name, item in report['models'].items():
        if saved['models'][name]['model_sha256'] != item['model_sha256'] or saved['models'][name]['threshold'] != item['threshold']:
            raise ValueError('V2 case model/threshold differs')
    rows = pd.DataFrame([{**{key: r[key] for key in ['case_id', 'primary_entity_id', 'primary_entity_type']},
        **r['predictions'][core.CANDIDATE], 'previous_alarm': r['predictions']['v1_joint_catboost']['alarm']}
        for r in saved['rows']]).set_index('case_id')
    rows = rows.join(pipeline.targets(folder, rows.index))
    y, alarm = rows.y.eq(1), rows.alarm.eq(True)
    rows['outcome'] = np.select([alarm & y, alarm & ~y, ~alarm & y], ['tp', 'fp', 'fn'], default='tn')
    return report, folder, rows


def cases(root, cohort, outcome='new_tp', page=1, limit=10):
    report, _, rows = context(root, cohort)
    if outcome not in ['all', 'tp', 'fp', 'fn', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('V2 case filter differs')
    masks = {'all': pd.Series(True, index=rows.index), 'tp': rows.outcome.eq('tp'),
        'fp': rows.outcome.eq('fp'), 'fn': rows.outcome.eq('fn'),
        'new_tp': rows.outcome.eq('tp') & ~rows.previous_alarm,
        'lost_tp': rows.outcome.eq('fn') & rows.previous_alarm,
        'new_fp': rows.outcome.eq('fp') & ~rows.previous_alarm,
        'removed_fp': rows.outcome.eq('tn') & rows.previous_alarm}
    selected = rows.loc[masks[outcome]].sort_values('score', ascending=False, kind='stable')
    info = report['models'][core.CANDIDATE]
    return {'version': core.VERSION, 'model_sha256': info['model_sha256'], 'threshold': info['threshold'],
        'cohort': cohort, 'filter': outcome, 'total': len(selected), 'page': page, 'limit': limit,
        'rows': json.loads(selected.reset_index().iloc[(page-1)*limit:page*limit].to_json(orient='records', double_precision=15))}


def explanation(root, cohort, identity):
    report, folder, rows = context(root, cohort)
    if identity not in rows.index:
        raise LookupError('Kayıt bu grupta bulunmuyor.')
    out = Path(root) / 'outputs' / core.VERSION
    info = report['models'][core.CANDIDATE]
    model = pipeline.load_model(out, info)
    if list(model.feature_names_) != report['features'] or model.tree_count_ != 1000:
        raise ValueError('V2 classifier identity differs')
    x = pd.read_parquet(folder / 'features.parquet').loc[[identity], report['features']]
    shap = np.asarray(model.get_feature_importance(Pool(x), type='ShapValues', thread_count=4))[0]
    margin = float(model.predict(x, prediction_type='RawFormulaVal', thread_count=4)[0])
    score = float(model.predict_proba(x, thread_count=4)[0, 1])
    error = abs(shap[:-1].sum() + shap[-1] - margin)
    if len(shap) != 233 or not np.isfinite(shap).all() or error > 1e-7 or abs(expit(margin)-score) > 1e-7 or abs(score-rows.loc[identity, 'score']) > 1e-7:
        raise ValueError('V2 native attribution does not reconstruct saved prediction')
    raw = source_records(folder, rows.loc[identity])
    related = []
    if cohort.startswith('synb2b_'):
        operational = pd.read_parquet(folder / 'operational.parquet')
        raw = json.loads(operational.loc[operational.transaction_id.eq(identity)].to_json(orient='records'))
        related = related_history(operational, identity, x.iloc[0])
    return {'version': core.VERSION, 'cohort': cohort, 'case_id': identity,
        'model_sha256': info['model_sha256'], 'threshold': info['threshold'], 'score': score,
        'actual_y': int(rows.loc[identity, 'y']), 'actual_type': str(rows.loc[identity, 'type']),
        'expected_margin': float(shap[-1]), 'raw_margin': margin, 'additivity_error': float(error),
        'features': [{'feature': name, 'value': float(x[name].iloc[0]) if pd.notna(x[name].iloc[0]) else None,
                      'contribution': float(shap[i])} for i, name in enumerate(report['features'])],
        'observations': observations(x.iloc[0]), 'source_records': raw, 'related_history': related,
        'scope': '232 native TreeSHAP contributions. Labels separate from observations. No LLM, causal or legal proof.'}


def router(root):
    api = APIRouter(prefix='/joint-finance-v2')

    def serve(fn, *args):
        try:
            return fn(root, *args)
        except KeyError as exc:
            raise HTTPException(503, 'V2 sonuç yapısı bütünlük kontrolünden geçmedi.') from exc
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (ValueError, OSError) as exc:
            raise HTTPException(503, 'V2 sonuç dosyaları eksik veya bütünlük kontrolü başarısız.') from exc

    @api.get('')
    def report():
        return serve(pipeline.verify)

    @api.get('/cases')
    def listing(cohort: str = Query(f'synb2b_{core.SOURCE_TEST[0]}', max_length=40),
                outcome: Literal['all', 'tp', 'fp', 'fn', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp'] = 'new_tp',
                page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        return serve(cases, cohort, outcome, page, limit)

    @api.get('/explanation/{cohort}/{identity}')
    def reason(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(explanation, cohort, identity)

    return api
