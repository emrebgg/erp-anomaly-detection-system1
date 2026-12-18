"""Distribution shift: real BPI 2019 ledgers vs the synthetic hospital ledger (dev seeds 501-502 only).

    python -m research_tools.bpi2019_vs_synth   -> docs/benchmarks/erp_audit_v1/bpi2019_vs_synth.json
"""
from collections import Counter
import json
from pathlib import Path

import numpy as np

from erp_audit import ingest_bpi, synth

OUT = Path(__file__).resolve().parents[1] / 'docs/benchmarks/erp_audit_v1/bpi2019_vs_synth.json'


def profile(ledgers):
    inv = [i for l in ledgers for i in l['invoices']]
    amounts = np.array([i['amount'] for i in inv], dtype=float)
    per_sup = np.array(list(Counter(i['supplier_id'] for i in inv).values()))
    top = np.sort(per_sup)[::-1]
    pays = Counter(p['invoice_id'] for l in ledgers for p in l['payments'])
    orders = [o for l in ledgers for o in l['orders']]
    rec = Counter(r['order_id'] for l in ledgers for r in l['receipts'])
    return {'invoices': len(inv), 'suppliers': len(per_sup),
            'amount_quantiles': {q: round(float(np.quantile(amounts, q / 100)), 2) for q in (1, 25, 50, 75, 99)},
            'invoices_per_supplier_median': float(np.median(per_sup)),
            'top10_supplier_invoice_share': round(float(top[:10].sum() / top.sum()), 4),
            'invoices_with_no_number': round(sum(not i.get('invoice_no') for i in inv) / len(inv), 4),
            'invoices_paid_more_than_once': round(sum(v > 1 for v in pays.values()) / max(1, len(pays)), 4),
            'orders_with_receipt': round(sum(o['id'] in rec for o in orders) / max(1, len(orders)), 4),
            'orders_with_method': round(sum(o.get('method') not in (None, 'unknown') for o in orders) / max(1, len(orders)), 4)}


def main():
    real = [l for l, _ in ingest_bpi.convert(*ingest_bpi.load())]
    syn = [synth.generate(s) for s in (501, 502)]
    out = {'real_bpi2019': profile(real), 'synthetic_dev_501_502': profile(syn),
           'note': 'Etiketsiz dağılım karşılaştırması; isabet ölçümü değildir. Sentetikte yalnız geliştirme tohumları.'}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
