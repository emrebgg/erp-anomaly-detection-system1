"""Synthetic Turkish public-hospital procure-to-pay ledger with injected, labelled anomalies.

The generator is ours: every label is written at injection time, never read back
from a detector. It is a controlled stress test with deliberate look-alike normal
records (monthly service invoices, equal partial deliveries, catalogue amounts,
cancel-and-reissue, instalments, advances, reversals, urgent top-up orders), not
real institution data.
"""
from datetime import date, timedelta

import numpy as np

YEAR = 2025
START = date(2025, 1, 1)
END = date(2025, 12, 31)
AUDIT_DATE = date(2026, 1, 31)
# 2025 metropolitan standard 22/d limit as resolved from the verified corpus
# (procurement_legal Corpus.limit). The engine resolves it again at review time.
LIMIT_22D = 800366         # metropolitan 22/d limit, 2025/1 tebliğ, from 2025-02-01
LIMIT_22D_2024 = 622756    # metropolitan 22/d limit, 2024/1 tebliğ, until 2025-01-31


def limit_on(day):
    """Metropolitan 22/d limit in force on ``day`` (labels follow the dated law)."""
    return LIMIT_22D_2024 if day < date(2025, 2, 1) else LIMIT_22D
LETTERS = 'ABCDEFGHJKLMNPRSTUVYZ'
OCR = {'0': 'O', 'O': '0', '1': 'I', 'I': '1', '5': 'S', 'S': '5', '8': 'B', 'B': '8', '2': 'Z', 'Z': '2'}
TYPOS = ('exact', 'case', 'strip_prefix', 'strip_zeros', 'transpose', 'ocr', 'separator', 'digit')
TYPO_WEIGHTS = (0.22, 0.06, 0.13, 0.13, 0.14, 0.12, 0.10, 0.10)


def _money(value):
    return f'{value:.2f}'


