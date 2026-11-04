"""Paired sample counts and explicitly labeled design-weighted exploratory estimates."""
import math

from .protocol import CLASSES, TARGETS, hybrid_class


def summary(truth, predicted, weights=None):
    if len(truth) != len(predicted) or not truth:
        raise ValueError('Nonempty aligned decisions required')
    weights = [1.]*len(truth) if weights is None else list(weights)
    if len(weights) != len(truth) or any(not math.isfinite(w) or w <= 0 for w in weights):
        raise ValueError('Positive finite sampling weights required')
    tp = fp = fn = tn = 0.
    for actual, decision, weight in zip(truth, predicted, weights):
        if actual not in CLASSES or decision not in CLASSES+['insufficient_evidence']:
            raise ValueError('Unknown evaluation class')
        positive, alarm = actual in TARGETS, decision in TARGETS
        if positive and alarm: tp += weight
        elif alarm: fp += weight
        elif positive: fn += weight
        else: tn += weight
    precision = tp/(tp+fp) if tp+fp else None
    recall = tp/(tp+fn) if tp+fn else None
    families = []
    for family in TARGETS:
        true = sum(w for y, w in zip(truth, weights) if y == family)
        predicted_n = sum(w for p, w in zip(predicted, weights) if p == family)
        exact = sum(w for y, p, w in zip(truth, predicted, weights) if y == p == family)
        families.append({'family': family, 'positives': true, 'typed_tp': exact,
                         'precision': exact/predicted_n if predicted_n else None,
                         'recall': exact/true if true else None})
    return {'records': len(truth), 'weighted_records': sum(weights), 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
            'precision': precision, 'recall': recall, 'f1': 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            'abstentions': sum(w for p, w in zip(predicted, weights) if p == 'insufficient_evidence'),
            'families': families}


def paired_report(rows, responses, labels):
    if len(responses) != len(rows) or {r['sample_id'] for r in rows} != set(responses):
        raise ValueError('Every sampled record needs a response or recorded technical failure')
    sources = {}
    for source in sorted({r['source'] for r in rows}):
        selected = [r for r in rows if r['source'] == source]
        truth = [labels[(r['cohort'], r['identity'])] for r in selected]
        baseline = [r['baseline_class'] for r in selected]
        llm = [responses[r['sample_id']]['verdict']['classification']
               if responses[r['sample_id']]['status'] == 'ok' else 'insufficient_evidence' for r in selected]
        hybrid = [hybrid_class(r, responses[r['sample_id']]) for r in selected]
        methods = {'ml': baseline, 'llm': llm, 'hybrid': hybrid}
        sample = {name: summary(truth, decisions) for name, decisions in methods.items()}
        weighted = {name: summary(truth, decisions, [r['weight'] for r in selected]) for name, decisions in methods.items()}
        delta = {metric: (sample['hybrid'][metric]-sample['ml'][metric]
                         if sample['hybrid'][metric] is not None and sample['ml'][metric] is not None else None)
                 for metric in ['precision', 'recall', 'f1']}
        changes = {'recovered_targets': 0, 'lost_targets': 0, 'removed_false_alarms': 0, 'new_false_alarms': 0}
        for actual, before, after in zip(truth, baseline, hybrid):
            b, a, positive = before in TARGETS, after in TARGETS, actual in TARGETS
            if positive and not b and a: changes['recovered_targets'] += 1
            if positive and b and not a: changes['lost_targets'] += 1
            if not positive and b and not a: changes['removed_false_alarms'] += 1
            if not positive and not b and a: changes['new_false_alarms'] += 1
        sources[source] = {'sample': sample, 'population_estimates': weighted, 'paired_sample_delta': delta,
            'changes': changes, 'sample_records': len(selected),
            'llm_valid_answers': sum(responses[r['sample_id']]['status'] == 'ok' for r in selected),
            'llm_abstentions': llm.count('insufficient_evidence'),
            'technical_failures': sum(responses[r['sample_id']]['status'] != 'ok' for r in selected),
            'hybrid_routed': sum(r['routed'] for r in selected)}
    return sources
