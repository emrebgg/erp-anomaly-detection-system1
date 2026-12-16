"""Evidence packs for test-period transactions.

A pack contains only facts computed from the frozen models and development
data, each under its own identifier, so a written justification can be
checked claim by claim:

- ``E0`` decision: ensemble probability, tier and the two thresholds.
- ``F1..F6`` the six largest TreeSHAP contributions. The three models' log-odds
  contributions are averaged; with the ensemble defined as the mean log-odds,
  bias + all contributions equals the ensemble score exactly.
- ``E1`` amount compared with legitimate development transactions.
- ``E2`` the 20 most similar development transactions and how many were
  confirmed frauds (case-based evidence).

The true label is never part of a pack.
"""
from functools import lru_cache
import json
import threading

import catboost as cb
import lightgbm as lgb
import numpy as np
import xgboost as xgb

from .data import FEATURES, LABELS, SOURCE, V
from .model import STATE_DIR, sigmoid

TOP_FACTORS = 6
NEIGHBOURS = 20


def tr_number(value, digits=2):
    text = f'{value:,.{digits}f}'
    return text.replace(',', '_').replace('.', ',').replace('_', '.')


def tr_percent(fraction, digits=1):
    return '%' + tr_number(100 * fraction, digits)


class Focus:
    def __init__(self, state_dir=STATE_DIR):
        self.state_dir = state_dir
        self.metrics = json.loads((state_dir / 'state.json').read_text(encoding='utf-8'))
        data = np.load(state_dir / 'frame.npz')
        self.tx_id = data['tx_id']; self.time = data['time']; self.amount = data['amount']
        self.label = data['label']; self.x = data['x']; self.cut = int(data['cut'])
        self.test_margin = data['test_margin']
        self.position = {int(t): i for i, t in enumerate(self.tx_id)}
        cat = cb.CatBoostClassifier(); cat.load_model(str(state_dir / 'models/catboost.cbm'))
        self.models = {'catboost': cat,
                       'lightgbm': lgb.Booster(model_file=str(state_dir / 'models/lightgbm.txt')),
                       'xgboost': xgb.Booster()}
        self.models['xgboost'].load_model(str(state_dir / 'models/xgboost.json'))
        self.lock = threading.Lock()
        thr = self.metrics['thresholds']
        self.threshold = {name: thr[name]['log_odds'] for name in ('high', 'review')}
        dev_x = self.x[:self.cut]; dev_y = self.label[:self.cut]
        legit = dev_x[dev_y == 0]
        self.legit_sorted = np.sort(legit, axis=0)
        self.legit_median = np.nanmedian(legit, axis=0)
        self.legit_amount = np.sort(self.amount[:self.cut][dev_y == 0])
        self.fraud_amount_median = float(np.median(self.amount[:self.cut][dev_y == 1]))
        self.dev_fraud_rate = float(dev_y.mean())
        cols = [FEATURES.index(c) for c in V + ['log_amount']]
        dev_cols = dev_x[:, cols].astype(np.float64)
        self.mu = dev_cols.mean(0)
        self.sd = dev_cols.std(0) + 1e-6
        self.knn_cols = cols
        self.dev_z = (dev_cols - self.mu) / self.sd
        self.dev_sq = (self.dev_z ** 2).sum(1)
        self.dev_y = dev_y

    # ---------------------------------------------------------------- queue
    def tier(self, margin):
        if margin >= self.threshold['high']:
            return 'high'
        if margin >= self.threshold['review']:
            return 'review'
        return 'none'

    def test_rows(self):
        return np.arange(self.cut, len(self.tx_id))

    def queue(self, include_missed=False):
        rows = []
        for i in self.test_rows():
            margin = float(self.test_margin[i - self.cut])
            tier = self.tier(margin)
            missed = tier == 'none' and self.label[i] == 1
            if tier == 'none' and not (include_missed and missed):
                continue
            rows.append({'tx_id': int(self.tx_id[i]), 'case_id': f'TX-{int(self.tx_id[i]):06d}',
                         'tier': tier, 'probability': float(sigmoid(margin)), 'amount': float(self.amount[i]),
                         'seconds_from_start': float(self.time[i]), 'label': int(self.label[i])})
        rows.sort(key=lambda r: -r['probability'])
        return rows

    # ------------------------------------------------------------- evidence
    def contributions(self, row):
        return self.contributions_of(self.x[row:row + 1])

    def contributions_of(self, x):
        """Averaged TreeSHAP (log-odds) for one float32 feature row of shape (1, n)."""
        x = np.asarray(x, np.float32).reshape(1, len(FEATURES))
        parts = []
        with self.lock:
            parts.append(np.asarray(self.models['catboost'].get_feature_importance(cb.Pool(x), type='ShapValues'), float)[0])
            parts.append(np.asarray(self.models['lightgbm'].predict(x, pred_contrib=True), float)[0])
            parts.append(np.asarray(self.models['xgboost'].predict(xgb.DMatrix(x, feature_names=FEATURES),
                                                                   pred_contribs=True), float)[0])
        mean = np.mean(parts, axis=0)
        return mean[:-1], float(mean[-1])

    def neighbours(self, row):
        return self.neighbours_of(self.x[row])

    def neighbours_of(self, xrow, before=None):
        """Nearest development cases. ``before`` (seconds) keeps only cases that
        happened earlier, for transactions dated inside the development period."""
        z = ((np.asarray(xrow)[self.knn_cols].astype(np.float64) - self.mu) / self.sd)
        d2 = self.dev_sq + (z ** 2).sum() - 2 * (self.dev_z @ z)
        if before is not None:
            d2 = np.where(self.time[:self.cut] < before, d2, np.inf)
            if np.isfinite(d2).sum() < NEIGHBOURS:
                raise KeyError('Bu işlemden önce yeterli geliştirme işlemi yok.')
        order = np.argpartition(d2, NEIGHBOURS)[:NEIGHBOURS]
        order = order[np.argsort(d2[order])]
        frauds = order[self.dev_y[order] == 1]
        return {
            'id': 'E2', 'k': NEIGHBOURS, 'fraud_neighbours': int(len(frauds)),
            'fraud_share': len(frauds) / NEIGHBOURS,
            'nearest_known_frauds': [{'tx_id': int(self.tx_id[j]), 'distance': round(float(np.sqrt(max(d2[j], 0))), 2)}
                                     for j in frauds[:3]],
            'development_fraud_rate': self.dev_fraud_rate,
            'text': (f'Geliştirme dönemindeki en benzer {NEIGHBOURS} işlemin {len(frauds)} tanesi doğrulanmış sahtecilik; '
                     f'bu dönemin genel sahtecilik oranı {tr_percent(self.dev_fraud_rate, 2)}.'),
        }

    def percentile(self, column, value):
        values = self.legit_sorted[:, column]
        values = values[~np.isnan(values)]
        if np.isnan(value) or not len(values):
            return None
        # Share strictly below (lower tail) and strictly above (upper tail),
        # matching the wording "x% of legitimate transactions are lower/higher".
        below = np.searchsorted(values, value, side='left') / len(values)
        above = 1 - np.searchsorted(values, value, side='right') / len(values)
        return float(below), float(above)

    def pack(self, tx_id):
        row = self.position.get(int(tx_id))
        if row is None or row < self.cut:
            raise KeyError('Bu işlem kilitli test döneminde değil.')
        return self.pack_of(f'TX-{int(tx_id):06d}', int(tx_id), self.x[row], float(self.test_margin[row - self.cut]),
                            float(self.amount[row]), float(self.time[row]))

    def pack_of(self, case_id, tx_id, xrow, margin, amount, seconds):
        """Evidence pack for any scored transaction (stored test row or live stream row)."""
        xrow = np.asarray(xrow, np.float32)
        contrib, bias = self.contributions_of(xrow)
        if abs(bias + contrib.sum() - margin) > 1e-3:
            raise ValueError('SHAP toplamı topluluk skoruyla eşleşmiyor.')
        order = np.argsort(-np.abs(contrib))[:TOP_FACTORS]
        factors = []
        for rank, column in enumerate(order, 1):
            name = FEATURES[column]
            value = float(xrow[column])
            tails = self.percentile(column, value)
            pct = None if tails is None else tails[0]
            shown = amount if name == 'log_amount' else value
            if np.isnan(shown):  # no earlier transaction in the look-back window
                display = 'yok'
            else:
                display = f'{tr_number(shown)} €' if name == 'log_amount' else tr_number(value, 0 if name in (
                    'hour', 'prev_close_cnt', 'same_amt_1h', 'tx_last10m') else 2)
            if pct is None:
                position = 'karşılaştırma yok (önceki işlem yok)'
            elif tails[0] <= tails[1]:
                position = f'meşru işlemlerin yalnız {tr_percent(tails[0], 2)} kadarı bu değerden düşük'
            else:
                position = f'meşru işlemlerin yalnız {tr_percent(tails[1], 2)} kadarı bu değerden yüksek'
            factors.append({
                'id': f'F{rank}', 'feature': name, 'label': LABELS[name],
                'value': None if np.isnan(shown) else round(shown, 4),
                'value_text': display, 'contribution': round(float(contrib[column]), 2),
                'direction': 'increases' if contrib[column] > 0 else 'decreases',
                'legit_percentile': None if pct is None else round(pct, 4),
                'comparison': position,
                'anonymous': name in V,
            })
        amount_pct = float(np.searchsorted(self.legit_amount, amount, side='right') / len(self.legit_amount))
        tier = self.tier(margin)
        probability = float(sigmoid(margin))
        return {
            'version': 'anomaly_focus_evidence_v1',
            'case_id': case_id, 'tx_id': None if tx_id is None else int(tx_id),
            'decision': {
                'id': 'E0', 'tier': tier, 'probability': probability, 'probability_text': tr_percent(probability),
                'threshold_high_text': tr_percent(sigmoid(self.threshold['high'])),
                'threshold_review_text': tr_percent(sigmoid(self.threshold['review'])),
                'log_odds': round(margin, 2), 'bias': round(bias, 2),
                'threshold_high': round(self.threshold['high'], 4), 'threshold_review': round(self.threshold['review'], 4),
                'text': {'high': 'Yüksek güvenli uyarı', 'review': 'İnceleme kuyruğu', 'none': 'Uyarı yok'}[tier],
            },
            'factors': factors,
            'other_contribution': round(float(contrib.sum() - contrib[order].sum()), 2),
            'amount': {'id': 'E1', 'value': amount, 'value_text': f'{tr_number(amount)} €',
                       'legit_percentile': round(amount_pct, 4),
                       'comparison': f'meşru işlemlerin {tr_percent(amount_pct)} kadarı bu tutara eşit veya daha düşük',
                       'legit_median_text': f'{tr_number(float(np.median(self.legit_amount)))} €',
                       'fraud_median_text': f'{tr_number(self.fraud_amount_median)} €'},
            'neighbours': self.neighbours_of(xrow, before=seconds if seconds <= self.time[self.cut - 1] else None),
            'time': {'seconds_from_start': float(seconds), 'hour': int(xrow[FEATURES.index('hour')])},
            'limits': SOURCE['limits'],
        }

    def truth(self, tx_id):
        row = self.position[int(tx_id)]
        return int(self.label[row])


@lru_cache(maxsize=1)
def focus():
    return Focus()
