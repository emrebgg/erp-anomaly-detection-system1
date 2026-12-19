"""In-memory ledger runs: validation, background scan with progress, per-alert evidence."""
from collections import OrderedDict
from copy import deepcopy
from datetime import date
import csv
import io
import json
import logging
import threading
import time
import uuid

from pydantic import ValidationError

from payables_system2.protocol import digest
from erp_audit.legal_supplement import SupplementedCorpus
from procurement_legal.schemas import Context, Invoice, Order, Payment, Receipt

from . import VERSION, prose_audit
from . import signals as review_signals
from . import signals_control, signals_supplier, trail
from procurement_legal.corpus import CorpusError

from .prose_lint import lint, parties
from .triage import TriageError, alert_key, fingerprint
from .detect import TYPES, Matcher, confirm, scan, score
from .duplicates import PairLimit
from .synth import generate

logger = logging.getLogger(__name__)
MAX_BYTES = 64 * 1024 * 1024  # a 60.000-invoice ledger is about 54 MB of JSON (docs: scale.json)
MAX_LABELS = 20000
MAX_ROWS = {'orders': 60000, 'invoices': 60000, 'receipts': 80000, 'payments': 80000}
MODELS = {'orders': Order, 'invoices': Invoice, 'receipts': Receipt, 'payments': Payment}
SAMPLE_SEEDS = (901, 902, 903, 904, 905, 906)
# Already-used blind ledgers of the review-signal test, with the injected signal labels (demo only).
SIGNAL_SEEDS = (921, 922, 923, 924, 925, 926)
MAX_SIGNAL_LABELS = 2000
SIGNAL_TYPES = {**review_signals.TYPES, **signals_supplier.TYPES, **signals_control.TYPES}
# Already-used blind ledgers of the supplier-signal test, with injected labels (demo only).
SUPPLIER_SEEDS = (941, 942, 943, 944, 945, 946)
# Already-used ledgers of the internal-control signal test (erp_control_v1 Part A), with trail and labels (demo).
CONTROL_SEEDS = (1401, 1402, 1403, 1404, 1405, 1406)
KEEP = 4


class LedgerError(ValueError):
    pass


def parse_ledger(raw):
    """Validate a ledger JSON upload with the same record schema as single cases."""
    if not raw or len(raw) > MAX_BYTES:
        raise LedgerError('Dosya boş veya 64 MB sınırını aşıyor.')
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise LedgerError('Dosya geçerli JSON değil.') from None
    if type(value) is not dict:
        raise LedgerError('Dosya bir JSON nesnesi olmalı: context, orders, invoices, receipts, payments.')
    unknown = set(value) - {'context', 'orders', 'invoices', 'receipts', 'payments', 'receipts_complete',
                            'payments_complete', 'labels', 'signal_labels', 'control_labels', 'trail',
                            'version', 'seed', 'synthetic'}
    if unknown:
        raise LedgerError('Tanınmayan alan: ' + ', '.join(sorted(unknown))[:200])
    try:
        context = Context.model_validate(value.get('context')).model_dump(mode='json')
    except ValidationError as exc:
        raise LedgerError('Kurum bağlamı geçersiz: ' + exc.errors()[0]['msg'][:200]) from None
    audit = date.fromisoformat(context['audit_date'])
    ledger = {'context': context}
    for table, model in MODELS.items():
        rows = value.get(table, [])
        if type(rows) is not list or len(rows) > MAX_ROWS[table]:
            raise LedgerError(f'{table}: liste olmalı ve en fazla {MAX_ROWS[table]} kayıt içermeli.')
        out = []
        for n, row in enumerate(rows, 1):
            try:
                record = model.model_validate(row).model_dump(mode='json', exclude_none=True)
            except ValidationError as exc:
                raise LedgerError(f'{table} {n}. kayıt: ' + exc.errors()[0]['msg'][:200]) from None
            if date.fromisoformat(record['date']) > audit:
                raise LedgerError(f'{table} {n}. kayıt denetim tarihinden sonra.')
            out.append(record)
        if len({r['id'] for r in out}) != len(out):
            raise LedgerError(f'{table}: kayıt kimlikleri benzersiz olmalı.')
        ledger[table] = out
    if not ledger['invoices'] and not ledger['orders']:
        raise LedgerError('Defterde en az bir fatura veya sipariş olmalı.')
    for flag in ('receipts_complete', 'payments_complete'):
        if type(value.get(flag, False)) is not bool:
            raise LedgerError(f'{flag} TRUE/FALSE olmalı.')
        ledger[flag] = value.get(flag, False)
    _cross_checks(ledger, audit)
    if value.get('trail') is not None:
        try:
            ledger['trail'] = trail.parse_trail(value['trail'], ledger, audit)
        except trail.TrailError as exc:
            raise LedgerError(str(exc)) from None
    labels = value.get('labels')
    if labels is not None:
        ledger['labels'] = _labels(labels, ledger)
    if value.get('signal_labels') is not None:
        ledger['signal_labels'] = _signal_labels(value['signal_labels'])
    if value.get('control_labels') is not None:
        ledger['control_labels'] = _signal_labels(value['control_labels'], signals_control.TYPES, 'control_labels')
    return ledger


