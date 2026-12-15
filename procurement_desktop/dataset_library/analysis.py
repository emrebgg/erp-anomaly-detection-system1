"""Live label-blind rules, group-held-out ML, and observed process waits."""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import math
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest
from threadpoolctl import threadpool_limits

from . import registry, native

PARAMETERS = {'n_estimators': 96, 'max_samples': 256, 'random_state': 2209, 'n_jobs': 1, 'contamination': 'auto'}
SCORING_MODULES=('analysis.py','features.py','learning.py','native.py','registry.py','reference.py','inspection.py')
MIN_TRAIN, MIN_CALIBRATION = 30, 15
FORBIDDEN = ('fraud', 'label', 'expected', 'ground_truth', 'failure', 'answer', 'cartel_id', 'is_cartel', 'description')


def identity():
    from procurement_legal.analysis_identity import engine_fingerprint
    from importlib import import_module
    import sklearn, sys
    return registry.digest({'library': {name: sha256((Path(__file__).parent/name).read_bytes()).hexdigest() for name in SCORING_MODULES},
                            'native': engine_fingerprint(),
                            'module_rules':{m:import_module('procurement_'+m+'.core').rules_id() for m in native.TYPES},
                            'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'sklearn':sklearn.__version__}})


def wire(value):
    # Stable across Python and JavaScript number serialization. Scores and
    # ratios are explicit decimal strings; source input files remain byte-exact.
    if isinstance(value, (float, np.floating)):
        if not math.isfinite(value): return None
        return format(float(value), '.12g')
    if isinstance(value, np.integer): return int(value)
    if isinstance(value, dict): return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)): return [wire(v) for v in value]
    return value


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError): return None


def observed_events(case):
    output = []
    for event in case.get('events', []):
        try:
            on = datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
            # A missing zone stays an explicitly timezone-naive source; only
            # calendar-date differences are used across sources.
            output.append((on.date(), event))
        except (ValueError, TypeError): continue
    return sorted(output, key=lambda v: (v[0], v[1]['id']))


def features(case, entry):
    values = case.get('values', {})
    x = []
    for field in entry['numeric_fields']:
        if any(term in field.lower() for term in FORBIDDEN): raise ValueError('Etiket/yanıt alanı özellik olamaz.')
        n = number(values.get(field))
        x.extend([math.copysign(math.log1p(abs(n)), n) if n is not None else np.nan, float(n is None)])
    events = observed_events(case)
    counts = Counter(e['activity'] for _, e in events)
    gaps = [(b[0] - a[0]).days for a, b in zip(events, events[1:])]
    if entry['events'] and entry.get('learning',{}).get('baseline_event_features',True):
        x.extend([len(events), len(counts), sum(max(0, n-1) for n in counts.values()),
                  (events[-1][0]-events[0][0]).days if events else 0, max(gaps, default=0)])
    return x


def feature_names(entry):
    names = [v for f in entry['numeric_fields'] for v in ('log_abs:' + f, 'missing:' + f)]
    if entry['events'] and entry.get('learning',{}).get('baseline_event_features',True): names += ['event_count', 'activity_count', 'repeat_count', 'duration_days', 'max_wait_days']
    names += ['training_frequency:' + f for f in entry['categorical_fields']]
    return names


