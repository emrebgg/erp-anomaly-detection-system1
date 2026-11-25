"""Read-only views of frozen evaluations; never fit, tune or rewrite reports."""
import math


def rates(evaluation):
    counts = {k: evaluation[k] for k in ('tp', 'fp', 'tn', 'fn')}
    if any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError('Invalid confusion counts')
    tp, fp, tn, fn = (counts[k] for k in ('tp', 'fp', 'tn', 'fn'))
    total = tp + fp + tn + fn
    if type(evaluation.get('labeled_scored_cases')) is not int or evaluation['labeled_scored_cases'] != total:
        raise ValueError('Evaluation denominator mismatch')
    divide = lambda a, b: a / b if b else None
    positive, negative = tp + fn, tn + fp
    precision, recall = divide(tp, tp + fp), divide(tp, positive)
    specificity = divide(tn, negative)
    ap = evaluation.get('average_precision')
    if ap is not None:
        if isinstance(ap, bool) or not math.isfinite(float(ap)) or not 0 <= float(ap) <= 1:
            raise ValueError('Invalid average precision')
        ap = float(ap) if positive and negative else None
    return {**counts, 'labeled_scored_cases': total, 'positive_support': positive, 'negative_support': negative,
            'unknown_labels_excluded': evaluation.get('unknown_labels_excluded', 0),
            'accuracy': divide(tp + tn, total), 'precision': precision, 'recall': recall,
            'f1': divide(2 * tp, 2 * tp + fp + fn), 'average_precision': ap,
            'specificity': specificity, 'balanced_accuracy': (recall + specificity) / 2 if positive and negative else None,
            'false_positive_rate': divide(fp, negative), 'false_negative_rate': divide(fn, positive),
            'no_alarm_accuracy': divide(negative, total), 'positive_prevalence': divide(positive, total),
            'target_precision_recall_80_met': bool(positive >= 20 and negative >= 20 and precision is not None and precision >= .8 and recall >= .8)}


def snapshot(catalog, job, attempts=None):
    complete = bool(job and job['status'] == 'completed')
    reports = {r['dataset_id']: r for r in job['datasets']} if complete else {}
    datasets = []
    for source in catalog['datasets']:
        report = reports.get(source['id']); model = (report or {}).get('model', {})
        value = baseline = None
        if not source['available']:
            state, reason = 'unavailable', 'Kaynak girdisi bu kurulumda yok.'
        elif source.get('route'):
            state, reason = 'separate_scan', 'Tam kaynak ayrı kural taramasında incelenir; etiketli ML doğruluğu ölçülmedi.'
        elif report is None:
            state, reason = 'not_analyzed', 'Bu kaynak için tamamlanmış analiz yok.'
        elif not report.get('evaluation'):
            state = 'no_labels' if not source.get('labels_available') else 'no_evaluation'
            reason = 'Kaynakta karşılaştırılabilir hedef etiketleri yok.' if state == 'no_labels' else 'Etiketli ayrı ML değerlendirmesi üretilmedi.'
        else:
            try:
                value = rates(report['evaluation'])
                state, reason = ('measured', None) if value['labeled_scored_cases'] else ('empty_evaluation', 'Etiketli ve puanlanmış değerlendirme kaydı yok.')
            except (ValueError, KeyError, TypeError):
                value = baseline = None
                state, reason = 'invalid_evaluation', 'Ölçüm sayıları tutarlı değil; oranlar gösterilmedi.'
            if value:
                original = model.get('baseline') or {}
                try:
                    if original.get('evaluation') and original.get('split_ids_sha256') and original['split_ids_sha256'] == model.get('split_ids_sha256'):
                        candidate = rates(original['evaluation'])
                        if all(candidate[k] == value[k] for k in ('labeled_scored_cases', 'positive_support', 'negative_support')):
                            baseline = candidate
                except (ValueError, KeyError, TypeError):
                    pass  # Invalid baseline never suppresses a valid selected evaluation.
        metadata = {k: model[k] for k in ('state', 'method', 'threshold', 'labels_used_for_training', 'reference_training',
                    'selected_candidate', 'train_used', 'calibration_used', 'scored_cases', 'split_counts',
                    'partition_group_counts', 'selection', 'candidates', 'reference_scope') if k in model}
        receipts = (attempts or {}).get(source['id'], []) if complete else []
        llm = {'models': sorted({a['request']['model'] for a in receipts if a.get('attempt_count', 0) and a.get('request', {}).get('model')}),
               'calls': sum(a.get('attempt_count', 0) for a in receipts),
               'accepted': sum(a.get('state') == 'accepted' for a in receipts),
               'cases': len({a['case_id'] for a in receipts if a.get('attempt_count', 0)}),
               'semantic_accuracy': None, 'legal_accuracy': None}
        coverage = dict((report or {}).get('coverage', {}))
        if receipts:
            coverage['llm'] = {'state': 'executed_for_selected_case' if llm['accepted'] else 'failed',
                               'calls': llm['calls'], 'accepted': llm['accepted'],
                               'reason': 'Yalnız seçili kayıtlardaki gerçek üretim denemeleri; anlam/hukuk doğruluğu ölçülmedi.'}
        datasets.append({'source': source, 'measurement_state': state, 'reason': reason,
                         'metrics': value, 'baseline': baseline, 'model': metadata, 'llm': llm,
                         'analysis_sha256': (report or {}).get('analysis_sha256'),
                         'input_sha256': (report or {}).get('input_sha256'),
                         'counts': (report or {}).get('counts', {}), 'coverage': coverage})
    return {'version': 'frozen_model_performance_v1', 'state': job['status'] if job else 'not_run',
            'run_id': job['run_id'] if job else None, 'started_at': job.get('started_at') if job else None,
            'processed': job.get('processed', 0) if job else 0, 'total': job.get('total', 0) if job else 0,
            'error': job.get('error') if job else None, 'datasets': datasets,
            'scope': 'labeled_scored_evaluation_cases_only', 'evaluation_labels_used_for_selection': False,
            'independent_blind_test': False, 'semantic_accuracy': None, 'legal_accuracy': None,
            'metric_references': ['https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall',
                                  'https://scikit-learn.org/stable/modules/generated/sklearn.metrics.balanced_accuracy_score.html']}


def outcome_cases(report, labels, outcome, offset=0, limit=20):
    expected = rates(report['evaluation'])
    counts = dict.fromkeys(('tp', 'fp', 'tn', 'fn'), 0); selected = []
    for row in report['rows']:
        truth = labels.get(row['case_id'])
        if not row.get('model_scored') or truth is None:
            continue
        if type(truth) is not bool:
            raise ValueError('Invalid evaluation label')
        predicted = any(f['origin'] == 'machine_learning' for f in row['findings'])
        result = ('tp' if predicted else 'fn') if truth else ('fp' if predicted else 'tn')
        counts[result] += 1
        if result == outcome:
            selected.append({'case_id': row['case_id'], 'label': truth, 'predicted': predicted, 'outcome': result})
    if any(counts[k] != expected[k] for k in counts):
        raise ValueError('Stored decisions and evaluation labels differ')
    return {'dataset_id': report['dataset_id'], 'analysis_sha256': report['analysis_sha256'],
            'outcome': outcome, 'total': counts[outcome], 'offset': offset, 'rows': selected[offset:offset + limit],
            'label_scope': 'source_target_label_not_legal_verdict', 'labels_used_to_change_predictions': False}
