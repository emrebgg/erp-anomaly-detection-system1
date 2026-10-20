"""Read-only frozen model inspection plus stateless invoice inference; no fit."""
import json
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, Pool
from fastapi import APIRouter, HTTPException, Path as ApiPath, Query
from scipy.special import expit

from portable_invoices import schema, features as history
from portable_invoices.schema import ScoreRequest
from . import core, pipeline


def load(root):
    report = pipeline.verify(root)
    _, out = pipeline.paths(root)
    frozen = pipeline.read(out / 'freeze.json')
    info = frozen['models'][core.CANDIDATE]
    model = pipeline.load_model(out, info)
    if not isinstance(model, CatBoostClassifier) or list(model.feature_names_) != report['features'] or model.tree_count_ != 1000:
        raise ValueError('Joint candidate identity/feature registry differs')
    return out, report, info, model


def context(root, cohort):
    allowed = [f'synb2b_{s}' for s in core.SOURCE_TEST] + [f'finrca_{s}' for s in core.FIN_TEST]
    if cohort not in allowed:
        raise LookupError('Bu kaynak ortak finans deneyinde bulunmuyor.')
    report = pipeline.verify(root); _, out = pipeline.paths(root)
    folder = out / 'worlds' / cohort
    pipeline.verify_world(root, folder, 'test')
    prediction = pipeline.read(folder / 'predictions.json')
    info = report['models'][core.CANDIDATE]
    if prediction['models'][core.CANDIDATE]['model_sha256'] != info['model_sha256'] or prediction['models'][core.CANDIDATE]['threshold'] != info['threshold']:
        raise ValueError('Joint cohort classifier/threshold differs')
    rows = prediction['rows']
    values = pd.DataFrame([{**{k: r[k] for k in ['case_id', 'primary_entity_id', 'primary_entity_type']},
        **r['predictions'][core.CANDIDATE], 'baseline_alarm': r['predictions']['joint_hgb']['alarm'],
        'invoice_only_alarm': r['predictions']['invoice_only_reference']['alarm']} for r in rows]).set_index('case_id')
    truth = pipeline.targets(folder, values.index)
    values = values.join(truth)
    y, alarm, scored = values.y.eq(1), values.alarm.eq(True), values.score.notna()
    values['outcome'] = np.select([~scored, alarm & y, alarm & ~y, ~alarm & y], ['abstained', 'tp', 'fp', 'fn'], default='tn')
    return report, folder, values