def group_split(cases, entry=None):
    # No label or detector result participates in splitting or threshold choice.
    from .features import partition_key
    keys=[partition_key(c,entry or {}) for c in cases]
    if (entry or {}).get('split_mode') == 'chronological':
        n = len(cases)
        cut_train, cut_cal = int(n * 0.6), int(n * 0.8)
        evaluation = list(range(cut_cal, n))
        eval_pkeys = {keys[i] for i in evaluation}
        eval_gids = {str(cases[i]['group_id']) for i in evaluation}
        calibration = [i for i in range(cut_train, cut_cal)
                       if keys[i] not in eval_pkeys and str(cases[i]['group_id']) not in eval_gids]
        held_pkeys = eval_pkeys | {keys[i] for i in calibration}
        held_gids = eval_gids | {str(cases[i]['group_id']) for i in calibration}
        train = [i for i in range(cut_train)
                 if keys[i] not in held_pkeys and str(cases[i]['group_id']) not in held_gids]
        return {'train': train, 'calibration': calibration, 'evaluation': evaluation}
    buckets = {key: int(sha256(key.encode()).hexdigest()[:8], 16) % 100 for key in keys}
    split = {'train': [], 'calibration': [], 'evaluation': []}
    for i, case in enumerate(cases):
        bucket = buckets[keys[i]]
        split['train' if bucket < 60 else 'calibration' if bucket < 80 else 'evaluation'].append(i)
    return split


def calendar_edges(case):
    """Only infer an edge when adjacent days have unambiguous activities.

    Source timestamps have mixed precision. Ordering different activities on
    the same calendar day by their identifiers would invent a process edge.
    """
    days = defaultdict(list)
    for day, event in observed_events(case): days[day].append(event)
    ordered = sorted(days)
    for before, after in zip(ordered, ordered[1:]):
        left, right = days[before], days[after]
        if len({e['activity'] for e in left}) != 1 or len({e['activity'] for e in right}) != 1: continue
        if left[0]['activity'] != right[0]['activity']:
            yield (before, left[0]), (after, right[0])


def finding(code, origin, title, expected, observation, records, facts=None):
    return {'id': code, 'origin': origin, 'control': code, 'title': title, 'status': 'review_candidate',
            'expected': expected, 'observation': observation, 'facts': facts or [],
            'evidence_ids': [r['id'] for r in records],
            'explanation': observation + ' Bu fark kaynak kayıtlara bağlı bir inceleme adayıdır.',
            'alternative': 'Belge eksikliği, geçerli süreç istisnası veya farklı muhasebe esası ayrıca kontrol edilmelidir.',
            'legal_verdict': 'not_determined'}


def rules(case, entry):
    output = []
    if 'publication_chronology' in entry['checks']:
        dates={e['activity']:day for day,e in observed_events(case)}
        call,award=dates.get('İhale çağrısı yayını'),dates.get('İhale sonuç ilanı')
        if call and award and award<call:
            output.append(finding('publication_chronology','rule','Kaynak ilan tarihleri ters sırada',
                'Aynı ihale için ilk çağrı yayını sonuç ilanından sonra beklenmez; kaynak eşlemesi doğrulanmalı.',
                f'Kaynak sonuç ilanı {award.isoformat()}, çağrı yayını {call.isoformat()}; '
                'ilan eşlemesi, düzeltme/yeniden ilan veya veri aktarımı incelenmeli. Gerçek ihale sırası doğrulanmadı.',
                case['records'],[{'label':'Çağrı yayını','value':call.isoformat()},
                    {'label':'Sonuç ilanı','value':award.isoformat()}]))
    if 'invoice_arithmetic' in entry['checks']:
        values = case['values']
        total = values.get('invoice_total', values.get('total'))
        try:
            expected = Decimal(str(values['subtotal'])) + Decimal(str(values.get('tax', 0))) + Decimal(str(values.get('shipping', 0))) - Decimal(str(values.get('discount', 0)))
            actual = Decimal(str(total))
            if abs(actual - expected) > Decimal('.01'):
                output.append(finding('invoice_arithmetic', 'rule', 'Fatura toplamı bileşenlerle eşleşmiyor',
                    'Toplam = ara toplam + vergi + sevkiyat − indirim; 0,01 tolerans.',
                    f'Kayıt toplamı {actual}; bileşen hesabı {expected}; fark {actual-expected}.', case['records'],
                    [{'label': 'Kayıt toplamı', 'value': str(actual)}, {'label': 'Hesaplanan toplam', 'value': str(expected)}]))
        except (InvalidOperation, KeyError, TypeError): pass
    return output


