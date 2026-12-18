"""Calibration and threshold stability of the near-duplicate matcher, on training ledgers only (101-108).

Nothing here changes the frozen model or threshold. It recomputes the same leave-one-ledger-out predictions as
``benchmark.train`` and reports:

* reliability (10 equal-width bins), Brier score and expected calibration error of the raw scores,
* the same after Platt scaling, itself cross-fitted by ledger (each ledger's scores are mapped by a sigmoid fitted on
  the other seven ledgers), so the calibrated numbers are not fitted on the pairs they describe,
* the F1 curve over thresholds and two stable alternatives to the arg-max rule: the middle of the plateau
  (thresholds whose F1 is within 0.5 points of the maximum) and the lowest threshold whose OOF precision is at least
  97 %.

Adopting either alternative is a model change: it must be pre-registered and measured once on new ledgers
(e.g. 921-926), as ``fresh_blind_protocol.md`` prescribes. Test ledgers (901-906, 911-916) are never read here.

    python -m erp_audit.calibration [--write]
    python -m erp_audit.calibration --stability [--write]   # ledger bootstrap of the three threshold rules
"""
import argparse
import json
import warnings
from pathlib import Path

import numpy as np

from .benchmark import PARAMS, REPORT, ROUNDS, TRAIN, _rates
from .duplicates import FEATURES, pair_labels, pair_matrix
from .synth import generate

OUT = REPORT / 'calibration.json'
FIGURE = REPORT / 'calibration.png'
BINS = 10
PLATEAU = 0.005
PRECISION_FLOOR = 0.97
FROZEN_THRESHOLD = 0.30
STABILITY = REPORT / 'threshold_stability.json'


def oof_scores():
    import lightgbm as lgb
    blocks = []
    for seed in TRAIN:
        ledger = generate(seed)
        pairs, matrix = pair_matrix(ledger)
        y, truth = pair_labels(ledger, pairs)
        blocks.append((seed, matrix, y, len(truth)))
    scores = []
    for k, (_, matrix, _, _) in enumerate(blocks):
        X = np.vstack([b[1] for j, b in enumerate(blocks) if j != k])
        Y = np.concatenate([b[2] for j, b in enumerate(blocks) if j != k])
        scores.append(lgb.train(PARAMS, lgb.Dataset(X, Y, feature_name=FEATURES), ROUNDS).predict(matrix))
    return blocks, scores


def reliability(p, y):
    rows, ece = [], 0.0
    edges = np.linspace(0, 1, BINS + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p >= lo) & ((p < hi) if hi < 1 else (p <= hi))
        n = int(mask.sum())
        if n:
            conf, acc = float(p[mask].mean()), float(y[mask].mean())
            ece += n / len(p) * abs(conf - acc)
            rows.append({'bin': [round(float(lo), 1), round(float(hi), 1)], 'pairs': n, 'mean_score': round(conf, 4),
                         'positive_rate': round(acc, 4)})
    return {'bins': rows, 'brier': round(float(np.mean((p - y) ** 2)), 5), 'ece': round(float(ece), 4)}


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def platt_crossfit(scores, labels):
    from sklearn.linear_model import LogisticRegression
    out = []
    for k in range(len(scores)):
        X = np.vstack([_logit(s) for j, s in enumerate(scores) if j != k])
        Y = np.concatenate([y for j, y in enumerate(labels) if j != k])
        with warnings.catch_warnings():  # C is renamed across sklearn versions; the fit is the same
            warnings.simplefilter('ignore', FutureWarning)
            model = LogisticRegression(C=1e6, max_iter=1000).fit(X, Y)
        out.append(model.predict_proba(_logit(scores[k]))[:, 1])
    return out


def curve(scores, labels, exact, truth):
    rows = []
    for t in np.round(np.arange(0.05, 0.96, 0.01), 2):
        flag = exact | (scores >= t)
        tp = int((flag & (labels == 1)).sum())
        rows.append({'threshold': float(t), **_rates(tp, int((flag & (labels == 0)).sum()), truth - tp)})
    return rows