def parse_any(raw):
    """JSON or .xlsx upload, both through the same record validation."""
    if raw and len(raw) <= MAX_BYTES:
        from . import excel_ledger
        if excel_ledger.is_xlsx(raw):
            from procurement_legal.imports import ImportErrorDetail
            try:
                raw = excel_ledger.to_json(raw)
            except ImportErrorDetail as exc:
                raise LedgerError(str(exc)) from None
            try:
                return parse_ledger(raw)
            except LedgerError as exc:
                raise LedgerError('Excel: ' + str(exc)) from None
    return parse_ledger(raw)


def example_workbook(seed, empty=False):
    """The sample ledger (or an empty template) as .xlsx; labels stay JSON-only."""
    from . import excel_ledger
    ledger = parse_ledger(json.dumps(sample(seed), ensure_ascii=False).encode('utf-8'))
    return excel_ledger.write(ledger, empty=empty)


LABEL_SHAPES = {'duplicate_pairs': (('first', 'invoices'), ('second', 'invoices')),
                'overpayment_invoices': (('invoice', 'invoices'),),
                'early_payments': (('payment', 'payments'),),
                'split_orders': (('orders', 'orders'),),
                'limit_orders': (('order', 'orders'),),
                'missing_documents': (('order', 'orders'),),
                'research_before_approval': (('order', 'orders'),)}


def _labels(labels, ledger):
    """Strict optional labels: known keys, string ids that exist in the ledger."""
    if type(labels) is not dict or set(labels) - set(LABEL_SHAPES):
        raise LedgerError('labels alanı örnek defterdeki yapıda olmalı.')
    ids = {t: {r['id'] for r in ledger[t]} for t in MODELS}
    out = {}
    for key, fields in LABEL_SHAPES.items():
        rows = labels.get(key, [])
        if type(rows) is not list or len(rows) > MAX_LABELS:
            raise LedgerError(f'labels.{key} en fazla {MAX_LABELS} öğeli liste olmalı.')
        clean = []
        for row in rows:
            if type(row) is not dict:
                raise LedgerError(f'labels.{key} öğeleri nesne olmalı.')
            for field, table in fields:
                value = row.get(field)
                values = value if field == 'orders' else [value]
                if (type(values) is not list or not values or len(values) > 200
                        or any(type(v) is not str or v not in ids[table] for v in values)):
                    raise LedgerError(f'labels.{key}.{field} defterde bulunan kayıt kimliği/kimlikleri olmalı.')
            # Descriptive extras (typo kind, day gap) are kept; only ids are scored.
            clean.append(dict(row))
        out[key] = clean
    return out


def _cross_checks(ledger, audit):
    """The same record links and secondary dates a single case enforces, checked at upload."""
    orders = {o['id']: o for o in ledger['orders']}
    invoices = {i['id']: i for i in ledger['invoices']}
    for o in ledger['orders']:
        if any(o.get(k) and date.fromisoformat(o[k]) > audit for k in ('approval_date', 'market_research_date')):
            raise LedgerError(f'Sipariş {o["id"]}: onay/araştırma tarihi denetim tarihinden sonra.')
    for r in ledger['receipts']:
        if any(r.get(k) and date.fromisoformat(r[k]) > audit
               for k in ('committee_appointment_date', 'committee_inspection_date', 'committee_notice_date')):
            raise LedgerError(f'Kabul {r["id"]}: komisyon tarihi denetim tarihinden sonra.')
    for i in ledger['invoices']:
        order = orders.get(i.get('order_id'))
        if order and (order['buyer_id'] != i['buyer_id'] or order['supplier_id'] != i['supplier_id']):
            raise LedgerError(f'Fatura {i["id"]}: bağlı siparişle alıcı/tedarikçi tutarsız.')
    for pay in ledger['payments']:
        invoice = invoices.get(pay['invoice_id'])
        if invoice and pay.get('kind') == 'settlement' and pay['date'] < invoice['date']:
            raise LedgerError(f'Ödeme {pay["id"]}: fatura öncesi ödeme için avans veya bilinmiyor türünü kullanın.')


