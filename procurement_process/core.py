"""Daily, partial-order traces; no guessed joins or statutory process deadlines."""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from payables_system2.protocol import canonical, digest
from procurement_legal.schemas import ReviewRequest
from . import VERSION
from .schemas import ProcessOptions

ACTIVITIES = {'order': 'Sipariş', 'approval': 'Onay', 'research': 'Fiyat araştırması',
              'invoice': 'Fatura', 'acceptance': 'Kabul', 'receipt_rejected': 'Olumsuz kabul',
              'settlement': 'Kesin ödeme', 'advance': 'Avans', 'payment_unknown': 'Türü bilinmeyen ödeme',
              'payment_pending': 'Bekleyen ödeme', 'payment_reversed': 'Ters ödeme', 'cancelled_invoice': 'İptal fatura', 'credit': 'Alacak notu'}
FEATURES = ['duration_days', 'order_to_invoice_days', 'order_to_acceptance_days', 'order_to_settlement_days',
            'acceptance_to_settlement_days', 'invoice_count', 'acceptance_count', 'settlement_count',
            'has_acceptance', 'repeat_count', 'tied_day_count']


def policy_hash():
    root = Path(__file__).parent
    return digest({name: sha256((root/name).read_bytes()).hexdigest() for name in ('__init__.py', 'schemas.py', 'core.py', 'learning.py')})