def model(cases, entry, cancelled=None):
    def checkpoint():
        if cancelled is not None and cancelled.is_set(): raise InterruptedError('Tarama durduruldu.')
    checkpoint()
    names = feature_names(entry)
    splits = group_split(cases,entry)
    group_sets = {s: {cases[i]['group_id'] for i in ids} for s, ids in splits.items()}
    overlap=sum(len(group_sets[a]&group_sets[b]) for a,b in (('train','calibration'),('train','evaluation'),('calibration','evaluation')))
    if overlap: raise ValueError('Kaynak grupları öğrenme ve değerlendirme arasında paylaşılıyor.')
    from .features import partition_key
    partitions={s:{partition_key(cases[i],entry) for i in ids} for s,ids in splits.items()}
    report = {'state': 'insufficient_reference', 'method': 'IsolationForest', 'parameters': PARAMETERS,
              'split': entry.get('learning',{}).get('split','source_group_hash_60_20_20'), 'temporal_generalization_measured': False,
              'labels_used_for_training': False, 'labels_used_for_threshold': False,
              'feature_names': names, 'source_group_overlap': overlap, 'cross_dataset_holdout_verified':False,
              'split_counts': {s: len(v) for s, v in splits.items()},
              'group_counts': {s: len(v) for s, v in group_sets.items()},
              'partition_group_counts':{s:len(v) for s,v in partitions.items()},
              'split_ids_sha256':registry.digest({s:sorted(cases[i]['id'] for i in ids) for s,ids in splits.items()}),
              'scored_cases': 0}
    if not names or len(splits['train']) < MIN_TRAIN or len(splits['calibration']) < MIN_CALIBRATION or not splits['evaluation']:
        return report, {}, splits
    if min(len(partitions[s]) for s in splits) < 2: return report, {}, splits
    ordered=lambda ids:sorted(ids,key=lambda i:sha256(cases[i]['id'].encode()).digest())
    train_ids = ordered(splits['train'])[:20000]
    cal_ids = ordered(splits['calibration'])[:10000]
    # Feature construction sees only operational fields. Labels are loaded later.
    frequency = {}
    for field in entry['categorical_fields']:
        if any(term in field.lower() for term in FORBIDDEN): raise ValueError('Etiket alanı özellik olamaz.')
        frequency[field] = Counter(str(cases[i].get('values', {}).get(field)) for i in train_ids)
    def vector(c):
        return features(c, entry) + [frequency[f][str(c.get('values', {}).get(f))] / len(train_ids) for f in entry['categorical_fields']]
    x = np.array([vector(cases[i]) for i in train_ids], dtype=float)
    checkpoint()
    # All-missing columns use zero, with explicit missingness indicators retained.
    median = np.array([np.nanmedian(col) if np.isfinite(col).any() else 0 for col in x.T])
    x = np.where(np.isfinite(x), x, median)
    if not np.ptp(x, axis=0).any():
        report['state'] = 'constant_reference'; return report, {}, splits
    calibration = np.array([vector(cases[i]) for i in cal_ids], dtype=float)
    calibration = np.where(np.isfinite(calibration), calibration, median)
    with threadpool_limits(limits=1):
        detector = IsolationForest(**{**PARAMETERS,'max_samples':min(PARAMETERS['max_samples'],len(x))}).fit(x)
        checkpoint()
        threshold = float(np.quantile(-detector.score_samples(calibration), .95, method='higher'))
        scored = {}
        for offset in range(0, len(splits['evaluation']), 5000):
            checkpoint()
            ids = splits['evaluation'][offset:offset+5000]
            test = np.array([vector(cases[i]) for i in ids], dtype=float)
            test = np.where(np.isfinite(test), test, median)
            for i, score in zip(ids, -detector.score_samples(test)): scored[i] = float(score)
    tree_hash = registry.digest([{'feature': t.tree_.feature.tolist(), 'threshold': t.tree_.threshold.tolist(),
                                  'left': t.tree_.children_left.tolist(), 'right': t.tree_.children_right.tolist()} for t in detector.estimators_])
    report.update(state='trained', train_used=len(train_ids), calibration_used=len(cal_ids), threshold=threshold,
                  train_groups_used=len({cases[i]['group_id'] for i in train_ids}),
                  calibration_groups_used=len({cases[i]['group_id'] for i in cal_ids}),
                  training_selection='case_id_hash_bounded_reference',scored_cases=len(scored), tree_sha256=tree_hash, training_medians=median.tolist())
    baselines={}
    for field in entry['numeric_fields']:
        numbers=[n for i in train_ids if (n:=number(cases[i].get('values',{}).get(field))) is not None]
        if numbers: baselines[field]={'median':float(np.median(numbers)),'p05':float(np.quantile(numbers,.05)), 'p95':float(np.quantile(numbers,.95)),'observations':len(numbers)}
    report['raw_training_baselines']=baselines
    return report, scored, splits