class Run:
    def __init__(self, ledger, source):
        self.id = uuid.uuid4().hex[:12]
        self.ledger = ledger
        self.source = source
        self.state = 'running'
        self.progress = [0, 0]
        self.result = None
        self.error = None
        self.started = time.time()
        self.seconds = None
        self.explanations = {}
        self.fingerprint = None
        self.triage = None
        self.lock = threading.Lock()

    def snapshot(self):
        """One consistent view for readers; the worker writes under the same lock."""
        with self.lock:
            return {'state': self.state, 'progress': list(self.progress), 'error': self.error, 'seconds': self.seconds,
                    'result': self.result, 'explanations': dict(self.explanations)}


class Busy(RuntimeError):
    pass


class NotReady(RuntimeError):
    pass


def _safe_error(exc):
    """User-facing text for a failed scan; internals (paths, traces) stay in the server log."""
    if isinstance(exc, (PairLimit, LedgerError)):
        return str(exc)
    if isinstance(exc, CorpusError):
        return 'Mevzuat dosyaları doğrulanamadı; kurulum dosyalarını kontrol edin.'
    if isinstance(exc, OSError):
        return 'Eşleştirme modeli veya mevzuat dosyası okunamadı; kurulumu kontrol edin.'
    return 'Tarama beklenmeyen bir hata nedeniyle tamamlanamadı.'


class Manager:
    def __init__(self, triage=None):
        self.triage = triage
        self.runs = OrderedDict()
        self.lock = threading.Lock()
        self._resource_lock = threading.Lock()
        self._matcher = None
        self._corpus = None

    def resources(self):
        # A separate lock: loading the model and verifying the corpus must not
        # block status polling on other runs.
        with self._resource_lock:
            if self._matcher is None:
                self._matcher = Matcher()
            if self._corpus is None:
                self._corpus = SupplementedCorpus()
            return self._matcher, self._corpus

    def start(self, ledger, source):
        run = Run(ledger, source)
        run.triage = self.triage
        with self.lock:
            if any(r.snapshot()['state'] == 'running' for r in self.runs.values()):
                raise Busy('Başka bir defter taranıyor; bitince yeniden deneyin.')
            self.runs[run.id] = run
            # Evict the oldest finished runs only; the new run is never evicted.
            for rid in [r for r in self.runs if r != run.id]:
                if len(self.runs) <= KEEP:
                    break
                del self.runs[rid]
        threading.Thread(target=self._work, args=(run,), daemon=True).start()
        return run

    def _work(self, run):
        try:
            matcher, corpus = self.resources()
            ledger_fp = fingerprint(run.ledger)
            with run.lock:
                run.fingerprint = ledger_fp

            def progress(done, total):
                with run.lock:
                    run.progress = [done, total]
            result = scan(run.ledger, matcher, corpus, progress)
            if run.ledger.get('labels'):
                result['score'] = score(run.ledger, result['alerts'])
            # Review signals: a separate list, never alerts, never sent to the LLM (erp_audit/signals.py).
            result['signals'] = review_signals.scan(run.ledger, corpus)
            supplier = signals_supplier.scan(run.ledger, corpus)
            labelled = run.ledger.get('signal_labels') or {}
            if labelled:
                result['signals']['score'] = review_signals.score(run.ledger, result['signals']['signals'])
            scored = (signals_supplier.score(run.ledger, supplier['signals'])
                      if any(labelled.get(t) for t in signals_supplier.TYPES) else None)
            signals_supplier.merge(result['signals'], supplier, scored)
            if run.ledger.get('trail'):
                control = signals_control.scan(run.ledger)
                control_scored = (signals_control.score(run.ledger, control['signals'])
                                  if run.ledger.get('control_labels') else None)
                signals_control.merge(result['signals'], control, control_scored)
            with run.lock:
                run.result = result
                run.seconds = round(time.time() - run.started, 2)
                run.state = 'done'
        except Exception as exc:  # surfaced to the user as safe text, details logged
            logger.exception('erp_audit scan %s failed', run.id)
            with run.lock:
                run.error = _safe_error(exc)
                run.state = 'failed'

    def get(self, rid):
        with self.lock:
            run = self.runs.get(rid)
            if run is not None:
                self.runs.move_to_end(rid)
            return run

    def latest(self):
        with self.lock:
            return max(self.runs.values(), key=lambda r: r.started, default=None)