def analyse():
    blocks, per_ledger = oof_scores()
    labels_per = [b[2].astype(float) for b in blocks]
    scores = np.concatenate(per_ledger)
    labels = np.concatenate(labels_per)
    exact = np.concatenate([b[1][:, 0] for b in blocks]) == 1.0
    truth = sum(b[3] for b in blocks)
    rows = curve(scores, labels, exact, truth)
    best = max(rows, key=lambda r: (r['f1'], -r['threshold']))
    plateau = [r['threshold'] for r in rows if r['f1'] >= best['f1'] - PLATEAU]
    middle = float(np.round(np.median(plateau), 2))
    floor = next((r for r in rows if (r['precision'] or 0) >= PRECISION_FLOOR), None)
    at = {r['threshold']: r for r in rows}
    platt = np.concatenate(platt_crossfit(per_ledger, labels_per))
    model_pairs = ~exact  # exact-number repeats are flagged by rule; the score matters for the rest
    report = {
        'version': 'erp_audit_calibration_v1', 'train_seeds': list(TRAIN), 'test_seeds_used': False,
        'pairs': int(len(labels)), 'positive_pairs': int(labels.sum()), 'true_duplicates': truth,
        'raw': reliability(scores, labels), 'raw_non_exact_pairs': reliability(scores[model_pairs], labels[model_pairs]),
        'platt_crossfit': reliability(platt, labels),
        'threshold': {
            'frozen': FROZEN_THRESHOLD, 'frozen_oof': at.get(FROZEN_THRESHOLD),
            'argmax_f1': best, 'plateau_within_f1': PLATEAU,
            'plateau': [min(plateau), max(plateau)], 'plateau_size': len(plateau),
            'plateau_middle': middle, 'plateau_middle_oof': at.get(middle),
            'precision_floor': PRECISION_FLOOR, 'precision_floor_threshold': floor and floor['threshold'], 'precision_floor_oof': floor,
        },
        'curve': rows,
        'adoption': 'Öneri; model ve eşik değişmedi. Benimsenirse yeni, önceden kayıtlı bir kör testle (ör. 921–926) tek koşu ölçülmeli.',
        'note': 'Yalnız eğitim defterleri (101–108), defter-dışı tahminler. Kilitli ve kör test defterleri okunmadı.',
    }
    return report


def rules(scores, labels, exact, truth):
    """Threshold chosen by each rule on one sample: arg-max F1, plateau middle, lowest with precision >= floor."""
    rows = curve(scores, labels, exact, truth)
    best = max(rows, key=lambda r: (r['f1'], -r['threshold']))
    plateau = [r['threshold'] for r in rows if r['f1'] >= best['f1'] - PLATEAU]
    floor = next((r['threshold'] for r in rows if (r['precision'] or 0) >= PRECISION_FLOOR), None)
    return {'argmax_f1': best['threshold'], 'plateau_middle': float(np.round(np.median(plateau), 2)),
            'precision_floor': floor}


