"""Ledger scan: liberal candidate search, then the procurement engine confirms each candidate.

Candidate rules mirror the engine's controls so that a whole hospital-year can be
searched quickly; the engine, run on the candidate's own records, decides the final
status and attaches its dated legal references. A candidate the engine does not
confirm is reported as unconfirmed, never as an alert.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import date
from decimal import Decimal
import json
from pathlib import Path

import numpy as np

from payables_system2.protocol import digest
from .legal_supplement import SupplementedCorpus
from procurement_legal.engine import SPLIT_WINDOW_DAYS, analyze
from procurement_legal.schemas import Context, ReviewRequest
from procurement_legal.sources import applicability, catalog

from . import VERSION
from .duplicates import FEATURES, candidate_pairs, features, norm, numbers_related, numbers_related_v3

MODEL_DIR = Path(__file__).parent / 'model'
TYPES = {
    'duplicate_invoice': 'Mükerrer fatura kaydı',
    'overpayment': 'Fatura tutarını aşan ödeme',
    'payment_before_acceptance': 'Kabulden önce kesin ödeme',
    'split_purchase': 'Aynı ihtiyacın 22/d alımlarına bölünmesi',
    'limit_22d': '22/d parasal limitini aşan alım',
    'missing_documents': '22/d dosyasında onay veya fiyat araştırması belgesi eksik',
    'research_before_approval': 'Piyasa fiyat araştırması onay belgesinden önce tarihli',
}
# Reviewed for this derived finding only; the engine's invoice_repeat text assumes
# an identical document number and is not reused here.
NEAR_DUPLICATE_CONNECTION = ('Fatura tarihi, seri-sıra numarası ve taraf kimlikleri aynı belgeyi ayırt etmeye yarar. '
                             'Bu iki kaydın numaraları birebir aynı değildir; yazım benzerliği, tutar ve tarih yakınlığı '
                             'bir modelin olasılık tahminidir. Aynı belgenin iki kez aktarılıp aktarılmadığı asıl fatura veya '
                             'e-fatura kimliğiyle incelenir; bu hüküm tek başına tekrar ödeme yasağı olarak yorumlanmaz.')
CROSS_YEAR_CONNECTION = ('Fatura tarihi, seri-sıra numarası ve taraf kimlikleri aynı belgeyi ayırt etmeye yarar. '
                         'Bu iki kaydın numaraları birebir aynıdır ama tarihleri farklı takvim yıllarındadır; sıra '
                         'numarası yıl başında yeniden başlayabildiğinden aynı numara tek başına aynı belge demek değildir. '
                         'Aynı belgenin iki kez aktarılıp aktarılmadığı asıl fatura veya e-fatura kimliğiyle incelenir; '
                         'bu hüküm tek başına tekrar ödeme yasağı olarak yorumlanmaz.')
CONTROL = {'overpayment': 'payment_repeat', 'payment_before_acceptance': 'acceptance_before_payment',
           'split_purchase': 'split_purchase', 'limit_22d': 'direct_22d_limit', 'duplicate_invoice': 'invoice_repeat',
           'missing_documents': 'direct_documents', 'research_before_approval': 'approval_research_sequence'}


ORDER_KINDS = ('split_purchase', 'limit_22d', 'missing_documents', 'research_before_approval')


class Matcher:
    """Frozen near-duplicate model and its out-of-fold threshold."""

    def __init__(self, directory=MODEL_DIR):
        import lightgbm as lgb
        state = json.loads((Path(directory) / 'state.json').read_text(encoding='utf-8'))
        if state['features'] != FEATURES:
            raise ValueError('erp_matcher_feature_mismatch')
        self.state = state
        self.threshold = state['threshold']
        # Number-relation gate on model matches: False = v1 (none), 2 = v2 (numbers_related, default),
        # 3 = v3 (numbers_related_v3). v3 missed most of its pre-registered criteria
        # (docs/benchmarks/matcher_v3/protocol.md), so the default stays v2.
        self.gate = 2
        # Same number + same amount across a calendar-year end is an exact duplicate too
        # (docs/benchmarks/cross_year_v1/protocol.md); False reproduces the old same-year-only rule.
        self.cross_year = True
        self.booster = lgb.Booster(model_file=str(Path(directory) / 'dup_lgbm.txt'))

    def score(self, matrix):
        if not len(matrix):
            return np.zeros(0)
        return self.booster.predict(matrix)


def _gate(gate, x, y, index):
    if not gate:
        return True
    if gate == 2:
        return numbers_related(x['invoice_no'], y['invoice_no'])
    return numbers_related_v3(x['invoice_no'], y['invoice_no'], lambda: index.dense(x, y))


def _index(ledger):
    tables = {t: {r['id']: r for r in ledger[t]} for t in ('orders', 'invoices', 'receipts', 'payments')}
    receipts, payments = defaultdict(list), defaultdict(list)
    for r in ledger['receipts']:
        receipts[r['order_id']].append(r)
    for p in ledger['payments']:
        payments[p['invoice_id']].append(p)
    return tables, receipts, payments


SUBCASE_LIMIT = 200  # ReviewRequest table cap


class SubcaseLimit(ValueError):
    pass


def subcase(ledger, invoice_ids=(), order_ids=(), index=None, kind=None, payment_id=None):
    """The candidate's own records plus only the links its control reads.

    Receipts enter only for the acceptance check, and only those dated up to the
    payment (the engine reads no later ones); split and limit checks read orders
    alone. This keeps large framework orders under the engine's table cap.
    """
    tables, receipts, payments = index or _index(ledger)
    invoices = [tables['invoices'][i] for i in dict.fromkeys(invoice_ids)]
    orders = list(dict.fromkeys([*order_ids, *(i['order_id'] for i in invoices if i.get('order_id') in tables['orders'])]))
    paid = [p for i in invoices for p in payments[i['id']]]
    accepted = []
    if kind in (None, 'payment_before_acceptance'):
        until = tables['payments'][payment_id]['date'] if payment_id in tables['payments'] else None
        accepted = [r for o in orders for r in receipts[o] if until is None or r['date'] <= until]
    if kind in ORDER_KINDS:
        paid = []
    body = {'context': ledger['context'], 'orders': [tables['orders'][o] for o in orders], 'invoices': invoices,
            'receipts': accepted, 'payments': paid,
            'receipts_complete': bool(ledger.get('receipts_complete')),
            'payments_complete': bool(ledger.get('payments_complete')), 'provider': 'template'}
    if any(len(body[t]) > SUBCASE_LIMIT for t in ('orders', 'invoices', 'receipts', 'payments')):
        raise SubcaseLimit('subcase_limit')
    return ReviewRequest.model_validate(deepcopy(body))


def _ref(result, table, record_id, default=None):
    return next((e['id'] for e in result['evidence'] if e['table'] == table and e['record']['id'] == record_id), default)


def _exact_kind(same_no, x, y, cross_year):
    if not same_no:
        return None
    if x['date'][:4] == y['date'][:4]:
        return 'exact_number'
    if cross_year and abs(float(x['amount']) - float(y['amount'])) <= 0.01:
        return 'exact_number_cross_year'
    return None


def near_duplicate_result(result, x, y, probability, corpus, cross_year=False):
    """Add one review finding for a near-duplicate pair to an engine result.

    The engine has no control for differently spelled numbers and forbids model
    promotion, so this finding is a model candidate, not an engine finding. It keeps
    the control key ``invoice_repeat`` only so V3 routes it to the invoice-identity
    operation; its connection text is its own (the engine's text assumes an
    identical number) and the same institution/date applicability gate decides
    whether the provision may be shown. The derived result gets its own identity
    and method; the engine result it extends is kept by hash.
    """
    result = deepcopy(result)
    sources = {c['id']: c for c in catalog(corpus)}
    refs = [_ref(result, 'invoices', x['id']), _ref(result, 'invoices', y['id'])]
    paid = [e for e in result['evidence'] if e['table'] == 'payments' and e['record']['status'] == 'completed'
            and e['record']['invoice_id'] in (x['id'], y['id'])]
    facts = []

    def fact(label, value, links):
        facts.append({'id': f'D{len(facts) + 1}', 'label': label, 'value': value, 'evidence_ids': list(links)})
        return facts[-1]['id']

    gap = abs(date.fromisoformat(x['date']).toordinal() - date.fromisoformat(y['date']).toordinal())
    ids = [fact('İki kaydın fatura belge numaraları', f"{x['invoice_no']} / {y['invoice_no']}", refs),
           fact('Belge numaralarının sadeleştirilmiş biçimi', f"{norm(x['invoice_no'])} / {norm(y['invoice_no'])}", refs),
           fact('Kayıtların tutarları', f"{x['amount']} / {y['amount']} {x['currency']}", refs),
           fact('Fatura tarihleri arasındaki gün', str(gap), refs)]
    order_ref = _ref(result, 'orders', x.get('order_id')) if x.get('order_id') else None
    if x.get('order_id') and x.get('order_id') == y.get('order_id'):
        ids.append(fact('Ortak sipariş kaydı', x['order_id'], [*refs, *([order_ref] if order_ref else [])]))
    if paid:
        total = sum((Decimal(e['record']['amount']) for e in paid), Decimal(0))
        ids.append(fact('İki kayda yapılan tamamlanmış ödemelerin toplamı', f'{total:.2f} {x["currency"]}', [*refs, *(e['id'] for e in paid)]))
    context = Context.model_validate(result['context'])
    dates = [date.fromisoformat(x['date']), date.fromisoformat(y['date'])]
    identical = x['invoice_no'].casefold() == y['invoice_no'].casefold()
    if cross_year:
        title, origin, kind = 'Yıl sonunu aşan aynı numaralı, aynı tutarlı fatura', 'rule_candidate', 'cross_year_exact'
        observation = ('Aynı tedarikçinin iki fatura kaydı birebir aynı belge numarasını ve aynı tutarı taşıyor; tarihleri '
                       'farklı takvim yıllarında olduğu için kural motorunun yıl bazlı tekrar kontrolüne girmiyor.')
        connection, alternatives = CROSS_YEAR_CONNECTION, [
            'Sıra numarası yeni yılda yeniden başlamış olabilir; aynı numara yeni yılın ayrı faturası olabilir.',
            'Tekrarlayan aynı tutarlı bir hizmetin iki dönemine ait iki gerçek belge olabilir.']
    else:
        title, origin, kind = 'Benzer numaralı olası mükerrer fatura', 'model_candidate', 'near_duplicate_gbdt'
        observation = ('Aynı tedarikçinin iki fatura kaydı birebir aynı belge numarasını taşıyor ama farklı takvim '
                       'yıllarında ve farklı tutarlı; ' if identical else
                       'Aynı tedarikçinin iki fatura kaydının belge numaraları birebir aynı değil ama benzer yazılmış; ') + \
            'numara benzerliği, tutar ve tarih yakınlığı birlikte değerlendirildiğinde eşleştirme modeli aynı belgenin iki kez kaydedilmiş olabileceğini yüksek olasılıkla tahmin ediyor.'
        connection = CROSS_YEAR_CONNECTION if identical else NEAR_DUPLICATE_CONNECTION
        alternatives = ['Ayrı teslimlere ait iki gerçek belge olabilir; numara benzerliği tek başına tekrar kanıtı değildir.']
    finding = {'id': 'D1', 'control': 'invoice_repeat', 'title': title,
               'status': 'review_candidate',
               'observation': observation,
               'fact_ids': ids,
               'legal_references': [{'source_id': 'TR-213-230', 'connection': connection,
                                     'applicability': applicability(sources['TR-213-230'], context, dates, corpus)}],
               'missing_information': ['Asıl fatura/e-fatura kimliği (ETTN) ve ERP aktarım günlüğü',
                                       'İki kayda yapılan ödemelerin iade veya mahsup durumu'],
               'alternative_explanations': alternatives,
               'legal_verdict': 'not_determined', 'origin': origin,
               'model': {'kind': kind, 'probability': None if cross_year else round(float(probability), 4)}}
    result['facts'].extend(facts)
    result['findings'].append(finding)
    result['method'] = {**result['method'], 'derived_findings': [{'id': 'D1', 'kind': kind,
                                                                  'engine_control': False, 'promoted_by_engine': False}]}
    result['derived_from_analysis_sha256'] = result['analysis_sha256']
    result['analysis_sha256'] = digest({'base': result['analysis_sha256'], 'derived': finding, 'facts': facts, 'version': VERSION})
    return result, 'D1'


def _pick(result, control, refs=None):
    for f in result['findings']:
        if f['control'] != control or f['status'] != 'review_candidate':
            continue
        if refs is None:
            return f
        linked = {e for fact in result['facts'] if fact['id'] in f['fact_ids'] for e in fact['evidence_ids']}
        if refs <= linked:
            return f
    return None


def _split_windows(ledger):
    groups = defaultdict(list)
    for o in ledger['orders']:
        if o.get('status', 'active') == 'active' and o.get('method') == 'direct_22d' and o.get('need_id'):
            groups[(o['buyer_id'], o['need_id'], o['currency'])].append(o)
    windows = []
    for rows in groups.values():
        rows = sorted(rows, key=lambda r: (r['date'], r['id']))
        last = set()
        for start, first in enumerate(rows):
            d0 = date.fromisoformat(first['date'])
            window = [r for r in rows[start:] if (date.fromisoformat(r['date']) - d0).days <= SPLIT_WINDOW_DAYS]
            ids = {r['id'] for r in window}
            if len(window) >= 2 and not ids <= last:
                last = ids
                windows.append([r['id'] for r in window])
    return windows


def candidates(ledger, matcher, corpus):
    """Liberal ledger-wide search; every candidate carries its records and a risk amount."""
    out = []
    tables, receipts, payments = _index(ledger)
    pairs, index = candidate_pairs(ledger)
    matrix = np.array([features(x, y, index) for x, y in pairs], dtype=np.float64).reshape(-1, len(FEATURES))
    scores = matcher.score(matrix)
    # One keyed document has one twin: a model match is kept only if neither
    # record already has a stronger match (exact-number groups always stay).
    cross = getattr(matcher, 'cross_year', False)
    kinds = [_exact_kind(matrix[k][0] == 1.0, x, y, cross) for k, (x, y) in enumerate(pairs)]
    exact_pair = [kind is not None for kind in kinds]
    order = sorted(range(len(pairs)), key=lambda k: (-float(exact_pair[k]), -float(scores[k]), k))
    used, keep = set(), set()
    for k in order:
        x, y = pairs[k]
        if exact_pair[k]:
            keep.add(k)
            used.update((x['id'], y['id']))
        elif (scores[k] >= matcher.threshold and x['id'] not in used and y['id'] not in used
              and _gate(getattr(matcher, 'gate', False), x, y, index)):
            keep.add(k)
            used.update((x['id'], y['id']))
    for k in sorted(keep):
        (x, y), p, row = pairs[k], scores[k], matrix[k]
        exact = exact_pair[k]
        if exact or p >= matcher.threshold:
            later = max((x, y), key=lambda r: (r['date'], r['id']))
            out.append({'type': 'duplicate_invoice', 'invoices': [x['id'], y['id']], 'orders': [], 'payment': None,
                        'unit': '|'.join(sorted((x['id'], y['id']))), 'probability': round(float(p), 4),
                        'method': kinds[k] if exact else 'near_duplicate_model',
                        'risk_amount': float(later['amount']), 'currency': later['currency'], 'date': later['date'], 'supplier_id': x['supplier_id']})
    for invoice in ledger['invoices']:
        if invoice.get('status', 'issued') != 'issued':
            continue
        rows = payments[invoice['id']]
        if any(p['status'] == 'reversed' for p in rows):
            continue
        done = [p for p in rows if p['status'] == 'completed']
        total = sum(float(p['amount']) for p in done)
        if done and total > float(invoice['amount']) + 1e-9:
            out.append({'type': 'overpayment', 'invoices': [invoice['id']], 'orders': [], 'payment': None,
                        'unit': invoice['id'], 'probability': None, 'method': 'rule',
                        'risk_amount': round(total - float(invoice['amount']), 2), 'currency': invoice['currency'], 'date': max(p['date'] for p in done),
                        'supplier_id': invoice['supplier_id']})
    if ledger.get('receipts_complete'):
        for payment in ledger['payments']:
            invoice = tables['invoices'].get(payment['invoice_id'])
            if (payment['status'] != 'completed' or payment.get('kind') != 'settlement' or not invoice
                    or invoice.get('status', 'issued') != 'issued' or invoice.get('order_id') not in tables['orders']
                    or any(p['status'] == 'reversed' for p in payments[invoice['id']])):
                continue
            before = [r for r in receipts[invoice['order_id']] if r['accepted'] and r['date'] <= payment['date']]
            if not before:
                out.append({'type': 'payment_before_acceptance', 'invoices': [invoice['id']], 'orders': [], 'payment': payment['id'],
                            'unit': payment['id'], 'probability': None, 'method': 'rule', 'risk_amount': float(payment['amount']), 'currency': payment['currency'],
                            'date': payment['date'], 'supplier_id': invoice['supplier_id']})
    for window in _split_windows(ledger):
        rows = [tables['orders'][o] for o in window]
        out.append({'type': 'split_purchase', 'invoices': [], 'orders': window, 'payment': None,
                    'unit': '|'.join(window), 'probability': None, 'method': 'rule',
                    'risk_amount': round(sum(float(r['amount']) for r in rows), 2), 'currency': rows[0]['currency'], 'date': rows[-1]['date'],
                    'supplier_id': rows[0]['supplier_id']})
    for order in ledger['orders']:
        if order.get('status', 'active') != 'active' or order.get('method') != 'direct_22d':
            continue
        limit = corpus.limit(date.fromisoformat(order['date']), order.get('limit_location', 'unknown'))
        if limit.get('status') == 'verified' and float(order['amount']) > float(limit['amount']):
            out.append({'type': 'limit_22d', 'invoices': [], 'orders': [order['id']], 'payment': None,
                        'unit': order['id'], 'probability': None, 'method': 'rule', 'risk_amount': float(order['amount']), 'currency': order['currency'],
                        'date': order['date'], 'supplier_id': order['supplier_id']})
    for order in ledger['orders']:
        # Liberal: any active direct purchase lacking a reference. The engine decides,
        # and excludes files whose document transfer is declared incomplete.
        if (order.get('status', 'active') != 'active' or order.get('method') not in ('direct_22d', 'direct_22f')
                or (order.get('approval_reference') and order.get('market_research_reference'))):
            continue
        out.append({'type': 'missing_documents', 'invoices': [], 'orders': [order['id']], 'payment': None,
                    'unit': order['id'], 'probability': None, 'method': 'rule', 'risk_amount': float(order['amount']),
                    'currency': order['currency'], 'date': order['date'], 'supplier_id': order['supplier_id']})
    for order in ledger['orders']:
        # Liberal: research on or before approval. Same-day files are candidates too;
        # the engine abstains on them because the order within a day is unknown.
        approval, research = order.get('approval_date'), order.get('market_research_date')
        if (order.get('status', 'active') != 'active' or order.get('method') not in ('direct_22d', 'direct_22f')
                or not approval or not research or research > approval):
            continue
        out.append({'type': 'research_before_approval', 'invoices': [], 'orders': [order['id']], 'payment': None,
                    'unit': order['id'], 'probability': None, 'method': 'rule', 'risk_amount': float(order['amount']),
                    'currency': order['currency'], 'date': order['date'], 'supplier_id': order['supplier_id']})
    return out


def confirm(ledger, candidate, corpus, index=None):
    """Run the engine on the candidate's records; return (status, result, finding_id)."""
    try:
        body = subcase(ledger, candidate['invoices'], candidate['orders'], index, candidate['type'], candidate['payment'])
    except SubcaseLimit:
        return {'status': 'subcase_limit', 'reason': 'Bağlı kayıt sayısı tek vaka sınırını (200) aşıyor.'}, None, None
    except ValueError as exc:
        return {'status': 'invalid_records', 'reason': str(exc)[:300]}, None, None
    result = analyze(body, corpus=corpus)
    kind = candidate['type']
    finding = None
    if kind == 'duplicate_invoice':
        finding = _pick(result, 'invoice_repeat', {_ref(result, 'invoices', i) for i in candidate['invoices']})
        if finding is None and candidate['method'] in ('near_duplicate_model', 'exact_number_cross_year'):
            x, y = (next(e['record'] for e in result['evidence'] if e['table'] == 'invoices' and e['record']['id'] == i)
                    for i in candidate['invoices'])
            result, fid = near_duplicate_result(result, x, y, candidate['probability'], corpus,
                                                cross_year=candidate['method'] == 'exact_number_cross_year')
            finding = next(f for f in result['findings'] if f['id'] == fid)
    elif kind == 'payment_before_acceptance':
        finding = _pick(result, 'acceptance_before_payment', {_ref(result, 'payments', candidate['payment'])})
    elif kind in ORDER_KINDS:
        finding = _pick(result, CONTROL[kind], {_ref(result, 'orders', o) for o in candidate['orders']})
    else:
        finding = _pick(result, CONTROL[kind], {_ref(result, 'invoices', i) for i in candidate['invoices']})
    if finding is None:
        statuses = sorted({f['status'] for f in result['findings'] if f['control'] == CONTROL[kind]})
        return {'status': 'not_confirmed', 'engine_statuses': statuses}, result, None
    if kind == 'split_purchase':
        # 4734 m.5 concerns splitting to stay under a threshold. A close-in-time
        # repeat whose combined amount stays below the dated 22/d limit cannot have
        # avoided it, so it stays a low-priority engine signal, not an alert.
        pattern = finding.get('threshold_pattern') or {}
        if not (pattern.get('status') == 'compared' and pattern.get('combined_above') and pattern.get('each_at_or_below')):
            return {'status': 'below_threshold', 'control': finding['control'], 'threshold_pattern': pattern}, result, finding['id']
    origin = finding.get('origin', 'engine')
    refs = [{'source_id': r['source_id'], 'eligibility': r['applicability']['eligibility'],
             'temporal_status': r['applicability']['temporal_status']} for r in finding['legal_references']]
    return {'status': 'confirmed', 'confirmed_by': {'engine': 'engine', 'rule_candidate': 'rule'}.get(origin, 'model'),
            'control': finding['control'], 'finding_title': finding['title'],
            'observation': finding['observation'], 'legal_references': refs,
            'legal_ready': any(r['eligibility'] == 'candidate' and r['temporal_status'] == 'verified' for r in refs)}, result, finding['id']