def sample(seed):
    if seed in CONTROL_SEEDS:
        from .synth_control import add_trail
        return add_trail(generate(seed), seed)
    if seed in SUPPLIER_SEEDS:
        from .synth_supplier import generate_with_supplier_signals
        return generate_with_supplier_signals(seed)
    if seed in SIGNAL_SEEDS:
        from .synth_signals import generate_with_signals
        return generate_with_signals(seed)
    if seed not in SAMPLE_SEEDS:
        raise LedgerError('Örnek defter yalnız kilitli test defterlerinden seçilebilir.')
    return generate(seed)


def _signal_labels(value, allowed=SIGNAL_TYPES, name='signal_labels'):
    """Optional injected review-signal labels: known types, each a list of {unit: str, ...}."""
    if type(value) is not dict or set(value) - set(allowed):
        raise LedgerError(f'{name} alanı örnek defterdeki yapıda olmalı.')
    out = {}
    for key, rows in value.items():
        if type(rows) is not list or len(rows) > MAX_SIGNAL_LABELS or any(
                type(r) is not dict or type(r.get('unit')) is not str or not 0 < len(r['unit']) <= 120 for r in rows):
            raise LedgerError(f'{name}.{key} en fazla {MAX_SIGNAL_LABELS} öğeli, unit alanlı liste olmalı.')
        out[key] = [dict(r) for r in rows]
    return out


def _rates(row):
    tp, fp, fn = row['tp'], row['fp'], row['fn']
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    return {**row, 'precision': p, 'recall': r}


def _held_reason(ledger, u):
    """Why the rule engine could not confirm a candidate, in words an auditor can act on."""
    status = u['engine']['status']
    if u['type'] == 'overpayment' and status == 'not_confirmed':
        done = [p for p in ledger['payments'] if p['invoice_id'] in u['invoices'] and p['status'] == 'completed']
        if any(not p.get('bank_reference') for p in done):
            return ('Ödemelerden en az birinde banka referansı yok. Motor tekrar ödeme kararını her ödemenin referansıyla verir; '
                    'referansı doldurup yeniden tarayın.')
    return f"Motor bu aday için yeterli kanıt bulamadı (durum: {u['engine'].get('engine_statuses') or [status]})."


def _held_items(ledger, unconfirmed, limit=100):
    return [{'id': u['id'], 'type': u['type'], 'title': u['title'], 'invoices': u['invoices'], 'orders': u['orders'],
             'supplier_id': u['supplier_id'], 'date': u['date'], 'risk_amount': u['risk_amount'], 'currency': u['currency'],
             'engine_status': (u['engine'].get('engine_statuses') or [u['engine']['status']])[0],
             'reason': _held_reason(ledger, u)} for u in unconfirmed[:limit]]


