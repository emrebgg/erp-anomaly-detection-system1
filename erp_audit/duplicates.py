"""Near-duplicate invoice matching: blocked candidate pairs, ERP features, a small GBDT.

Exact repeats (same buyer, supplier, case-folded number and year) are the engine's
`invoice_repeat` control. This matcher looks for the same document keyed twice with
a different spelling of its number (dropped prefix/zeros, transposed or OCR-confused
characters, separators), a VAT-inclusive amount or a rounding difference.
Look-alike normal pairs (monthly service bills, equal partial deliveries, catalogue
amounts) are what the features must separate; payment status is deliberately not a
feature, so the model cannot learn who got paid. Nor is a missing purchase order:
the generator only drops it on injected duplicates, so it would be a generator
artefact rather than an ERP signal (removed after review, see the v2 report).
"""
from collections import defaultdict
from datetime import date
import math
import re

import numpy as np

FEATURES = ['exact_no', 'norm_equal', 'digits_equal', 'edit_distance', 'similarity', 'transposition',
            'log_seq_gap', 'day_gap', 'amount_rel_diff', 'vat_ratio', 'same_order',
            'order_overbilled', 'extra_invoices', 'shape_breaks', 'log_same_amount']
MAX_DAY_GAP = 60
MAX_PAIRS = 250_000  # memory bound; a hospital-year yields about 400 candidate pairs


class PairLimit(ValueError):
    """Too many look-alike invoices to compare pairwise within the memory bound."""
VAT_RATIOS = (1.01, 1.10, 1.20)


def norm(number):
    """Upper-case alphanumerics with OCR-confusable letters mapped to digits."""
    text = re.sub(r'[^0-9A-Za-z]', '', number).upper()
    return text.translate(str.maketrans('OISBZ', '01582'))


def digits(number):
    value = ''.join(c for c in norm(number) if c.isdigit()).lstrip('0')
    return value


def shape(number):
    return re.sub(r'[0-9]', '9', re.sub(r'[A-Za-z]', 'A', number))


def tail_number(number):
    found = re.findall(r'\d+', norm(number))
    return int(found[-1][-9:]) if found else None