def waits(cases, splits, cancelled=None, entry=None):
    reference = defaultdict(dict)
    strata=(entry or {}).get('process_strata',[])
    def stratum(case):
        values=case.get('values',{})
        return (str(values.get('currency','unknown')),*(str(values.get(f,'unknown')) for f in strata))
    for i in splits.get('calibration', []):
        if cancelled is not None and cancelled.is_set(): raise InterruptedError('Tarama durduruldu.')
        currency = stratum(cases[i])
        for a, b in calendar_edges(cases[i]):
            if a[1]['activity'] != b[1]['activity']:
                key=currency,a[1]['activity'],b[1]['activity']; group=cases[i]['group_id']
                reference[key][group]=max(reference[key].get(group,0),(b[0]-a[0]).days)
    thresholds = {key: int(np.quantile(list(values.values()), .95, method='higher')) for key, values in reference.items() if len(values) >= 15}
    result = defaultdict(list)
    for i in splits.get('evaluation', []):
        if cancelled is not None and cancelled.is_set(): raise InterruptedError('Tarama durduruldu.')
        currency = stratum(cases[i])
        for a, b in calendar_edges(cases[i]):
            key = currency, a[1]['activity'], b[1]['activity']; gap = (b[0]-a[0]).days
            if key in thresholds and gap > thresholds[key] and a[0] != b[0]:
                records = [r for r in cases[i]['records'] if r['id'] in (a[1]['record_id'], b[1]['record_id'])]
                result[i].append(finding('long_wait:' + str(len(result[i])), 'process_mining', 'Ayrı referansa göre uzun bekleme',
                    f'Aynı para birimi ve olay geçişinin kalibrasyon %95 sınırı: {thresholds[key]} gün.',
                    f'{a[1]["activity"]} → {b[1]["activity"]}: {gap} gün; {len(reference[key])} ayrı referans grubundan eşik {thresholds[key]} gün.', records,
                    [{'label': 'Bekleme (gün)', 'value': gap}, {'label': 'Referans eşik (gün)', 'value': thresholds[key]}]))
    summary={'state': 'evaluated' if thresholds else 'insufficient_repeated_edges', 'calibrated_edges': len(thresholds),
        'precision': 'calendar_day_partial_order', 'threshold_is_legal_deadline': False}
    if strata:
        observed=Counter();spans=defaultdict(list)
        for case in cases:
            for a,b in calendar_edges(case):
                key=(stratum(case),a[1]['activity'],b[1]['activity'])
                observed[key]+=1;spans[key].append((b[0]-a[0]).days)
        summary.update(strata=strata,observation_unit='source_row_not_unique_tender',
            source_events=sum(len(observed_events(c)) for c in cases),
            transitions=[{'stratum':list(k[0]),'from':k[1],'to':k[2],'source_rows':v,
                'min_days':min(spans[k]),'max_days':max(spans[k]),'calibration_groups':len(reference[k])}
                for k,v in sorted(observed.items())])
    return result,summary