class _Builder:
    def __init__(self, seed, n_service=18, n_goods=120):
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.buyer = f'HASTANE-{seed}'
        self.orders, self.invoices, self.receipts, self.payments = [], [], [], []
        self.labels = {'duplicate_pairs': [], 'overpayment_invoices': [], 'early_payments': [],
                       'split_orders': [], 'limit_orders': [], 'missing_documents': [], 'research_before_approval': []}
        self.ids = {'O': 0, 'I': 0, 'R': 0, 'P': 0, 'N': 0, 'B': 0}
        self.suppliers = [self._supplier(k, 'service' if k < n_service else 'goods') for k in range(n_service + n_goods)]

    # -- identities ---------------------------------------------------------
    def _id(self, kind):
        self.ids[kind] += 1
        return f'{kind}{self.seed % 1000:03d}-{self.ids[kind]:06d}'

    def _bank(self):
        self.ids['B'] += 1
        return f'TR{self.seed % 1000:03d}B{self.ids["B"]:08d}'

    def _supplier(self, k, kind):
        r = self.rng
        style = str(r.choice(['efatura', 'legacy', 'slash'], p=[0.7, 0.15, 0.15]))
        small = kind == 'service' and r.random() < 0.6
        return {'id': f'TED-{k + 1:04d}', 'kind': kind, 'style': style,
                'prefix': ''.join(r.choice(list(LETTERS), 3)), 'letter': str(r.choice(list(LETTERS))),
                'seq': int(r.integers(1, 5000)), 'step': (1, 3) if small else (1, 60),
                'catalogue': [round(float(r.lognormal(9.6, 0.8)), 2) for _ in range(3)],
                'needs': []}

    def _number(self, s, seq):
        if s['style'] == 'efatura':
            return f"{s['prefix']}{YEAR}{seq:09d}"
        if s['style'] == 'legacy':
            return f"{s['letter']}-{seq:06d}"
        return f'{YEAR}/{seq:05d}'

    def _next_number(self, s):
        s['seq'] += int(self.rng.integers(s['step'][0], s['step'][1] + 1))
        return self._number(s, s['seq']), s['seq']

    # -- records ------------------------------------------------------------
    def _order(self, s, on, amount, method, need):
        row = {'id': self._id('O'), 'buyer_id': self.buyer, 'supplier_id': s['id'], 'date': on.isoformat(),
               'amount': _money(amount), 'currency': 'TRY', 'need_id': need, 'method': method}
        if method == 'direct_22d':
            row.update(vat_basis='excluding_vat', limit_location='metropolitan',
                       limit_location_reference='Sentetik: kurum büyükşehir sınırında',
                       direct_22d_branch='monetary', special_limit_review='standard',
                       limit_basis_reference='Sentetik: standart limit, KDV hariç tutar',
                       approval_reference=f'ONAY-{row["id"]}', market_research_reference=f'PFA-{row["id"]}',
                       procurement_documents_complete=True)
        self.orders.append(row)
        return row

    def _invoice(self, s, on, amount, order_id, number=None, status='issued'):
        if number is None:
            number, _ = self._next_number(s)
        row = {'id': self._id('I'), 'buyer_id': self.buyer, 'supplier_id': s['id'], 'invoice_no': number,
               'date': on.isoformat(), 'amount': _money(amount), 'currency': 'TRY', 'order_id': order_id, 'status': status}
        self.invoices.append(row)
        return row

    def _receipt(self, order_id, on):
        row = {'id': self._id('R'), 'order_id': order_id, 'date': on.isoformat(), 'accepted': True}
        self.receipts.append(row)
        return row

    def _payment(self, invoice_id, on, amount, kind='settlement', status='completed'):
        if on > AUDIT_DATE:
            return None
        row = {'id': self._id('P'), 'invoice_id': invoice_id, 'date': on.isoformat(), 'amount': _money(amount),
               'currency': 'TRY', 'bank_reference': self._bank(), 'status': status, 'kind': kind}
        self.payments.append(row)
        return row

    def _pay(self, invoice, accepted_on):
        """Ordinary settlement of one invoice, with look-alike normal variants."""
        r = self.rng
        inv_date = date.fromisoformat(invoice['date'])
        amount = float(invoice['amount'])
        base = max(inv_date, accepted_on) + timedelta(days=int(r.integers(7, 46)))
        u = r.random()
        if u < 0.08:      # instalments: sum equals the invoice, never above
            first = round(amount * float(r.uniform(0.3, 0.7)), 2)
            self._payment(invoice['id'], base, first)
            self._payment(invoice['id'], base + timedelta(days=int(r.integers(5, 30))), round(amount - first, 2))
        elif u < 0.11:    # documented advance before acceptance
            self._payment(invoice['id'], max(inv_date, accepted_on - timedelta(days=int(r.integers(1, 5)))), amount, kind='advance')
        elif u < 0.12:    # reversed then paid again
            self._payment(invoice['id'], base, amount, status='reversed')
            self._payment(invoice['id'], base + timedelta(days=int(r.integers(1, 10))), amount)
        elif u < 0.14:    # same-day acceptance and payment: order cannot be resolved without time
            self._payment(invoice['id'], max(inv_date, accepted_on), amount)
        else:
            self._payment(invoice['id'], base, amount)

    def _day(self, low=START, high=END):
        return low + timedelta(days=int(self.rng.integers(0, (high - low).days + 1)))

    # -- normal activity ------------------------------------------------------
    def services(self):
        r = self.rng
        for s in (x for x in self.suppliers if x['kind'] == 'service'):
            monthly = round(float(r.lognormal(11.0, 0.5)), 2)
            varying = r.random() < 0.15
            need = f'HIZ-{s["id"]}'
            order = self._order(s, date(2025, 1, 2), monthly * 12, 'open', need)
            for month in range(1, 13):
                on = date(YEAR, month, int(r.integers(1, 6)))
                amount = round(monthly * float(r.uniform(0.9, 1.1)), 2) if varying else monthly
                invoice = self._invoice(s, on, amount, order['id'])
                accepted = on - timedelta(days=int(r.integers(0, 3)))
                self._receipt(order['id'], accepted)
                self._pay(invoice, accepted)

    def goods(self):
        r = self.rng
        for s in (x for x in self.suppliers if x['kind'] == 'goods'):
            for _ in range(int(r.poisson(14))):
                on = self._day(START, date(2025, 12, 10))
                direct = r.random() < 0.8
                if r.random() < 0.12:
                    amount = float(r.choice(s['catalogue']))
                elif direct:
                    amount = float(np.clip(r.lognormal(10.6, 1.0), 1000, 700000))
                else:
                    amount = float(r.uniform(300000, 4000000))
                amount = round(amount, 2)
                need = None
                if direct and s['needs'] and r.random() < 0.25:
                    # Replenishment of a known consumable need: usually weeks apart,
                    # occasionally an urgent top-up within a few days (normal, yet
                    # close enough for the engine's 7-day split heuristic).
                    need, last = s['needs'][int(r.integers(0, len(s['needs'])))]
                    gap = int(r.integers(2, 7)) if r.random() < 0.08 else int(r.integers(20, 45))
                    on = min(last + timedelta(days=gap), date(2025, 12, 10))
                    if (on - last).days < 2:
                        need = None
                if need is None:
                    self.ids['N'] += 1
                    need = f'IHT-{self.ids["N"]:05d}'
                    if direct and r.random() < 0.3:
                        s['needs'].append((need, on))
                s['needs'] = [(n, on if n == need else d) for n, d in s['needs']]
                if direct:  # normal direct purchases stay under the limit in force that day
                    amount = round(min(amount, 0.875 * limit_on(on)), 2)
                order = self._order(s, on, amount, 'direct_22d' if direct else 'open', need)
                self._deliver(s, order)

    def _deliver(self, s, order, partial=None):
        r = self.rng
        on, amount = date.fromisoformat(order['date']), float(order['amount'])
        partial = r.random() < 0.18 if partial is None else partial
        if partial:
            share = 0.5 if r.random() < 0.35 else float(r.uniform(0.3, 0.7))
            first = round(amount * share, 2)
            parts = [first, round(amount - first, 2)]
        else:
            parts = [amount]
        day = on + timedelta(days=int(r.integers(3, 26)))
        for part in parts:
            day = min(day, END)
            accepted = day + timedelta(days=int(r.integers(-2, 4)))
            accepted = max(accepted, on)
            if r.random() < 0.015:
                # Cancelled and re-issued under a new number: one live invoice.
                self._invoice(s, day, part, order['id'], status='cancelled')
                day = min(day + timedelta(days=int(r.integers(1, 10))), END)
            invoice = self._invoice(s, day, part, order['id'])
            self._receipt(order['id'], accepted)
            self._pay(invoice, accepted)
            day = day + timedelta(days=int(r.integers(2, 21)))

    # -- injected anomalies ---------------------------------------------------
    def _typo(self, s, number, seq):
        r = self.rng
        kind = str(r.choice(TYPOS, p=TYPO_WEIGHTS))
        out = number
        if kind == 'case':
            out = number.lower() if any(c.isalpha() for c in number) else number
        elif kind == 'strip_prefix':
            out = number[3:] if s['style'] == 'efatura' else number[2:] if s['style'] == 'legacy' else number[5:]
        elif kind == 'strip_zeros':
            out = (f"{s['prefix']}{YEAR}{seq}" if s['style'] == 'efatura' else f"{s['letter']}-{seq}"
                   if s['style'] == 'legacy' else f'{YEAR}/{seq}')
        elif kind == 'transpose':
            digits = [i for i in range(len(number) - 5, len(number) - 1) if number[i] != number[i + 1]
                      and number[i].isdigit() and number[i + 1].isdigit()]
            if digits:
                i = int(r.choice(digits))
                out = number[:i] + number[i + 1] + number[i] + number[i + 2:]
        elif kind == 'ocr':
            spots = [i for i, c in enumerate(number) if c in OCR]
            if spots:
                i = int(r.choice(spots))
                out = number[:i] + OCR[number[i]] + number[i + 1:]
        elif kind == 'separator':
            cut = 3 if s['style'] == 'efatura' else 2 if s['style'] == 'legacy' else 5
            out = number[:cut] + str(r.choice(['-', ' ', '/'])) + number[cut:]
        elif kind == 'digit':
            i = len(number) - 1 - int(r.integers(0, 3))
            d = int(number[i])
            out = number[:i] + str((d + (1 if d < 9 and r.random() < 0.5 else -1)) % 10) + number[i + 1:]
        if out == number and kind not in ('exact',):
            kind = 'exact'
        return out, kind

    def duplicates(self, rate=0.012):
        r = self.rng
        pool = [i for i in self.invoices if i['status'] == 'issued' and i['date'] <= '2025-12-15']
        chosen = r.choice(len(pool), size=max(1, int(round(rate * len(pool)))), replace=False)
        suppliers = {s['id']: s for s in self.suppliers}
        for k in chosen:
            x = pool[int(k)]
            s = suppliers[x['supplier_id']]
            seq = int(''.join(c for c in x['invoice_no'][-9:] if c.isdigit()) or 0) if s['style'] == 'efatura' else \
                int(x['invoice_no'].split('-')[-1].split('/')[-1])
            number, kind = self._typo(s, x['invoice_no'], seq)
            u = r.random()
            delta = int(r.integers(0, 8)) if u < 0.7 else int(r.integers(8, 21)) if u < 0.9 else int(r.integers(21, 41))
            if r.random() < 0.1:
                delta = -int(r.integers(1, 4))
            on = min(max(date.fromisoformat(x['date']) + timedelta(days=delta), START), END)
            amount = float(x['amount'])
            v = r.random()
            amount_kind = 'same'
            if v < 0.12:
                amount, amount_kind = round(amount * float(r.choice([1.20, 1.10, 1.01])), 2), 'vat'
            elif v < 0.25:
                amount, amount_kind = round(amount + float(r.choice([-1, 1])) * float(r.choice([0.01, 0.1, 1.0])), 2), 'rounding'
            order_id = x['order_id'] if r.random() < 0.8 else None
            y = self._invoice(s, on, amount, order_id, number=number)
            if r.random() < 0.55:
                self._payment(y['id'], on + timedelta(days=int(r.integers(5, 41))), amount)
            self.labels['duplicate_pairs'].append({'first': x['id'], 'second': y['id'], 'typo': kind,
                                                   'amount_kind': amount_kind, 'day_gap': abs(delta)})

    def overpayments(self, rate=0.006):
        r = self.rng
        by_invoice = {}
        for p in self.payments:
            by_invoice.setdefault(p['invoice_id'], []).append(p)
        dup_ids = {d['second'] for d in self.labels['duplicate_pairs']}
        pool = [i for i in self.invoices if i['status'] == 'issued' and i['id'] not in dup_ids
                and len(by_invoice.get(i['id'], [])) == 1 and by_invoice[i['id']][0]['kind'] == 'settlement'
                and by_invoice[i['id']][0]['status'] == 'completed']
        for k in r.choice(len(pool), size=max(1, int(round(rate * len(self.invoices)))), replace=False):
            invoice = pool[int(k)]
            paid = by_invoice[invoice['id']][0]
            if r.random() < 0.7:
                extra = self._payment(invoice['id'], date.fromisoformat(paid['date']) + timedelta(days=int(r.integers(1, 26))),
                                      float(paid['amount']))
                if extra is None:
                    continue
                kind = 'second_payment'
            else:
                paid['amount'] = _money(float(paid['amount']) * 10)
                kind = 'keyed_amount'
            self.labels['overpayment_invoices'].append({'invoice': invoice['id'], 'kind': kind})

    def early_payments(self, rate=0.006):
        r = self.rng
        inv_by_order, rec_by_order, pay_by_inv = {}, {}, {}
        for i in self.invoices:
            inv_by_order.setdefault(i['order_id'], []).append(i)
        for x in self.receipts:
            rec_by_order.setdefault(x['order_id'], []).append(x)
        for p in self.payments:
            pay_by_inv.setdefault(p['invoice_id'], []).append(p)
        orders = {o['id']: o for o in self.orders}
        pool = []
        for oid, invs in inv_by_order.items():
            if oid is None or orders[oid]['method'] == 'open' and orders[oid]['need_id'].startswith('HIZ'):
                continue
            if len(invs) == 1 and len(rec_by_order.get(oid, [])) == 1 and invs[0]['status'] == 'issued':
                pays = pay_by_inv.get(invs[0]['id'], [])
                if len(pays) == 1 and pays[0]['kind'] == 'settlement' and pays[0]['status'] == 'completed' \
                        and pays[0]['date'] > rec_by_order[oid][0]['date']:
                    pool.append((oid, pays[0]))
        taken = set()
        for k in r.choice(len(pool), size=max(1, int(round(rate * len(self.invoices)))), replace=False):
            oid, pay = pool[int(k)]
            receipt = rec_by_order[oid][0]
            if r.random() < 0.3:
                self.receipts.remove(receipt)
                kind = 'no_receipt'
            else:
                late = min(date.fromisoformat(pay['date']) + timedelta(days=int(r.integers(3, 21))), AUDIT_DATE).isoformat()
                if late <= pay['date']:
                    continue
                receipt['date'] = late
                kind = 'receipt_after_payment'
            taken.add(pay['id'])
            self.labels['early_payments'].append({'payment': pay['id'], 'kind': kind})

    def splits(self, groups=6):
        r = self.rng
        goods = [s for s in self.suppliers if s['kind'] == 'goods']
        for _ in range(groups):
            s = goods[int(r.integers(0, len(goods)))]
            parts = int(r.integers(2, 5))
            self.ids['N'] += 1
            need = f'IHT-{self.ids["N"]:05d}'
            on = self._day(START, date(2025, 11, 30))
            limit = limit_on(on)
            share = limit * float(r.uniform(1.05, 1.6)) / parts
            ids = []
            for p in range(parts):
                amount = round(min(share * float(r.uniform(0.9, 1.1)), limit * 0.97), 2)
                order = self._order(s, on + timedelta(days=int(r.integers(0, 2)) + p * int(r.integers(1, 3))), amount, 'direct_22d', need)
                self._deliver(s, order, partial=False)
                ids.append(order['id'])
            self.labels['split_orders'].append({'orders': ids, 'need_id': need})

    def limits(self, count=3):
        r = self.rng
        goods = [s for s in self.suppliers if s['kind'] == 'goods']
        for _ in range(count):
            s = goods[int(r.integers(0, len(goods)))]
            self.ids['N'] += 1
            day = self._day(START, date(2025, 11, 30))
            order = self._order(s, day, round(limit_on(day) * float(r.uniform(1.05, 1.8)), 2),
                                'direct_22d', f'IHT-{self.ids["N"]:05d}')
            self._deliver(s, order, partial=False)
            self.labels['limit_orders'].append({'order': order['id']})


    def documents(self, rate=0.012, decoy_rate=0.012):
        """22/d files declared complete but lacking the approval or market-research reference.

        Own random stream, drawn after everything else: the records and labels of
        the other five anomaly types are byte-identical to generator v1. Decoys lack
        a reference too but say the document transfer is incomplete, so a missing
        reference there is not evidence of a missing document (the engine excludes them).
        """
        r = np.random.default_rng([self.seed, 22])
        pool = [o for o in self.orders if o['method'] == 'direct_22d']
        n, m = int(round(len(pool) * rate)), int(round(len(pool) * decoy_rate))
        picked = r.choice(len(pool), size=min(len(pool), n + m), replace=False)
        for k, index in enumerate(picked):
            order = pool[int(index)]
            kind = str(r.choice(['no_approval', 'no_market_research', 'both'], p=[0.4, 0.4, 0.2]))
            if kind in ('no_approval', 'both'):
                order['approval_reference'] = ''
            if kind in ('no_market_research', 'both'):
                order['market_research_reference'] = ''
            if k < n:
                self.labels['missing_documents'].append({'order': order['id'], 'kind': kind})
            else:
                order['procurement_documents_complete'] = False

    def sequence(self, rate=0.012, decoy_rate=0.012):
        """Approval and market-research dates on every 22/d order (generator v3).

        DT Yön. m.4/2: the approval document is issued, then prices are researched.
        Own random stream, drawn last: no other field or label changes. Normal files
        have approval 2-20 days before the order and research after approval, no later
        than the order. Injected files show research 1-7 days before approval. Decoys
        put both on the same day: without a time of day the order cannot be told and
        the engine abstains. Only files with both references present are picked.
        """
        r = np.random.default_rng([self.seed, 23])
        pool = []
        for order in (o for o in self.orders if o['method'] == 'direct_22d'):
            on = date.fromisoformat(order['date'])
            lead = int(r.integers(2, 21))
            approval = on - timedelta(days=lead)
            research = approval + timedelta(days=int(r.integers(1, lead + 1)))
            order['approval_date'], order['market_research_date'] = approval.isoformat(), research.isoformat()
            if order.get('approval_reference') and order.get('market_research_reference') and order.get('status', 'active') == 'active':
                pool.append(order)
        n, m = int(round(len(pool) * rate)), int(round(len(pool) * decoy_rate))
        picked = r.choice(len(pool), size=min(len(pool), n + m), replace=False)
        for k, index in enumerate(picked):
            order = pool[int(index)]
            approval = date.fromisoformat(order['approval_date'])
            if k < n:
                gap = int(r.integers(1, 8))
                order['market_research_date'] = (approval - timedelta(days=gap)).isoformat()
                self.labels['research_before_approval'].append({'order': order['id'], 'days_before': gap})
            else:
                order['market_research_date'] = approval.isoformat()


def context(origin='synthetic_demo'):
    return {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
            'budget_scope': 'included', 'acceptance_scope': 'included',
            'scope_reference': 'Sentetik: kamu hastanesi, 4734 ve 5018 kapsamında',
            'acceptance_scope_reference': 'Sentetik: ihale ve doğrudan temin kabul düzeni',
            'audit_date': AUDIT_DATE.isoformat(), 'data_origin': origin}


def generate(seed):
    """Return one hospital-year ledger and its injected labels."""
    b = _Builder(seed)
    b.services()
    b.goods()
    b.splits()
    b.limits()
    b.duplicates()
    b.overpayments()
    b.early_payments()
    b.documents()
    b.sequence()
    key = lambda row: (row['date'], row['id'])
    return {'version': 'erp_audit_synth_v3', 'seed': seed, 'synthetic': True,
            'context': context(), 'receipts_complete': True, 'payments_complete': True,
            'orders': sorted(b.orders, key=key), 'invoices': sorted(b.invoices, key=key),
            'receipts': sorted(b.receipts, key=key), 'payments': sorted(b.payments, key=key),
            'labels': b.labels}