def scan(ledger, matcher=None, corpus=None, progress=None):
    """Full pipeline over one ledger. Returns alerts (engine-confirmed) and diagnostics."""
    corpus = corpus or SupplementedCorpus()
    matcher = matcher or Matcher()
    index = _index(ledger)
    found = candidates(ledger, matcher, corpus)
    alerts, unconfirmed = [], []
    for n, candidate in enumerate(found):
        verdict, _, _ = confirm(ledger, candidate, corpus, index)
        row = {**candidate, 'id': f'E{n + 1:05d}', 'title': TYPES[candidate['type']], 'engine': verdict}
        (alerts if verdict['status'] == 'confirmed' else unconfirmed).append(row)
        if progress:
            progress(n + 1, len(found))
    alerts.sort(key=lambda a: (-a['risk_amount'], a['id']))
    return {'version': VERSION, 'alerts': alerts, 'unconfirmed': unconfirmed, 'candidates': len(found),
            'matcher': {'threshold': matcher.threshold, 'model_sha256': matcher.state.get('model_sha256')}}


def units(ledger):
    """Ground-truth units per anomaly type, from injected labels (when present)."""
    labels = ledger.get('labels') or {}
    return {'duplicate_invoice': {'|'.join(sorted((d['first'], d['second']))) for d in labels.get('duplicate_pairs', [])},
            'overpayment': {d['invoice'] for d in labels.get('overpayment_invoices', [])},
            'payment_before_acceptance': {d['payment'] for d in labels.get('early_payments', [])},
            'split_purchase': {o for d in labels.get('split_orders', []) for o in d['orders']},
            'limit_22d': {d['order'] for d in labels.get('limit_orders', [])},
            'missing_documents': {d['order'] for d in labels.get('missing_documents', [])},
            'research_before_approval': {d['order'] for d in labels.get('research_before_approval', [])}}


def flagged_units(alerts):
    out = {k: set() for k in TYPES}
    for a in alerts:
        if a['type'] == 'split_purchase':
            out['split_purchase'].update(a['orders'])
        else:
            out[a['type']].add(a['unit'])
    return out


def score(ledger, alerts):
    truth, flagged = units(ledger), flagged_units(alerts)
    per = {}
    for kind in TYPES:
        t, f = truth[kind], flagged[kind]
        tp = len(t & f)
        per[kind] = {'tp': tp, 'fp': len(f - t), 'fn': len(t - f)}
    return per
