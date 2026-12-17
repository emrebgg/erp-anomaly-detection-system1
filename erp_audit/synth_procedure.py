"""Inject direct-procurement file anomalies into a generated hospital-year (``synth.generate`` stays frozen).

The base generator gives every 22/d order both document references, declares the file complete and records no
approval or market-research dates. Per ledger, deterministic in the seed, from active 22/d orders that carry no
existing label:

Positives (labelled):

* ``missing_documents`` (the frozen pipeline's own label key since v4): one reference (approval or market
  research) emptied while the file stays declared complete. Added to the generator's own list.
* ``sequence_orders``: market research dated 1-10 days before the approval, both on or before the order date.

Look-alike normals (not labelled; an alert on any of them is a false positive):

* the same emptied reference on a file *not* declared complete (an incomplete export, not a missing document),
* approval and market research on the same day (order unknown without time of day),
* ordinary dated files: approval 1-10 days before market research, research on or before the order date.
"""
from copy import deepcopy
from datetime import date, timedelta
import random

from .synth import generate
from .synth_signals import _labelled

PER_TYPE = 6
NORMAL_DATED = 40
SALT = 104729


def inject(ledger, seed, per_type=PER_TYPE, normal_dated=NORMAL_DATED):
    ledger = deepcopy(ledger)
    rng = random.Random(seed * SALT)
    # Generator v2 (main, v4) already blanks references on some 22/d files and marks decoys incomplete:
    # those orders are left alone so one order never carries two injected stories.
    taken = _labelled(ledger) | {r['order'] for r in ledger['labels'].get('missing_documents', [])}
    pool = [o for o in ledger['orders'] if o['id'] not in taken and o.get('status', 'active') == 'active'
            and o.get('method') == 'direct_22d' and o['date'] >= '2025-01-15'
            and o.get('procurement_documents_complete', True)]
    picked = rng.sample(pool, 4 * per_type + normal_dated)
    chunks = [picked[k * per_type:(k + 1) * per_type] for k in range(4)] + [picked[4 * per_type:]]
    missing, incomplete, sequence, same_day, normal = chunks
    labels = {'sequence_orders': []}
    documents = list(ledger['labels'].get('missing_documents', []))

    def blank(order):
        field = rng.choice(('approval_reference', 'market_research_reference'))
        order[field] = ''
        return field

    for order in missing:
        field = blank(order)
        documents.append({'order': order['id'], 'kind': 'no_approval' if field == 'approval_reference' else 'no_market_research'})
    for order in incomplete:
        blank(order)
        order['procurement_documents_complete'] = False

    def dated(order, research_first):
        day = date.fromisoformat(order['date'])
        research = day - timedelta(days=rng.randint(0, 5))
        gap = timedelta(days=rng.randint(1, 10))
        approval = research + gap if research_first else research - gap
        if research_first and approval > day:  # keep both on or before the order date
            approval, research = day, day - gap
        order['approval_date'], order['market_research_date'] = approval.isoformat(), research.isoformat()

    for order in sequence:
        dated(order, research_first=True)
        labels['sequence_orders'].append({'order': order['id'],
                                          'days': (date.fromisoformat(order['approval_date'])
                                                   - date.fromisoformat(order['market_research_date'])).days})
    for order in same_day:
        day = (date.fromisoformat(order['date']) - timedelta(days=rng.randint(0, 5))).isoformat()
        order['approval_date'] = order['market_research_date'] = day
    for order in normal:
        dated(order, research_first=False)
    ledger['labels'] = {**ledger['labels'], **labels, 'missing_documents': documents}
    return ledger


def generate_with_procedure(seed, per_type=PER_TYPE):
    return inject(generate(seed), seed, per_type)