def status(run):
    ledger = run.ledger
    snap = run.snapshot()
    body = {'id': run.id, 'state': snap['state'], 'progress': snap['progress'], 'error': snap['error'], 'source': run.source,
            'seconds': snap['seconds'], 'version': VERSION,
            'ledger': {'key': run.fingerprint, 'context': ledger['context'], 'receipts_complete': ledger.get('receipts_complete', False),
                       'payments_complete': ledger.get('payments_complete', False), 'labelled': bool(ledger.get('labels')),
                       **{t: len(ledger[t]) for t in MODELS}},
            'legal_validation': False, 'semantic_validation': False}
    if snap['state'] != 'done':
        return body
    result = snap['result']
    alerts = result['alerts']
    # Amounts are summed only within one currency; mixed ledgers report per currency.
    currencies = sorted({a['currency'] for a in alerts})
    single = currencies[0] if len(currencies) == 1 else None
    by_type = {k: {'title': v, 'alerts': 0, 'risk_amount': 0.0 if single else None} for k, v in TYPES.items()}
    for a in alerts:
        by_type[a['type']]['alerts'] += 1
        if single:
            by_type[a['type']]['risk_amount'] = round(by_type[a['type']]['risk_amount'] + a['risk_amount'], 2)
    held, held_by_type = {}, {}
    for u in result['unconfirmed']:
        key = u['engine']['status']
        held[key] = held.get(key, 0) + 1
        held_by_type[u['type']] = held_by_type.get(u['type'], 0) + 1
    decisions = _decisions(run)
    body.update(candidates=result['candidates'], alerts=[_compact(a, snap['explanations'], decisions) for a in alerts],
                by_type=by_type, triage={'enabled': run.triage is not None,
                                         'counts': _triage_counts(alerts, decisions)},
                currency=single, currencies=currencies,
                confirmed_by={k: sum(1 for a in alerts if a['engine'].get('confirmed_by') == k) for k in ('engine', 'model', 'rule')},
                held=held, held_by_type=held_by_type, held_items=_held_items(ledger, result['unconfirmed']), matcher=result['matcher'], signals=_signals(result.get('signals')))
    if result.get('score'):
        per = {k: _rates(v) for k, v in result['score'].items()}
        total = {m: sum(v[m] for v in result['score'].values()) for m in ('tp', 'fp', 'fn')}
        body['score'] = {'per_type': per, 'overall': _rates(total)}
    return body


def _signal_engine(engine):
    out = {k: engine.get(k) for k in ('status', 'control', 'observation', 'missing_information', 'note')}
    if engine.get('status') == 'control_standard':
        # Internal-control signals carry the pinned Standard 9 text (erp_audit/control_sources.py).
        out['sources'] = [{k: r.get(k) for k in ('source_id', 'title', 'instrument', 'temporal_status',
                                                 'temporal_basis', 'excerpts', 'eligibility')}
                          for r in engine.get('sources', [])]
    return out


def _signals(block):
    if not block:
        return None
    keep = ('id', 'type', 'title', 'date', 'supplier_id', 'amount', 'currency', 'invoices', 'orders', 'payments', 'detail')
    rows = [{**{k: s[k] for k in keep}, 'engine': _signal_engine(s['engine']),
             'sources': [r['source_id'] for r in s['engine'].get('sources', [])]} for s in block['signals']]
    return {'version': block['version'], 'by_type': block['by_type'], 'items': rows, 'score': block.get('score'),
            'types': SIGNAL_TYPES}


def _decisions(run):
    if run.triage is None or run.fingerprint is None:
        return {}
    try:
        return run.triage.entries(run.fingerprint)
    except TriageError:
        return {}


def _triage_counts(alerts, decisions):
    counts = {'open': 0, 'reviewed': 0, 'false_alarm': 0, 'escalated': 0}
    for a in alerts:
        entry = decisions.get(alert_key(a))
        counts[entry['status'] if entry else 'open'] += 1
    return counts


def set_triage(run, alert, status, note=''):
    if run.triage is None:
        raise TriageError('İnceleme kaydı bu kurulumda kapalı.')
    if run.snapshot()['state'] != 'done' or run.fingerprint is None:
        raise NotReady('Tarama henüz tamamlanmadı.')
    return run.triage.set(run.fingerprint, alert_key(alert), status, note)


def _compact(alert, explanations, decisions=None):
    explained = explanations.get(alert['id'])
    decision = (decisions or {}).get(alert_key(alert))
    return {'id': alert['id'], 'type': alert['type'], 'title': alert['title'], 'date': alert['date'],
            'supplier_id': alert['supplier_id'], 'risk_amount': alert['risk_amount'], 'currency': alert['currency'],
            'method': alert['method'], 'confirmed_by': alert['engine'].get('confirmed_by'),
            'probability': alert['probability'], 'records': [*alert['invoices'], *alert['orders']] + ([alert['payment']] if alert['payment'] else []),
            'legal_ready': alert['engine'].get('legal_ready', False),
            'sources': [r['source_id'] for r in alert['engine'].get('legal_references', [])],
            'explanation': explained['status'] if explained else None,
            'text_warnings': len(((explained or {}).get('text_audit') or {}).get('warnings') or []),
            'lint': len(explained.get('lint') or []) if explained else 0,
            'triage': decision}