def metrics(rows, labels, evaluation_ids, scores=None):
    eligible = [r for r in rows if r['case_id'] in evaluation_ids and labels.get(r['case_id']) is not None]
    tp=fp=tn=fn=0
    for row in eligible:
        predicted = any(f['origin'] == 'machine_learning' for f in row['findings'])
        truth = labels[row['case_id']]
        if predicted and truth: tp+=1
        elif predicted: fp+=1
        elif truth: fn+=1
        else: tn+=1
    from sklearn.metrics import average_precision_score
    positives=tp+fn;negatives=tn+fp
    ap=float(average_precision_score([labels[r['case_id']] for r in eligible],[scores[r['case_id']] for r in eligible])) if scores and positives and negatives else None
    return {'labeled_scored_cases': len(eligible), 'unknown_labels_excluded': len(evaluation_ids)-len(eligible),
            'tp':tp,'fp':fp,'tn':tn,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,
            'recall':tp/(tp+fn) if tp+fn else None, 'scope': 'exploratory_source_group_holdout',
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'average_precision':ap,
            'false_positive_rate':fp/negatives if negatives else None,'positive_support':positives,'negative_support':negatives,
            'predicted_positive':tp+fp,'positive_prevalence':positives/len(eligible) if eligible else None,
            'decision_scope':'machine_learning_only_not_all_rule_and_process_candidates',
            'target_precision_recall_80_met':bool(positives>=20 and negatives>=20 and tp+fp and tp/(tp+fp)>=.8 and tp/positives>=.8),
            'independent_blind_test': False, 'turkish_legal_accuracy': None}


