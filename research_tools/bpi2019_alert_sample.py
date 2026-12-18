"""Draw a fixed random sample of real BPI 2019 alerts and dump each alert with its case event trace for manual review.

    python -m research_tools.bpi2019_alert_sample [--n 100] [--seed 961] [--mapping 2 --out FILE]
Writes docs/benchmarks/erp_audit_v1/bpi2019_alert_sample.json (alert + trace); review labels live in a separate file.
"""
import argparse
import json
import random
from pathlib import Path

from erp_audit import ingest_bpi
from erp_audit.detect import Matcher, scan
from erp_audit.legal_supplement import SupplementedCorpus

OUT = Path(__file__).resolve().parents[1] / 'docs/benchmarks/erp_audit_v1/bpi2019_alert_sample.json'


def case_of(alert):
    ref = (alert.get('invoices') or alert.get('orders') or [''])[0]
    return ref.split(':')[1] if ':' in ref else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=100)
    ap.add_argument('--seed', type=int, default=961)
    ap.add_argument('--mapping', type=int, choices=(1, 2, 3), default=1, help='importer mapping version')
    ap.add_argument('--out', default=str(OUT))
    args = ap.parse_args()
    cases, events = ingest_bpi.load()
    matcher, corpus = Matcher(), SupplementedCorpus()
    alerts = []
    for n, (ledger, _) in enumerate(ingest_bpi.convert(cases, events, mapping=args.mapping)):
        for a in scan(ledger, matcher, corpus)['alerts']:
            alerts.append({'ledger': n + 1, **{k: a[k] for k in ('id', 'type', 'date', 'supplier_id', 'risk_amount',
                                                                  'invoices', 'orders', 'payment')}})
    sample = random.Random(args.seed).sample(alerts, min(args.n, len(alerts)))
    info = cases.set_index('case_id').to_dict('index')
    ev = events.sort_values(['case_id', 'source_order']).groupby('case_id')
    safe = {ingest_bpi._id(c): c for c in cases.case_id}
    rows = []
    for a in sample:
        cid = safe.get(case_of(a))
        trace = [] if cid is None else [[str(r.timestamp)[:10], r.activity, r.cumulative_net]
                                        for r in ev.get_group(cid).itertuples(index=False)]
        c = info.get(cid, {})
        rows.append({**a, 'case_id': cid, 'item_type': c.get('item_type'), 'item_category': c.get('item_category'),
                     'goods_receipt_required': c.get('goods_receipt_required'),
                     'gr_based_invoice': c.get('gr_based_invoice'), 'document_type': c.get('document_type'), 'trace': trace})
    Path(args.out).write_text(json.dumps({'population_alerts': len(alerts), 'seed': args.seed, 'mapping': args.mapping, 'sample': rows},
                              ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    print(len(alerts), 'alerts; sampled', len(rows))


if __name__ == '__main__':
    main()