def find_alert(run, aid):
    snap = run.snapshot()
    if snap['state'] != 'done':
        raise NotReady('Tarama henüz tamamlanmadı veya başarısız oldu.')
    return next((a for a in snap['result']['alerts'] if a['id'] == aid), None)


def detail(manager, run, alert):
    """Engine result for the alert's own records, the V3 legal packet and any explanation."""
    from procurement_rag.rationales_v3 import packet
    _, corpus = manager.resources()
    verdict, result, fid = confirm(run.ledger, alert, corpus)
    if fid is None:
        raise NotReady('Uyarının kayıtları yeniden doğrulanamadı.')
    finding = next(f for f in result['findings'] if f['id'] == fid)
    context = packet(result, fid, corpus)
    facts = [f for f in result['facts'] if f['id'] in finding['fact_ids']]
    sources = [{'source_id': s['source_id'], 'law': s['law'], 'article': s['article'], 'title': s['title'], 'url': s['url'],
                'mapping_limit': s['mapping_limit'], 'version_id': s['version_id'], 'finding_connection': s['finding_connection'],
                'transaction_dates': s['transaction_dates'],
                'excerpts': [{'id': e['id'], 'text': e['text']} for e in s['excerpts']],
                'resolutions': [{k: r.get(k) for k in ('date', 'status', 'effective_from', 'effective_to', 'verified_through')}
                                for r in s['applicability']['date_resolutions']]}
               for s in context.get('sources', [])]
    with run.lock:
        explained = deepcopy(run.explanations.get(alert['id']))
    from .finding_form import build as audit_finding
    out = {'alert': {k: v for k, v in alert.items() if k != 'engine'}, 'engine': verdict,
            'triage': _decisions(run).get(alert_key(alert)),
            'finding': {k: finding[k] for k in ('id', 'control', 'title', 'status', 'observation', 'missing_information',
                                                'alternative_explanations', 'legal_verdict')}
            | {'model': finding.get('model'), 'origin': finding.get('origin', 'engine')},
            'facts': facts, 'records': [e for e in result['evidence']],
            'legal': {'sources': sources, 'abstention_reason': context.get('abstention_reason'),
                      'rejected': context.get('source_gate_rejections', []), 'operation': context.get('operation'),
                      'questions': context.get('questions', []), 'analysis_sha256': result['analysis_sha256'],
                      'packet_sha256': digest(context)},
            'explanation': explained, 'legal_validation': False, 'semantic_validation': False}
    out['audit_finding'] = audit_finding(out)
    return out


def explain(manager, run, alert, client_factory, prompt=None):
    from .rationale import DEFAULT_PROMPT, generate as generate_rationale
    _, corpus = manager.resources()
    _, result, fid = confirm(run.ledger, alert, corpus)
    if fid is None:
        raise NotReady('Uyarının kayıtları yeniden doğrulanamadı.')
    attempt = generate_rationale(result, fid, client_factory, corpus=corpus, prompt=prompt or DEFAULT_PROMPT)
    keep = {k: attempt[k] for k in ('finding_id', 'packet_sha256', 'request_sha256', 'generated_at', 'status',
                                    'failure_code', 'attempts', 'model_identity', 'reply_sha256', 'output')}
    keep['prompt'] = attempt.get('prompt', prompt or DEFAULT_PROMPT)
    keep['raw_reply'] = attempt['raw_reply'] if attempt['status'] != 'llm_draft' else None
    keep['analysis_sha256'] = result['analysis_sha256']
    # Extra erp_audit text checks (party roles, unhedged severe wording, unknown record ids).
    # Warnings only: the V3 validator alone decides acceptance.
    suppliers, buyers, records = parties(result)
    keep['lint'] = lint(keep['output'], suppliers, buyers, records) if attempt['status'] == 'llm_draft' else []
    # Supplementary surface checks after V3 acceptance: warnings only, the draft is kept as it is.
    keep['text_audit'] = None
    if attempt['status'] == 'llm_draft':
        keep['text_audit'] = {'version': prose_audit.VERSION,
                              'warnings': prose_audit.audit(attempt.get('output'),
                                                            **prose_audit.evidence(run.ledger, alert, result=result))}
    with run.lock:
        run.explanations[alert['id']] = keep
    return keep