def damerau(a, b):
    """Optimal string alignment distance (adjacent transposition costs one)."""
    rows = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        rows[i][0] = i
    for j in range(len(b) + 1):
        rows[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            rows[i][j] = min(rows[i - 1][j] + 1, rows[i][j - 1] + 1, rows[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                rows[i][j] = min(rows[i][j], rows[i - 2][j - 2] + 1)
    return rows[-1][-1]


def numbers_related(a, b):
    """Matcher v2 gate: could two invoice numbers be one document keyed twice?

    Same normalised text (also after dropping leading zeros of digit runs), same digits (>= 4), one a prefix/suffix of the other (shorter >= 4), or one adjacent
    transposition. A single changed character is not enough: on real ledgers it is a sequential or period
    number (48627/48628, 05-2025/05-2026). Pre-registered in docs/benchmarks/matcher_v2/protocol.md.
    """
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    unzero = lambda t: re.sub(r'(?<![0-9])0+(?=[0-9])', '', t)
    da = digits(a)
    if na == nb or unzero(na) == unzero(nb) or (len(da) >= 4 and da == digits(b)) or _is_transposition(na, nb):
        return True
    short, long_ = sorted((na, nb), key=len)
    return len(short) >= 4 and (long_.startswith(short) or long_.endswith(short))


def letters(number):
    return re.sub(r'[^A-Z]', '', number.upper())


def numbers_related_v3(a, b, dense=lambda: False):
    """Matcher v3 gate (docs/benchmarks/matcher_v3/protocol.md): v2 with two rules narrowed.

    Same digits now also needs compatible letter parts (equal, one empty, or one a prefix/suffix of the other):
    CHARLES-2022/FRANKS-2022 and ...MAR24/...APR24 are different documents. An adjacent transposition no longer
    counts inside a dense numbering series (``dense()``), where it matches by chance.
    """
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    unzero = lambda t: re.sub(r'(?<![0-9])0+(?=[0-9])', '', t)
    if na == nb or unzero(na) == unzero(nb):
        return True
    la, lb = letters(a), letters(b)
    compatible = (la == lb or not la or not lb or la.startswith(lb) or lb.startswith(la)
                  or la.endswith(lb) or lb.endswith(la))
    da = digits(a)
    if len(da) >= 4 and da == digits(b) and compatible:
        return True
    short, long_ = sorted((na, nb), key=len)
    if len(short) >= 4 and (long_.startswith(short) or long_.endswith(short)):
        return True
    return _is_transposition(na, nb) and not dense()


def _is_transposition(a, b):
    if len(a) != len(b):
        return False
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]


class LedgerIndex:
    """Ledger-wide context used by pair features (no labels)."""

    def __init__(self, ledger):
        self.invoices = [i for i in ledger['invoices'] if i.get('status', 'issued') == 'issued' and i.get('invoice_no')]
        self.orders = {o['id']: o for o in ledger['orders']}
        self.by_order = defaultdict(list)
        for i in self.invoices:
            if i.get('order_id'):
                self.by_order[i['order_id']].append(i)
        self.receipts = defaultdict(int)
        for r in ledger['receipts']:
            if r.get('accepted'):
                self.receipts[r['order_id']] += 1
        self.series = defaultdict(list)
        for i in self.invoices:
            self.series[i['supplier_id']].append(i)
        self.shapes = defaultdict(lambda: defaultdict(int))
        self.amounts = defaultdict(int)
        for i in self.invoices:
            self.shapes[i['supplier_id']][shape(i['invoice_no'])] += 1
            self.amounts[(i['supplier_id'], i['amount'])] += 1

    def dense(self, x, y, days=3, span=100, others=3):
        """v3: does the supplier number densely around x (>= `others` further invoices within +-days, tail +-span)?"""
        tail = tail_number(x['invoice_no'])
        if tail is None:
            return False
        near = {date.fromisoformat(r['date']).toordinal() for r in (x, y)}
        count = 0
        for r in self.series[x['supplier_id']]:
            if r['id'] in (x['id'], y['id']):
                continue
            t = tail_number(r['invoice_no'])
            d = date.fromisoformat(r['date']).toordinal()
            if t is not None and abs(t - tail) <= span and any(abs(d - n) <= days for n in near):
                count += 1
                if count >= others:
                    return True
        return False

    def usual_shape(self, supplier):
        counts = self.shapes[supplier]
        return max(counts, key=counts.get) if counts else None

    def overbilled(self, order_id):
        order = self.orders.get(order_id)
        if not order:
            return 0.0
        billed = sum(float(i['amount']) for i in self.by_order[order_id])
        return billed / float(order['amount'])

    def extra_invoices(self, order_id):
        return len(self.by_order[order_id]) - self.receipts[order_id] if order_id in self.orders else 0


def candidate_pairs(ledger, index=None):
    """Blocked pairs: same buyer and supplier, issued, numbered, close in time and amount."""
    index = index or LedgerIndex(ledger)
    groups = defaultdict(list)
    for i in index.invoices:
        groups[(i['buyer_id'], i['supplier_id'], i.get('currency'))].append(i)
    pairs = []
    for rows in groups.values():
        rows = sorted(rows, key=lambda r: (r['date'], r['id']))
        days = [date.fromisoformat(r['date']).toordinal() for r in rows]
        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                if days[b] - days[a] > MAX_DAY_GAP:
                    break
                x, y = rows[a], rows[b]
                ax, ay = float(x['amount']), float(y['amount'])
                rel = abs(ax - ay) / max(ax, ay)
                ratio = max(ax, ay) / min(ax, ay)
                if rel <= 0.002 or abs(ax - ay) <= 1.0 or any(abs(ratio - v) <= 0.0015 for v in VAT_RATIOS) \
                        or norm(x['invoice_no']) == norm(y['invoice_no']):
                    pairs.append((x, y))
                    if len(pairs) > MAX_PAIRS:
                        raise PairLimit('Aynı tedarikçide çok sayıda aynı tutarlı fatura var; '
                                        'eşleştirme için defteri tedarikçi veya döneme göre bölün.')
    return pairs, index


def features(x, y, index):
    nx, ny = norm(x['invoice_no']), norm(y['invoice_no'])
    ax, ay = float(x['amount']), float(y['amount'])
    ratio = max(ax, ay) / min(ax, ay)
    tx, ty = tail_number(x['invoice_no']), tail_number(y['invoice_no'])
    distance = damerau(nx, ny)
    same_order = bool(x.get('order_id')) and x.get('order_id') == y.get('order_id')
    usual = index.usual_shape(x['supplier_id'])
    orders = {o for o in (x.get('order_id'), y.get('order_id')) if o}
    return [
        float(x['invoice_no'].casefold() == y['invoice_no'].casefold()),
        float(nx == ny),
        float(digits(x['invoice_no']) == digits(y['invoice_no'])),
        float(distance),
        1.0 - distance / max(len(nx), len(ny), 1),
        float(_is_transposition(nx, ny)),
        math.log1p(abs(tx - ty)) if tx is not None and ty is not None else -1.0,
        float(abs(date.fromisoformat(x['date']).toordinal() - date.fromisoformat(y['date']).toordinal())),
        abs(ax - ay) / max(ax, ay),
        float(any(abs(ratio - v) <= 0.0015 for v in VAT_RATIOS)),
        float(same_order),
        max((index.overbilled(o) for o in orders), default=0.0),
        float(max((index.extra_invoices(o) for o in orders), default=0)),
        float((shape(x['invoice_no']) != usual) + (shape(y['invoice_no']) != usual)),
        math.log1p(index.amounts[(x['supplier_id'], x['amount'])] + index.amounts[(y['supplier_id'], y['amount'])]),
    ]


def pair_matrix(ledger):
    pairs, index = candidate_pairs(ledger)
    matrix = np.array([features(x, y, index) for x, y in pairs], dtype=np.float64).reshape(-1, len(FEATURES))
    return pairs, matrix


def pair_labels(ledger, pairs):
    truth = {frozenset((d['first'], d['second'])) for d in ledger.get('labels', {}).get('duplicate_pairs', [])}
    return np.array([frozenset((x['id'], y['id'])) in truth for x, y in pairs], dtype=np.int8), truth