def cases(root, cohort, outcome='flagged', page=1, limit=10, label='all'):
    report, _, values = context(root, cohort)
    if outcome not in ['all', 'flagged', 'fp', 'fn', 'new_tp', 'new_fp'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Geçersiz ortak finans filtresi.')
    mask = pd.Series(True, index=values.index)
    if outcome == 'flagged': mask = values.alarm.eq(True)
    elif outcome in ['fp', 'fn']: mask = values.outcome.eq(outcome)
    elif outcome in ['new_tp', 'new_fp']:
        # Reference abstention is explicit and treated as not detected, never normal.
        mask = values.outcome.eq('tp' if outcome == 'new_tp' else 'fp') & ~values.invoice_only_alarm.eq(True)
    if label != 'all':
        normalized = values['type'].replace('', 'NO_FAILURE')
        if label not in set(normalized):
            raise LookupError('Bu kaynakta seçilen yayıncı etiketi yok.')
        mask &= normalized.eq(label)
    selected = values.loc[mask].reset_index().sort_values(['score', 'case_id'], ascending=[False, True], na_position='last', kind='stable')
    columns = ['case_id', 'primary_entity_id', 'primary_entity_type', 'score', 'alarm', 'y', 'type', 'outcome', 'baseline_alarm', 'invoice_only_alarm']
    info = report['models'][core.CANDIDATE]
    return {'version': core.VERSION, 'candidate': core.CANDIDATE, 'cohort': cohort, 'filter': outcome, 'page': page,
        'limit': limit, 'label': label, 'total': len(selected), 'model_sha256': info['model_sha256'], 'threshold': info['threshold'],
        'rows': json.loads(selected.iloc[(page-1)*limit:page*limit][columns].to_json(orient='records', double_precision=15))}


def observations(row):
    """Observed conditions only. No labels, failure taxonomy or model-score input."""
    if row.get('relations_observed', 0) != 1:
        return ['Bu kaynakta sipariş, ödeme ve banka tabloları gözlenmiyor; bu ilişkiler hakkında bulgu üretilmedi.']
    facts = []
    mismatch = {'invoice_po_vendor_match': 'Faturanın satıcısı ile bağlı siparişin satıcısı farklı.',
        'invoice_po_quantities_all_equal': 'Bağlanan fatura ve sipariş kalemlerinde miktarlar aynı değil.',
        'allocations_all_invoices_found': 'Ödeme dağıtımlarının en az birinde bağlı fatura bulunamadı.',
        'payment_bank_token_match': 'Ödemedeki hedef hesap ile eşleşen banka kaydındaki karşı taraf tokenı farklı.',
        'gl_period_all_match_payment_month': 'Bağlı muhasebe dönemlerinden en az biri ödeme ayıyla uyuşmuyor.',
        'vendor_current_token_match': 'Ödeme hedefi satıcının son hesap bilgisiyle farklı; tarihsel değişiklik ayrıca incelenmeli.'}
    for key, text in mismatch.items():
        if row.get('relation__' + key) == 0:
            facts.append(text)
    for key, label in [('invoice_po_total_abs_diff', 'Fatura–sipariş toplam farkı'),
                       ('payment_allocated_abs_diff', 'Ödeme–dağıtım toplam farkı'),
                       ('invoice_paid_abs_diff', 'Fatura–tamamlanmış ödeme toplam farkı'),
                       ('payment_bank_abs_diff', 'Ödeme–banka tutar farkı'), ('gl_balance_abs_diff', 'Muhasebe borç–alacak farkı')]:
        if key == 'invoice_paid_abs_diff' and not row.get('relation__scope_payment_count', 0) > 0:
            continue
        value = row.get('relation__' + key)
        if value is not None and np.isfinite(value) and value > 0:
            facts.append(f'{label}: {float(value):.6g}. Birim, kur, tolerans, bölünmüş ödeme ve ücret bağlamı ayrıca değerlendirilir.')
    if row.get('relation__duplicate_exact_reference_count', 0) > 0:
        facts.append('Aynı satıcı için normalize edilmiş fatura numarası aynı olan başka aktif kayıt var.')
    if row.get('relation__missing_bank_transaction') == 1 and row.get('relation__scope_payment_count', 0) > 0:
        facts.append('Bu kapsamda eşleşen banka kaydı bulunamadı; bekleyen tahsilat veya aktarım süresi tek başına ihlal değildir.')
    return facts or ['İlişkisel değerler modelde değerlendirildi; bu kısa gösterge listesinde doğrudan bir fark seçilmedi.']


def source_records(folder, row):
    """Input-only primary record and linked PO excerpt, never label annotations."""
    kind, identity = row.primary_entity_type, row.primary_entity_id
    if folder.name.startswith('synb2b_'):
        frame = pd.read_parquet(folder / 'events.parquet')
        return json.loads(frame.loc[frame.record_id.eq(identity)].to_json(orient='records'))
    spec = {
        'invoice': ('invoices', 'invoice_id', ['invoice_id', 'invoice_number', 'po_id', 'invoice_total', 'currency', 'invoice_date', 'due_date', 'status']),
        'payment': ('payments', 'payment_id', ['payment_id', 'vendor_id', 'payment_amount', 'payment_currency', 'payment_date', 'payment_status', 'settlement_status', 'reference_number']),
        'bank_transaction': ('bank_transactions', 'bank_transaction_id', ['bank_transaction_id', 'amount', 'currency', 'direction', 'transaction_date', 'posted_date', 'payment_reference', 'status']),
        'gl_journal': ('gl_entries', 'journal_id', ['journal_id', 'journal_line_id', 'source_transaction_id', 'debit', 'credit', 'currency', 'posting_date', 'accounting_period']),
    }
    if kind not in spec: return []
    table, key, names = spec[kind]
    raw = pd.read_csv(folder / 'full' / (table + '.csv'), usecols=names, dtype=str, keep_default_na=False)
    records = raw.loc[raw[key].eq(identity), names].head(20).to_dict(orient='records')
    if kind == 'invoice' and records and records[0]['po_id']:
        fields = ['po_id', 'vendor_id', 'po_total', 'currency', 'po_date', 'status']
        orders = pd.read_csv(folder / 'full/purchase_orders.csv', usecols=fields, dtype=str, keep_default_na=False)
        records.extend(orders.loc[orders.po_id.eq(records[0]['po_id']), fields].head(1).to_dict(orient='records'))
    return records


def explanation(root, cohort, identity):
    report, folder, values = context(root, cohort)
    if identity not in values.index:
        raise LookupError('Vaka bu kaynakta bulunamadı.')
    row = values.loc[identity]
    out, _, info, model = load(root)
    x = pd.read_parquet(folder / 'features.parquet').loc[[identity], report['features']]
    contributions = np.asarray(model.get_feature_importance(Pool(x), type='ShapValues', thread_count=4), float)[0]
    margin = float(model.predict(x, prediction_type='RawFormulaVal', thread_count=4)[0])
    score = float(model.predict_proba(x, thread_count=4)[0, 1])
    error = abs(float(contributions[:-1].sum() + contributions[-1]) - margin)
    if len(contributions) != 160 or not np.isfinite(contributions).all() or error > 1e-7 or abs(expit(margin) - score) > 1e-7 or abs(score - row.score) > 1e-7:
        raise ValueError('Joint attribution does not reconstruct frozen prediction')
    plan = pipeline.read(out / 'plan.json')
    definitions = {'relation__' + f['name']: f for f in plan['relational_feature_definitions']}
    attribution = []
    for i, name in enumerate(report['features']):
        definition = definitions.get(name, {})
        value = float(x[name].iloc[0])
        attribution.append({'feature': name, 'input_value': value if np.isfinite(value) else None,
            'contribution': float(contributions[i]), 'definition': definition.get('definition', 'Past-only invoice history' if name.startswith('history__') else 'Whether relational tables were observed'),
            'feature_type': definition.get('feature_type', 'numeric'),
            'source_tables': definition.get('source_tables', 'invoice history' if name.startswith('history__') else 'input contract')})
    return {'version': core.VERSION, 'candidate': core.CANDIDATE, 'cohort': cohort, 'case_id': identity,
        'model_sha256': info['model_sha256'], 'threshold': info['threshold'], 'score': score, 'alarm': bool(score >= info['threshold']),
        'actual_y': int(row.y), 'actual_type': str(row['type']), 'primary_entity_type': row.primary_entity_type,
        'primary_entity_id': row.primary_entity_id, 'expected_margin': float(contributions[-1]), 'raw_margin': margin,
        'additivity_error': error, 'features': attribution, 'observations': observations(x.iloc[0]), 'source_records': source_records(folder, row),
        'scope': '159 native binary TreeSHAP contributions, exact same globally frozen CatBoost. Observed relations and model associations, not causal or legal proof. No LLM.'}


def score_invoices(root, request):
    _, report, info, model = load(root)
    canonical = schema.frame(request.events)
    past = history.build(canonical).rename(columns=lambda c: 'history__' + c)
    x = past.reindex(columns=report['features']); x['relations_observed'] = 0.
    scores = model.predict_proba(x, thread_count=4)[:, 1]
    if not np.isfinite(scores).all(): raise ValueError('Joint invoice scores are not finite')
    return {'version': core.VERSION, 'candidate': core.CANDIDATE, 'model_sha256': info['model_sha256'],
        'threshold': info['threshold'], 'refitted': False, 'relations_observed': False,
        'scope': 'Stateless positive invoice history only; no missing PO/payment/bank claims. Include prior history in the request. No persistence. Score is not calibrated fraud probability.',
        'rows': [{'record_id': identity, 'score': float(s), 'alarm': bool(s >= info['threshold'])} for identity, s in zip(x.index, scores)]}


def router(root):
    api = APIRouter(prefix='/joint-finance')
    def serve(fn, *args):
        try: return fn(root, *args)
        except LookupError as exc: raise HTTPException(404, str(exc)) from exc
        except (OSError, ValueError, TypeError) as exc:
            raise HTTPException(503, 'Ortak finans modelinin kayıtları doğrulanamadı: ' + str(exc)) from exc

    @api.get('')
    def report(): return serve(pipeline.verify)

    @api.get('/cases')
    def queue(cohort: str = Query('finrca_2026102081', max_length=40),
              outcome: Literal['all', 'flagged', 'fp', 'fn', 'new_tp', 'new_fp'] = 'flagged',
              page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100), label: str = Query('all', max_length=80)):
        return serve(cases, cohort, outcome, page, limit, label)

    @api.get('/explanation/{cohort}/{identity}')
    def reason(cohort: str = ApiPath(..., max_length=40), identity: str = ApiPath(..., max_length=120)):
        return serve(explanation, cohort, identity)

    @api.post('/score-invoices')
    def score(payload: ScoreRequest): return serve(score_invoices, payload)
    return api
