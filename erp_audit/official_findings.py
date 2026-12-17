"""Provision match against official audit findings (Sayıştay chamber decisions).

Pre-registered protocol: ``docs/benchmarks/official_findings_v1/protocol.md``. Each official decision is
turned into a small structured case (``event`` below), the unchanged engine (``procurement_legal.engine``)
runs on it with ``SupplementedCorpus``, and the provisions it attaches are compared with the provisions the
decision itself cites (``gold``). No LLM is used for the measurement; ``llm`` only prepares/runs the local
step on a machine with Ollama.

Amounts in Sayıştay texts are redacted ("… TL"), so amounts are placeholders that keep only the relation the
decision states (two payments of one invoice, paid quantity above delivered quantity, above the 22/d limit).

    python -m erp_audit.official_findings run   # K1 + K2, writes results.json (no network, no LLM)
    python -m erp_audit.official_findings llm   # local only: needs Ollama + gemma model
"""
import argparse
import json
import random
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / 'docs/benchmarks/official_findings_v1'
FINDINGS = BENCH / 'findings.json'
RESULTS = BENCH / 'results.json'
LLM_RESULTS = BENCH / 'llm_results.json'
BOOTSTRAP_SEED = 20261217
BOOTSTRAP_ROUNDS = 2000

# Fixed in the protocol before the run.
SOURCE_KEYS = {
    'TR-213-230': '213:230', 'TR-5018-33': '5018:33', 'TR-5018-71': '5018:71', 'TR-4734-5': '4734:5',
    'TR-4734-22F': '4734:22', 'TR-LIMIT-22D': '4734:22', 'TR-DT-14': 'DTT:14', 'TR-DT-4': 'DTT:4',
    'TR-GOODS-ACCEPTANCE': 'MDMK:*', 'TR-GOODS-COMMITTEE-6': 'MDMK:*', 'TR-GOODS-COMMITTEE-7B': 'MDMK:*',
}
COVERABLE = frozenset(SOURCE_KEYS.values())
BASE = Decimal('100000.00')


def norm_gold(keys):
    """Gold keys at article level; any article of the goods-acceptance regulation counts as ``MDMK:*``."""
    return sorted({'MDMK:*' if k.startswith('MDMK:') else k for k in keys})


def _d(value, shift):
    day = date.fromisoformat(value)
    if shift is None:
        return day
    return date(shift, day.month, min(day.day, 28 if day.month == 2 else day.day))