def run(entry, progress, cancelled):
    cases = registry.load(entry)['cases']
    if len(cases) != entry['cases']: raise ValueError('Kaynak kayıt sayısı eşleşmedi.')
    rows, counts = [], Counter()
    local_inspection={}
    is_native = entry.get('module') is not None
    if is_native:
        from procurement_legal.corpus import Corpus
        corpus = Corpus()
        trained, scored, splits = {'state':'native_process_only', 'labels_used_for_training':False}, {}, {}
        waiting, process = {}, {'state':'not_applicable','reason':'Bu modülde bağlı ERP olay akışı bulunmuyor; tarih/finansal kuralları ayrı uygulanır.'}
    else:
        progress('learning', 0)
        trained, scored, splits = model(cases, entry, cancelled)
        baseline,baseline_scores=trained,scored
        from .features import SUPPORTED
        if entry['id'] in SUPPORTED and entry.get('learning',{}).get('enabled'):
            from .learning import fit_select
            labels=registry.load(entry,labels=True)
            development={cases[i]['id']:labels[cases[i]['id']] for s in ('train','calibration') for i in splits[s] if labels.get(cases[i]['id']) is not None}
            selected,selected_scores=fit_select(cases,entry,splits,development,cancelled)
            local_inspection=selected.pop('_local_inspection',{})
            if selected['state']=='trained':
                trained={**trained,**selected,'baseline':baseline};scored=selected_scores
            else: trained={**trained,'supervised_attempt':selected}
        waiting, process = waits(cases, splits, cancelled,entry)
        if not entry['events']: process['state']='not_applicable'; process['reason']='Kaynakta doğrulanmış takvim olayları yok.'
        elif not process['calibrated_edges']: process['state']='described_only';process['reason']='Olaylar var; karşılaştırılabilir ayrı geçmiş geçişleri yetersiz.'
    for i, case in enumerate(cases):
        if cancelled.is_set(): raise InterruptedError('Tarama durduruldu.')
        findings = []
        if is_native:
            value = native.review(case, corpus)
            native_rows = native.finding_rows(value)
            for f in native_rows:
                facts=f.get('facts', [x for x in value.get('facts', []) if x['id'] in f.get('fact_ids', [])])
                # Base findings cite computed facts; retain their original
                # record links rather than dropping them at the library boundary.
                evidence_ids=f.get('evidence_ids') or f.get('event_ids') or list(dict.fromkeys(
                    identity for fact in facts for identity in fact.get('evidence_ids',[])))
                calculation=f.get('calculation') or {}
                observation=f.get('observation') or '; '.join(f'{k}: {v}' for k,v in calculation.items() if not isinstance(v,(dict,list))) or f.get('reason','Kayıt incelemesi gerekli.')
                findings.append({'id': str(f.get('id', f.get('finding_id', len(findings)))), 'control': f.get('control', 'native'),
                    'origin': f.get('origin', 'rule'), 'status': f['status'], 'title': f.get('title', f.get('control', 'İnceleme')),
                    'observation': observation,
                    'facts': facts or [{'label':k,'value':v} for k,v in calculation.items() if not isinstance(v,(dict,list))],
                    'calculation': f.get('calculation'),
                    'evidence_ids': evidence_ids,
                    'source_ids': [r['source_id'] for r in f.get('legal_references', f.get('arguments', []))],
                    'explanation': observation,
                    'legal_verdict':'not_determined'})
            if value.get('process_review'):
                learning=value['process_review']['learning']; models=learning.get('models',[])
                trained = {'state':'native_historical_model' if any(m.get('state') in ('trained','fitted') for m in models) else 'insufficient_reference',
                           'method':learning.get('method'),
                           'detail':learning, 'labels_used_for_training':False,
                           'train_used':sum(len(m.get('train_process_ids',[])) for m in models),
                           'calibration_used':sum(len(m.get('calibration_process_ids',[])) for m in models),
                           'scored_cases':len(learning.get('scores',[])),'score_unit':'process'}
                process={'state':'evaluated' if value['process_review']['processes'] else 'not_applicable',
                         'precision':value['process_review']['precision'],'processes':len(value['process_review']['processes'])}
        else:
            findings = rules(case, entry) + waiting.get(i, [])
            score = scored.get(i)
            supervised=trained.get('labels_used_for_training',False)
            flagged=score is not None and (score>=trained['threshold'] if supervised else score>trained['threshold'])
            if flagged:
                comparisons=[]
                for field, reference_stats in trained.get('raw_training_baselines',{}).items():
                    observed=number(case['values'].get(field))
                    if observed is not None and not reference_stats['p05']<=observed<=reference_stats['p95']:
                        comparisons.append({'label':field+' · gözlenen / öğrenme medyanı / %5–%95 aralığı',
                            'value':f'{observed:.6g} / {reference_stats["median"]:.6g} / [{reference_stats["p05"]:.6g}, {reference_stats["p95"]:.6g}]'})
                findings.append(finding('supervised_classifier' if supervised else 'isolation_forest', 'machine_learning', 'Öğrenilmiş modelde inceleme adayı' if supervised else 'Öğrenilmiş modelde olağandışı kayıt',
                    f'Ayrı doğrulama bölümünde seçilen karar eşiği: {trained["threshold"]:.6f}.' if supervised else f'Ayrı kalibrasyon grubunun %95 skor sınırı: {trained["threshold"]:.6f}.',
                    (f'{trained["method"]} model skoru {score:.6f}; eşik {trained["threshold"]:.6f}. Öğrenme etiketleri hedef/normal referans olarak, doğrulama etiketleri eşik seçiminde kullanıldı. Bu kaydın etiketi model/eşik seçiminde kullanılmadı. Skor kalibre edilmiş olasılık değildir.' if supervised else
                     f'Bu kaydın Isolation Forest skoru {score:.6f}; eşik {trained["threshold"]:.6f}. Etiket öğrenmede ve eşikte kullanılmadı.'), case['records'],
                    [{'label':'Model skoru','value':f'{score:.6f}'},{'label':'Kalibrasyon eşiği','value':f'{trained["threshold"]:.6f}'},*comparisons[:3]]))
                if i in local_inspection:
                    findings[-1]['local_sensitivity']=local_inspection[i]
        status = 'review_candidate' if any(f['status']=='review_candidate' for f in findings) else 'insufficient_evidence' if findings else 'no_signal'
        rows.append({'case_id':case['id'], 'status':status, 'findings':findings,
                     'model_scored':i in scored or bool(is_native and value.get('process_review',{}).get('learning',{}).get('scores'))})
        counts[status]+=1
        counts.update('origin:'+f['origin'] for f in findings)
        if i % 100 == 0: progress('analyzing', i+1)
    evaluation = None
    if entry.get('labels_available') and scored:
        # Evaluation targets participate only here, after prediction/selection.
        labels = registry.load(entry, labels=True)
        evaluation = metrics(rows, labels, {cases[i]['id'] for i in scored},{cases[i]['id']:v for i,v in scored.items()})
        if not is_native and trained.get('baseline'):
            baseline_rows=[{'case_id':cases[i]['id'],'findings':[{'origin':'machine_learning'}] if score>baseline['threshold'] else []} for i,score in baseline_scores.items()]
            trained['baseline']={**baseline,'evaluation':metrics(baseline_rows,labels,{cases[i]['id'] for i in baseline_scores},{cases[i]['id']:v for i,v in baseline_scores.items()})}
    coverage = {
        'preparation': {'state':'completed', 'reason':'Kaynak kimliği, tekil kimlikler ve alan eşlemesi doğrulandı.'},
        'rules': {'state':'completed' if is_native or entry['checks'] else 'not_applicable', 'reason':'Mevcut kapsam motoru.' if is_native else 'Yalnız kaynak alanlarıyla tanımlanabilen aritmetik kontroller.'},
        'ml': {'state':trained['state'], 'reason':'Denetimli: öğrenme etiketleri hedef, ayrı doğrulama model/eşik seçimi; değerlendirme etiketi seçime katılmaz.' if trained.get('labels_used_for_training') else 'Etiketsiz: etiketler öğrenme/eşikte kullanılmaz; gerçek model kimliği rapordadır.'},
        'process': process,
        'rag': {'state':'available_on_selected_case' if is_native else 'scope_abstention', 'reason':'Kurum/işlem/tarih kapısı seçili kayıtta yeniden uygulanır.' if is_native else 'Türkiye kurum ve işlem kapsamı bu yabancı/belirsiz kaynaktan çıkarılamaz.'},
        'llm': {'state':'not_requested', 'reason':'Gerçek yerel model çağrısı seçili kayıt için ayrıca yapılır; hazır gerekçe LLM üretimi değildir.'}}
    if entry['id']=='eu_cartels':
        coverage['rag']={'state':'available_on_selected_case','reason':'Doğrulanan ülke/yıl için AB rekabet hukuku koşullu bağlamı; işlem tarihindeki uygulanabilirlik ve ihlal ispatı değildir.'}
    result = wire({'dataset_id':entry['id'], 'input_sha256':entry['input_sha256'], 'engine_sha256':identity(),
                   'counts':{'cases':len(cases), 'source_records':entry['source_records'], **dict(counts)},
                   'model':trained, 'coverage':coverage, 'evaluation':evaluation, 'rows':rows,
                   'limitations':['İşaretsiz kayıt normal olarak doğrulanmış değildir.',
                     'Kaynak aileleri veya aynı kaynağın bölümleri bağımsız başarı gibi toplanmaz.',
                     'Görülmüş kaynaklarda keşif kontrolüdür; bağımsız kör test veya hukuk doğruluğu değildir.']})
    result['analysis_sha256'] = registry.digest(result)
    return result