def traces(body: ReviewRequest, prefix='current'):
    invoices = {i.id: i for i in body.invoices}
    linked = {o.id: {'order': o, 'events': [], 'invoices': [], 'payments': [], 'receipts': []} for o in body.orders}
    unlinked = []
    def event(group, table, record, activity, on=None, field='date'):
        row = record.model_dump(mode='json')
        group['events'].append({'id': f'{prefix}:{table}:{record.id}:{field}', 'activity': activity,
            'date': str(on or record.date), 'table': table, 'record_id': record.id, 'date_field': field, 'record': row})
    for order in body.orders:
        group = linked[order.id]
        event(group, 'orders', order, 'order')
        for field, activity in (('approval_date', 'approval'), ('market_research_date', 'research')):
            if getattr(order, field): event(group, 'orders', order, activity, getattr(order, field), field)
    for inv in body.invoices:
        order = linked.get(inv.order_id)
        if not order or (order['order'].buyer_id, order['order'].supplier_id) != (inv.buyer_id, inv.supplier_id):
            unlinked.append(f'{prefix}:invoices:{inv.id}'); continue
        order['invoices'].append(inv)
        event(order, 'invoices', inv, {'issued': 'invoice', 'cancelled': 'cancelled_invoice', 'credit': 'credit'}[inv.status])
    for receipt in body.receipts:
        group = linked.get(receipt.order_id)
        if not group:
            unlinked.append(f'{prefix}:receipts:{receipt.id}'); continue
        group['receipts'].append(receipt)
        event(group, 'receipts', receipt, 'acceptance' if receipt.accepted else 'receipt_rejected')
    for payment in body.payments:
        inv = invoices.get(payment.invoice_id)
        group = linked.get(inv.order_id) if inv else None
        if not group or inv not in group['invoices']:
            unlinked.append(f'{prefix}:payments:{payment.id}'); continue
        group['payments'].append(payment)
        activity = ('payment_' + payment.status if payment.status != 'completed'
                    else {'settlement': 'settlement', 'advance': 'advance', 'unknown': 'payment_unknown'}[payment.kind])
        event(group, 'payments', payment, activity)
    rows = []
    for order_id, group in sorted(linked.items()):
        order = group['order']; events = sorted(group['events'], key=lambda e: (e['date'], e['id']))
        by_day = defaultdict(list)
        for e in events: by_day[e['date']].append(e)
        daily = [{'date': on, 'event_ids': [e['id'] for e in members],
                  'activities': dict(sorted(Counter(e['activity'] for e in members).items()))} for on, members in sorted(by_day.items())]
        counts = Counter(e['activity'] for e in events)
        dates = {a: [date for date in sorted({e['date'] for e in events if e['activity'] == a})] for a in counts}
        def gap(a, b):
            from datetime import date
            return (date.fromisoformat(b)-date.fromisoformat(a)).days
        first = lambda activity: dates.get(activity, [None])[0]
        last = lambda activity: dates.get(activity, [None])[-1]
        features = {'duration_days': gap(daily[0]['date'], daily[-1]['date']),
            'order_to_invoice_days': gap(str(order.date), first('invoice')) if first('invoice') else 0,
            'order_to_acceptance_days': gap(str(order.date), first('acceptance')) if first('acceptance') else 0,
            'order_to_settlement_days': gap(str(order.date), last('settlement')) if last('settlement') else 0,
            'acceptance_to_settlement_days': gap(last('acceptance'), last('settlement')) if last('acceptance') and last('settlement') else 0,
            'invoice_count': counts['invoice'], 'acceptance_count': counts['acceptance'], 'settlement_count': counts['settlement'],
            'has_acceptance': int(bool(counts['acceptance'])), 'repeat_count': sum(max(0, n-1) for n in counts.values()),
            'tied_day_count': sum(len(members)>1 for members in by_day.values())}
        complex_trace = order.status != 'active' or any(counts[a] for a in ('cancelled_invoice','credit','payment_reversed','advance','payment_unknown','receipt_rejected','payment_pending'))
        issued = [i for i in group['invoices'] if i.status == 'issued']
        currency_ok = all(i.currency == order.currency for i in issued) and all(p.currency == order.currency for p in group['payments'])
        closed = bool(issued) and currency_ok and all(sum((p.amount for p in group['payments'] if p.invoice_id == i.id and p.status == 'completed' and p.kind == 'settlement'), start=0) >= i.amount for i in issued)
        reasons = []
        if not body.receipts_complete or not body.payments_complete: reasons.append('incomplete_history')
        if complex_trace: reasons.append('complex_or_reversed_trace')
        if not closed: reasons.append('not_fully_settled')
        if any(not i.invoice_no for i in issued): reasons.append('missing_invoice_identity')
        if not currency_ok: reasons.append('mixed_currency')
        waits = []
        for left, right in zip(daily, daily[1:]):
            for a in left['activities']:
                for b in right['activities']:
                    waits.append({'from_activity': a, 'to_activity': b, 'days': gap(left['date'], right['date']),
                                  'from_event_ids': [e for e in left['event_ids'] if next(x for x in events if x['id']==e)['activity']==a],
                                  'to_event_ids': [e for e in right['event_ids'] if next(x for x in events if x['id']==e)['activity']==b]})
        rows.append({'id': f'process:{order_id}', 'order_id': order_id, 'buyer_id': order.buyer_id, 'method': order.method,
            'currency': order.currency, 'cohort': [order.buyer_id, order.method, order.currency],
            'start': daily[0]['date'], 'end': daily[-1]['date'], 'events': events, 'daily_groups': daily,
            'variant': [group['activities'] for group in daily], 'activity_counts': dict(sorted(counts.items())), 'waits': waits,
            'features': features, 'model_eligible': not reasons, 'model_exclusions': reasons,
            'rule_eligible': not complex_trace, 'history_complete': body.receipts_complete and body.payments_complete,
            'invoice_keys': sorted([list((i.buyer_id,i.supplier_id,i.invoice_no.casefold(),str(i.date.year))) for i in issued if i.invoice_no])})
    return rows, sorted(unlinked)