def build_case(item, shift=None):
    """ReviewRequest dict for one finding; ``None`` when the event has no ledger representation."""
    ev = item['event']
    if ev['kind'] == 'none':
        return None
    day = _d(ev['date'], shift)
    buyer, supplier = 'IDARE-1', 'YUKLENICI-1'
    inst = 'public_hospital' if ev.get('hospital') else 'public_entity'
    audit = max(date.fromisoformat(item['source']['decision_date']), day + timedelta(days=400))
    ctx = {'country': 'TR', 'institution_type': inst, 'procurement_scope': 'included', 'budget_scope': 'included',
           'acceptance_scope': 'included' if ev.get('goods_tender') else 'unknown',
           'acceptance_scope_reference': 'Sayıştay kararı: ihale sonucu mal alımı' if ev.get('goods_tender') else '',
           'scope_reference': f"Sayıştay Daire kararı {item['id']}", 'audit_date': str(audit),
           'data_origin': 'user_supplied'}
    method = ev.get('method', 'unknown')
    order = {'id': 'O1', 'buyer_id': buyer, 'supplier_id': supplier, 'date': str(day - timedelta(days=20)),
             'amount': str(BASE), 'currency': 'TRY', 'method': method}
    body = {'context': ctx, 'orders': [], 'invoices': [], 'payments': [], 'receipts': [],
            'receipts_complete': False, 'payments_complete': False, 'provider': 'template'}
    inv = {'id': 'I1', 'buyer_id': buyer, 'supplier_id': supplier, 'invoice_no': 'F-0001',
           'date': str(day - timedelta(days=5)), 'amount': str(BASE), 'currency': 'TRY', 'order_id': 'O1'}
    pay = {'id': 'P1', 'invoice_id': 'I1', 'date': str(day), 'amount': str(BASE), 'currency': 'TRY',
           'bank_reference': 'B1', 'status': 'completed', 'kind': 'settlement'}
    kind = ev['kind']
    if kind == 'duplicate_payment':
        body.update(orders=[order], invoices=[inv], payments_complete=True,
                    payments=[pay, {**pay, 'id': 'P2', 'bank_reference': 'B2', 'date': str(day + timedelta(days=ev.get('gap_days', 30)))}])
    elif kind == 'duplicate_invoice':
        body.update(orders=[order], invoices=[inv, {**inv, 'id': 'I2'}],
                    payments=[pay, {**pay, 'id': 'P2', 'invoice_id': 'I2', 'bank_reference': 'B2'}], payments_complete=True)
    elif kind == 'quantity_overpayment':
        # Paid quantity above the accepted quantity: invoice line > receipt line on one order line.
        paid, accepted = Decimal(str(ev['paid_qty'])), Decimal(str(ev['accepted_qty']))
        ordered = Decimal(str(ev.get('ordered_qty', ev['paid_qty'])))
        price = (BASE / paid).quantize(Decimal('0.000001'))
        receipt = {'id': 'R1', 'order_id': 'O1', 'date': str(day - timedelta(days=10)), 'accepted': True}
        body.update(orders=[order], invoices=[inv], payments=[pay], receipts=[receipt], receipts_complete=True,
                    payments_complete=True, order_lines_complete=True, invoice_lines_complete=True, receipt_lines_complete=True,
                    order_lines=[{'id': 'OL1', 'order_id': 'O1', 'product_id': 'K1', 'unit': ev.get('unit', 'adet'),
                                  'quantity': str(ordered), 'unit_price': str(price), 'currency': 'TRY'}],
                    invoice_lines=[{'id': 'IL1', 'invoice_id': 'I1', 'order_line_id': 'OL1', 'product_id': 'K1',
                                    'unit': ev.get('unit', 'adet'), 'quantity': str(paid), 'unit_price': str(price), 'currency': 'TRY'}],
                    receipt_lines=[{'id': 'RL1', 'receipt_id': 'R1', 'order_line_id': 'OL1', 'product_id': 'K1',
                                    'unit': ev.get('unit', 'adet'), 'quantity': str(accepted)}])
    elif kind == 'payment_before_acceptance':
        receipts = []
        if ev.get('recorded_acceptance'):  # the ledger shows an acceptance that the decision found untrue
            receipts = [{'id': 'R1', 'order_id': 'O1', 'date': str(day - timedelta(days=3)), 'accepted': True}]
        body.update(orders=[order], invoices=[inv], payments=[pay], receipts=receipts, receipts_complete=True,
                    payments_complete=True)
    elif kind in ('limit', 'split', 'dt_documents', 'dt_sequence'):
        loc = ev.get('location', 'other')
        common = {'method': 'direct_22d', 'vat_basis': 'excluding_vat', 'limit_location': loc,
                  'limit_location_reference': f"Sayıştay kararı {item['id']}: idare konumu ({loc})",
                  'direct_22d_branch': 'monetary', 'special_limit_review': 'standard',
                  'limit_basis_reference': 'Sayıştay kararı: standart limit, KDV hariç tutar',
                  'approval_reference': 'ONAY-1', 'market_research_reference': 'PFA-1',
                  'procurement_documents_complete': True, 'need_id': 'IHTIYAC-1'}
        amount = BASE
        if kind == 'limit':
            amount = _limit_amount(day, loc) * Decimal('1.2')
        rows = []
        n = ev.get('n', 1)
        part = None
        if kind == 'split':
            # Each part below the limit; the total above it unless the decision says otherwise.
            limit = _limit_amount(day, loc)
            share = Decimal('0.9') if ev.get('total_above', True) else Decimal('0.9') / n
            part = (limit * share).quantize(Decimal('0.01'))
        for i in range(n):
            row = {**order, **common, 'id': f'O{i + 1}', 'date': str(day + timedelta(days=i * ev.get('gap_days', 30))),
                   'amount': str((part or amount).quantize(Decimal('0.01')))}
            if not ev.get('same_need', True):
                row['need_id'] = f'IHTIYAC-{i + 1}'
            if kind == 'dt_documents':
                if 'approval' in ev.get('missing', []):
                    row['approval_reference'] = ''
                if 'market_research' in ev.get('missing', []):
                    row['market_research_reference'] = ''
            if kind == 'dt_sequence':
                row['approval_date'] = str(day)
                row['market_research_date'] = str(day - timedelta(days=2))
            rows.append(row)
        body.update(orders=rows)
    else:
        raise ValueError(f'unknown event kind: {kind}')
    return body