REPORT_COLUMNS = ['Uyarı', 'Tür', 'Tarih', 'Tedarikçi', 'Risk tutarı', 'Para birimi', 'Teyit', 'Yöntem', 'Model olasılığı',
                  'Kayıtlar', 'Bulgu', 'Gözlem', 'Mevzuat kaynakları', 'Hukuki karar', 'LLM gerekçesi durumu', 'LLM gerekçesi',
                  'Metin uyarıları', 'Ek metin denetimi', 'İnceleme durumu', 'İnceleme notu']


def _cell(value):
    """Neutralise spreadsheet formulas in exported text (CSV injection)."""
    text = '' if value is None else str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@', '\t', '\r') else text


SIGNAL_COLUMNS = ['İşaret', 'Tür', 'Tarih', 'Tedarikçi', 'Tutar', 'Para birimi', 'Kayıtlar', 'Motor durumu',
                  'Motorun bağladığı kaynak', 'Gerekli belge', 'Hukuki karar']


def signals_csv(run):
    """Review signals of a finished run as a semicolon CSV (UTF-8 with BOM)."""
    snap = run.snapshot()
    if snap['state'] != 'done':
        raise NotReady('Tarama henüz tamamlanmadı veya başarısız oldu.')
    buffer = io.StringIO()
    buffer.write('\ufeff')
    writer = csv.writer(buffer, delimiter=';', lineterminator='\r\n')
    writer.writerow(SIGNAL_COLUMNS)
    for s in (snap['result'].get('signals') or {}).get('signals', []):
        engine = s['engine']
        writer.writerow([_cell(v) for v in (
            s['id'], SIGNAL_TYPES[s['type']], s['date'], s['supplier_id'], f"{s['amount']:.2f}".replace('.', ','),
            s['currency'], ' '.join([*s['invoices'], *s['orders'], *s['payments']]), engine.get('status'),
            ' '.join(r['source_id'] for r in engine.get('sources', [])), ' | '.join(engine.get('missing_information') or []),
            'Belirlenmedi (inceleme işareti)')])
    return buffer.getvalue()


TRIAGE_LABELS = {'open': 'Açık', 'reviewed': 'İncelendi', 'false_alarm': 'Yanlış alarm', 'escalated': 'Devredildi'}


def report_csv(run):
    """Every alert of a finished run as a semicolon CSV for Excel (UTF-8 with BOM)."""
    snap = run.snapshot()
    if snap['state'] != 'done':
        raise NotReady('Tarama henüz tamamlanmadı veya başarısız oldu.')
    decisions = _decisions(run)
    out = io.StringIO()
    out.write('\ufeff')
    writer = csv.writer(out, delimiter=';', lineterminator='\r\n')
    writer.writerow(REPORT_COLUMNS)
    for a in snap['result']['alerts']:
        engine = a['engine']
        explained = snap['explanations'].get(a['id']) or {}
        prose = ''
        if explained.get('status') == 'llm_draft' and isinstance(explained.get('output'), dict):
            draft = explained['output']
            prose = ' '.join([draft.get('case_summary', ''), *(f"{c['explanation']} [{', '.join(c['source_ids'])}]"
                                                            for c in draft.get('connections', []))]).strip()
        warnings = ((explained.get('text_audit') or {}).get('warnings')) or []
        audit_text = ' | '.join(f"{w['code']}: {w['excerpt']}" for w in warnings) if prose else ''
        if prose and not warnings:
            audit_text = 'Uyarı yok (yüzey denetimi)'
        writer.writerow([_cell(v) for v in (
            a['id'], TYPES[a['type']], a['date'], a['supplier_id'], f"{a['risk_amount']:.2f}".replace('.', ','), a['currency'],
            {'engine': 'Kural motoru', 'rule': 'ERP kuralı adayı'}.get(engine.get('confirmed_by'), 'Model adayı'), a['method'],
            '' if a['probability'] is None else f"{a['probability']:.4f}".replace('.', ','),
            ' '.join([*a['invoices'], *a['orders'], *([a['payment']] if a['payment'] else [])]),
            engine.get('finding_title'), engine.get('observation'),
            ' '.join(r['source_id'] for r in engine.get('legal_references', [])),
            'Belirlenmedi (inceleme adayı)', explained.get('status') or 'üretilmedi', prose,
            ' | '.join(w['message'] for w in explained.get('lint') or []), audit_text,
            TRIAGE_LABELS[(decisions.get(alert_key(a)) or {}).get('status', 'open')],
            (decisions.get(alert_key(a)) or {}).get('note', ''))])
    return out.getvalue()