def rule_findings(rows, options):
    findings = []
    policies = [('order', 'invoice', options.order_before_invoice),
                ('acceptance', 'settlement', options.acceptance_before_settlement),
                ('invoice', 'settlement', options.invoice_before_settlement)]
    for row in rows:
        for before, after, enabled in policies:
            if not enabled: continue
            left = [e for e in row['events'] if e['activity']==before]
            right = [e for e in row['events'] if e['activity']==after]
            status = 'insufficient_evidence'
            reason = 'complex_trace' if not row['rule_eligible'] else 'missing_stage'
            if row['rule_eligible'] and right:
                if left:
                    if left[0]['date'] < right[0]['date']:
                        if before=='acceptance' and (len(left)>1 or len(right)>1):
                            reason='multiple_events_need_document_matching'
                        else: continue
                    elif left[0]['date'] > right[0]['date']: status, reason = 'review_candidate', 'reversed_first_stage_order'
                    else: reason = 'same_day_order_unknown'
                elif row['history_complete']: status, reason = 'review_candidate', 'missing_stage_in_declared_complete_history'
            elif row['rule_eligible'] and not right:
                continue  # No completed later stage to test; no normal verdict.
            findings.append({'id': f"{row['id']}:{before}_before_{after}", 'process_id': row['id'], 'origin': 'workflow_rule',
                'status': status, 'control': f'{before}_before_{after}', 'reason': reason,
                'title': f'{ACTIVITIES[before]} → {ACTIVITIES[after]} ilk kayıt sırası',
                'event_ids': [e['id'] for e in left+right], 'calculation': {'first_before': left[0]['date'] if left else None,
                'first_after': right[0]['date'] if right else None, 'day_precision_only': True},
                'basis': 'user_workflow_declaration', 'legal_verdict': 'not_determined'})
    return findings


def analyze(body: ReviewRequest, options: ProcessOptions, analysis_sha256, *, model_runtime='live'):
    if body.model_case is not None: raise ValueError('process_model_case_not_supported')
    rows, unlinked = traces(body)
    from .learning import learn
    learning = learn(body, rows, options, model_runtime=model_runtime)
    for row in rows:
        purged=next((p for p in learning['purged_processes'] if p['id']==row['id']),None)
        if purged:
            row['model_exclusions'].append(purged['reason'])
            row['model_eligible']=False
    findings = rule_findings(rows, options) + learning.pop('findings')
    value = {'version': VERSION, 'analysis_sha256': analysis_sha256, 'policy_sha256': policy_hash(),
        'input': options.model_dump(mode='json'), 'processes': rows, 'unlinked_record_ids': unlinked,
        'findings': findings, 'learning': learning, 'feature_names': FEATURES,
        'precision': 'calendar_day_partial_order', 'retrospective': True, 'legal_validation': False,
        'semantic_validation': False, 'real_precision': None, 'real_recall': None,
        'source_completeness_independently_verified': False, 'statistical_threshold_is_legal_deadline': False}
    if len(canonical(value).encode()) > 4 * 1024 * 1024: raise ValueError('process_review_size')
    value['review_sha256'] = digest(value)
    return value


def validate_review(value, body, analysis_sha256):
    if type(value) is not dict or value.get('version') != VERSION:
        raise ValueError('process_review_version')
    runtime='unavailable' if value.get('learning',{}).get('status')=='model_library_unavailable' else 'live'
    expected = analyze(ReviewRequest.model_validate(body), ProcessOptions.model_validate(value['input']), analysis_sha256, model_runtime=runtime)
    if canonical(value) != canonical(expected): raise ValueError('process_review_changed')
    return value


def current_input(result):
    """Reconstruct only explicitly stored header/line records for validation."""
    data={'context':result['context'],'exception_note':result.get('submitted_exception') or ''}
    for table in ('orders','invoices','payments','receipts','order_lines','invoice_lines','receipt_lines'):
        data[table]=[e['record'] for e in result['evidence'] if e['table']==table]
    for key,value in result['data_completeness'].items(): data[key+'_complete']=value
    request=ReviewRequest.model_validate(data)
    if digest(request.model_dump(mode='json',exclude={'provider'}))!=result['case_sha256']:
        raise ValueError('process_source_input_changed')
    return request