def _limit_amount(day, location):
    from .legal_supplement import SupplementedCorpus
    found = SupplementedCorpus().limit(day, location if location != 'unknown' else 'other')
    return Decimal(found['amount']) if found['status'] == 'verified' else Decimal('1000000.00')


def system_keys(item, corpus, shift=None):
    from procurement_legal.engine import analyze
    from procurement_legal.schemas import ReviewRequest
    from procurement_rag.rationales_v3 import packet
    body = build_case(item, shift)
    row = {'id': item['id'], 'stratum': item['stratum'], 'representable': body is not None,
           'all_keys': [], 'candidate_keys': [], 'packet_keys': [], 'findings': []}
    if body is None:
        return row
    result = analyze(ReviewRequest.model_validate(deepcopy(body)), corpus=corpus)
    keys, cand, pk = set(), set(), set()
    for f in result['findings']:
        sids = [r['source_id'] for r in f['legal_references']]
        ks = {SOURCE_KEYS[s] for s in sids if s in SOURCE_KEYS}
        keys |= ks
        if f['status'] == 'review_candidate':
            cand |= ks
        ctx = packet(result, f['id'], corpus)
        psids = [s['source_id'] for s in ctx.get('sources', [])]
        pk |= {SOURCE_KEYS[s] for s in psids if s in SOURCE_KEYS}
        row['findings'].append({'control': f['control'], 'status': f['status'], 'source_ids': sids,
                                'temporal': {r['source_id']: r['applicability']['temporal_status'] for r in f['legal_references']},
                                'packet_source_ids': psids, 'abstention_reason': ctx.get('abstention_reason')})
    row.update(all_keys=sorted(keys), candidate_keys=sorted(cand), packet_keys=sorted(pk))
    return row


def score(pairs):
    """pairs: list of (system set, gold set). Micro P/R/F1, hit@1 and counts."""
    tp = sum(len(s & g) for s, g in pairs)
    fp = sum(len(s - g) for s, g in pairs)
    fn = sum(len(g - s) for s, g in pairs)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    hit = sum(1 for s, g in pairs if s & g) / len(pairs) if pairs else None
    return {'cases': len(pairs), 'tp': tp, 'fp': fp, 'fn': fn, 'precision': p, 'recall': r, 'f1': f1, 'hit_at_1': hit}


def bootstrap(pairs, rounds=BOOTSTRAP_ROUNDS, seed=BOOTSTRAP_SEED):
    rng = random.Random(seed)
    stats = {'precision': [], 'recall': [], 'f1': [], 'hit_at_1': []}
    for _ in range(rounds):
        sample = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        s = score(sample)
        for k in stats:
            if s[k] is not None:
                stats[k].append(s[k])
    ci = {}
    for k, v in stats.items():
        v.sort()
        ci[k] = [v[int(0.025 * len(v))], v[min(len(v) - 1, int(0.975 * len(v)))]] if v else None
    return ci


def evaluate(items, rows, field):
    by_id = {r['id']: r for r in rows}
    out = {}
    groups = {'all': items, **{s: [i for i in items if i['stratum'] == s] for s in sorted({i['stratum'] for i in items})}}
    for name, group in groups.items():
        pairs = [(set(by_id[i['id']][field]), set(norm_gold(i['gold']))) for i in group]
        cover = [(s, g & COVERABLE) for s, g in pairs]
        res = score(pairs)
        res['coverable_recall'] = score([p for p in cover if p[1]])['recall'] if any(g for _, g in cover) else None
        res['cases_with_coverable_gold'] = sum(1 for _, g in cover if g)
        if name == 'all':
            res['ci95'] = bootstrap(pairs)
        out[name] = res
    return out


def citation_lists(items, rows, field):
    by_id = {r['id']: r for r in rows}
    missed, extra = {}, {}
    for i in items:
        s, g = set(by_id[i['id']][field]), set(norm_gold(i['gold']))
        for k in g - s:
            missed.setdefault(k, []).append(i['id'])
        for k in s - g:
            extra.setdefault(k, []).append(i['id'])
    return {'missed': dict(sorted(missed.items(), key=lambda kv: -len(kv[1]))),
            'extra': dict(sorted(extra.items(), key=lambda kv: -len(kv[1])))}