def stability(blocks, per_ledger, draws=2000, seed=20261217):
    """Resample training ledgers with replacement (OOF scores fixed) and record each rule's threshold.

    Measures how far a rule's choice moves when the training ledgers change; no model is refit and no test ledger
    is read. A rule that has no threshold on a draw (precision never reaches the floor) is counted as undefined.
    """
    labels = [b[2].astype(float) for b in blocks]
    exact = [b[1][:, 0] == 1.0 for b in blocks]
    rng = np.random.default_rng(seed)
    picks = {k: [] for k in ('argmax_f1', 'plateau_middle', 'precision_floor')}
    for _ in range(draws):
        idx = rng.integers(0, len(blocks), len(blocks))
        chosen = rules(np.concatenate([per_ledger[i] for i in idx]), np.concatenate([labels[i] for i in idx]),
                       np.concatenate([exact[i] for i in idx]), sum(blocks[i][3] for i in idx))
        for k, v in chosen.items():
            picks[k].append(v)
    out = {}
    for k, values in picks.items():
        ok = np.array([v for v in values if v is not None])
        out[k] = {'undefined_draws': len(values) - len(ok), 'p05': round(float(np.percentile(ok, 5)), 2),
                  'median': round(float(np.median(ok)), 2), 'p95': round(float(np.percentile(ok, 95)), 2),
                  'sd': round(float(ok.std()), 3), 'distinct_values': len(set(ok.round(2)))}
    # Pairs whose decision differs between the frozen 0.30 and the 0.72 alternative, per training ledger.
    between = [int(((~e) & (s >= FROZEN_THRESHOLD) & (s < 0.72)).sum()) for e, s in zip(exact, per_ledger)]
    return {'version': 'erp_audit_threshold_stability_v1', 'train_seeds': [b[0] for b in blocks],
            'test_seeds_used': False, 'draws': draws, 'rng_seed': seed, 'full_sample': rules(
                np.concatenate(per_ledger), np.concatenate(labels), np.concatenate(exact), sum(b[3] for b in blocks)),
            'bootstrap': out, 'pairs_between_030_and_072_per_ledger': between,
            'note': 'Yalnız eğitim defterleri (101–108), defter-dışı skorlar sabit; defterler yerine konarak yeniden örneklendi.'}


def figure(report, path=FIGURE):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.2), dpi=150)
    a.plot([0, 1], [0, 1], color='#999', lw=1, ls='--', label='Mükemmel kalibrasyon')
    for key, label, color in (('raw', 'Ham skor', '#8a6d1f'), ('platt_crossfit', 'Platt (defter-dışı)', '#2f6f9f')):
        bins = report[key]['bins']
        a.plot([x['mean_score'] for x in bins], [x['positive_rate'] for x in bins], marker='o', color=color, lw=0.8,
               label=f"{label} · ECE {report[key]['ece']:.3f} · Brier {report[key]['brier']:.4f}")
        if key == 'raw':
            for x in bins:
                a.annotate(f"n={x['pairs']}", (x['mean_score'], x['positive_rate']), fontsize=6, xytext=(3, -9),
                           textcoords='offset points', color=color)
    a.text(0.98, 0.02, 'Orta kutularda 1–4 çift var; skorlar\nneredeyse ikili (0 veya 1) dağılır.', fontsize=6.5,
           ha='right', va='bottom', transform=a.transAxes, color='#555')
    a.set(xlabel='Ortalama model skoru (kutu)', ylabel='Gerçek mükerrer oranı', title='Güvenilirlik (eğitim, defter-dışı)')
    a.legend(fontsize=7, loc='upper left')
    t = [r['threshold'] for r in report['curve']]
    b.plot(t, [r['f1'] for r in report['curve']], color='#1d1d1f', label='F1')
    b.plot(t, [r['precision'] for r in report['curve']], color='#2f6f9f', lw=1, label='İsabet')
    b.plot(t, [r['recall'] for r in report['curve']], color='#8a6d1f', lw=1, label='Yakalama')
    lo, hi = report['threshold']['plateau']
    b.axvspan(lo, hi, color='#c9a227', alpha=0.15, label=f'F1 düzlüğü (±{PLATEAU * 100:.1f} puan)')
    b.axvline(report['threshold']['frozen'], color='#b00', ls='--', lw=1, label=f"Dondurulmuş eşik {report['threshold']['frozen']:.2f}")
    b.set(xlabel='Eşik', ylim=(0.8, 1.0), title='Eşik eğrisi (eğitim, defter-dışı)')
    b.legend(fontsize=7, loc='lower left')
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--stability', action='store_true')
    args = parser.parse_args()
    if args.stability:
        out = stability(*oof_scores())
        print(json.dumps(out, ensure_ascii=False, indent=1))
        if args.write:
            STABILITY.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise SystemExit
    out = analyse()
    print(json.dumps({k: out[k] for k in ('raw', 'raw_non_exact_pairs', 'platt_crossfit')}, ensure_ascii=False)[:1500])
    print(json.dumps(out['threshold'], ensure_ascii=False, indent=1))
    if args.write:
        Path(OUT).write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        figure(out)