def run(path=FINDINGS, out=RESULTS):
    from .legal_supplement import SupplementedCorpus
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    items = data['included']
    corpus = SupplementedCorpus()
    report = {'protocol': 'docs/benchmarks/official_findings_v1/protocol.md', 'findings_file': str(Path(path).name),
              'source_key_map': SOURCE_KEYS, 'legal_validation': False, 'semantic_validation': False,
              'expert_evaluation_performed': False, 'llm_used': False, 'runs': {}}
    for name, shift in (('K1_actual_dates', None), ('K2_dates_shifted_to_2025', 2025)):
        rows = [system_keys(i, corpus, shift) for i in items]
        report['runs'][name] = {
            'rows': rows,
            'metrics': {f: evaluate(items, rows, f) for f in ('all_keys', 'candidate_keys', 'packet_keys')},
            'citations': {f: citation_lists(items, rows, f) for f in ('all_keys', 'packet_keys')},
        }
    Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n', encoding='utf-8')
    return report


# ---- local LLM step (not run in the cloud) -------------------------------------------------------------
LAW_KEYS = (('5018', '5018'), ('4734', '4734'), ('4735', '4735'), ('213', '213'))


def prose_keys(output):
    """Law:article pairs named in a draft's prose (surface pattern; same patterns as prose_audit).

    Each article goes to the nearest law number before it (else the first one after it)."""
    from .prose_audit import ARTICLE, LAW_NUMBER, _texts
    keys = set()
    for _, text in _texts(output or {}):
        if not isinstance(text, str):
            continue
        laws = [(m.start(), m.group(1)) for m in LAW_NUMBER.finditer(text)]
        for m in ARTICLE.finditer(text):
            art = m.group(1) or m.group(2)
            before = [n for pos, n in laws if pos < m.start()]
            law = before[-1] if before else (laws[0][1] if laws else None)
            if law:
                keys.add(f'{law}:{int(art)}')
    return sorted(keys)


def llm(path=FINDINGS, out=LLM_RESULTS, client_factory=None, prompt=None):
    from procurement_legal.engine import analyze
    from procurement_legal.schemas import ReviewRequest
    from .legal_supplement import SupplementedCorpus
    from . import prose_audit, prose_lint, rationale
    from .llm_eval import attempt_with_provider
    if client_factory is None:
        from .llm_eval import _client
        client_factory = _client()
    prompt = prompt or rationale.DEFAULT_PROMPT
    corpus = SupplementedCorpus()
    items = json.loads(Path(path).read_text(encoding='utf-8'))['included']
    rows = []
    for item in items:
        body = build_case(item)
        if body is None:
            rows.append({'id': item['id'], 'status': 'not_representable'})
            continue
        result = analyze(ReviewRequest.model_validate(deepcopy(body)), corpus=corpus)
        for f in result['findings']:
            if f['status'] != 'review_candidate':
                continue
            attempt, retries = attempt_with_provider(
                lambda: rationale.generate(result, f['id'], client_factory, corpus=corpus, prompt=prompt))
            output = attempt.get('output')
            gold = set(norm_gold(item['gold']))
            named = set(prose_keys(output))
            rows.append({'id': item['id'], 'finding': f['id'], 'control': f['control'], 'status': attempt['status'],
                         'failure_code': attempt.get('failure_code'), 'provider_retries': retries,
                         'cited_source_ids': sorted({s for c in (output or {}).get('connections', []) for s in c.get('source_ids', [])}),
                         'prose_keys': sorted(named), 'prose_keys_in_gold': sorted(named & gold),
                         'prose_keys_not_in_gold': sorted(named - gold),
                         'prose_audit': prose_audit.audit(output, supplier_ids=['YUKLENICI-1'], buyer_ids=['IDARE-1']) if output else [],
                         'prose_lint': prose_lint.lint(output, ['YUKLENICI-1'], ['IDARE-1']) if output else [],
                         'output': output})
    report = {'protocol': 'docs/benchmarks/official_findings_v1/protocol.md', 'prompt': prompt, 'rows': rows,
              'legal_validation': False, 'semantic_validation': False, 'expert_evaluation_performed': False}
    Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n', encoding='utf-8')
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('command', choices=('run', 'llm'))
    ap.add_argument('--findings', default=str(FINDINGS))
    ap.add_argument('--out')
    args = ap.parse_args(argv)
    if args.command == 'run':
        rep = run(args.findings, args.out or RESULTS)
        for name, r in rep['runs'].items():
            m = r['metrics']['all_keys']['all']
            print(name, {k: m[k] for k in ('cases', 'tp', 'fp', 'fn', 'precision', 'recall', 'hit_at_1', 'coverable_recall')})
    else:
        rep = llm(args.findings, args.out or LLM_RESULTS)
        print(len(rep['rows']), 'rows')


if __name__ == '__main__':
    main()
