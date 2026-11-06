"""Train/reference/calibration separation; scores are review signals, not truth."""
from collections import defaultdict
from hashlib import sha256
from importlib.metadata import version
from math import ceil

from payables_system2.protocol import canonical, digest

MIN_TRAIN = 20
MIN_CALIBRATION = 10
PARAMETERS = {'n_estimators': 64, 'max_samples': 'auto', 'contamination': 'auto', 'random_state': 2209, 'n_jobs': 1}


def wait_findings(group):
    reference_waits = defaultdict(list)
    for row in group['calibration']:
        maxima = {}
        for wait in row['waits']:
            key=(wait['from_activity'],wait['to_activity']); maxima[key]=max(maxima.get(key,0),wait['days'])
        for key, days in maxima.items(): reference_waits[key].append({'process_id':row['id'],'days':days})
    result=[]
    for row in group['review']:
        if not row['model_eligible']: continue
        for index, wait in enumerate(row['waits']):
            values=reference_waits[(wait['from_activity'],wait['to_activity'])]
            if len(values)<MIN_CALIBRATION: continue
            limit=sorted(v['days'] for v in values)[ceil(.95*(len(values)-1))]
            if wait['days']<=limit: continue
            result.append({'id': f"{row['id']}:wait:{index}", 'process_id': row['id'], 'origin':'process_mining',
                'status':'review_candidate', 'control':'reference_wait', 'reason':'above_reference_edge_wait_quantile',
                'title':'Geçmiş kayıtlara göre uzun adımlar arası bekleme', 'event_ids':wait['from_event_ids']+wait['to_event_ids'],
                'calculation':{**wait,'reference_quantile_days':limit,'reference_processes':values},
                'basis':'separate_calibration_traces_not_a_statutory_deadline','legal_verdict':'not_determined'})
    return result


def learn(body, targets, options, *, model_runtime='live'):
    from .core import traces, FEATURES
    empty = {'method': 'isolation_forest_with_held_out_calibration', 'status': 'not_requested', 'models': [], 'scores': [],
             'findings': [], 'reference_processes': 0, 'purged_processes': [], 'review_quantile': .95, 'real_accuracy': None}
    if options.reference is None: return empty
    reference = options.reference
    if len(canonical(reference.model_dump(mode='json')).encode()) > 256 * 1024: raise ValueError('reference_size')
    if any(getattr(reference.context,k) != getattr(body.context,k) for k in ('country','institution_type','data_origin')):
        raise ValueError('reference_context_mismatch')
    if reference.context.audit_date > body.context.audit_date: raise ValueError('reference_audit_after_current')
    history, unlinked = traces(reference, 'reference')
    result = empty | {'status': 'evaluated', 'reference_processes': len(history), 'unlinked_reference_record_ids': unlinked}
    if not targets or not history: return result | {'status': 'insufficient_reference'}
    if max(r['end'] for r in history) >= min(r['start'] for r in targets): raise ValueError('reference_overlaps_review_period')
    if {tuple((r['buyer_id'],r['order_id'])) for r in targets} & {tuple((r['buyer_id'],r['order_id'])) for r in history}:
        raise ValueError('reference_order_identity_overlap')
    boundary = str(options.calibration_start)
    groups = defaultdict(lambda: {'train': [], 'calibration': [], 'review': []})
    roles = {}
    for row in history:
        role = 'train' if row['end'] < boundary else 'calibration' if row['start'] >= boundary else 'purged'
        roles['reference:'+row['id']] = role
        if role == 'purged': result['purged_processes'].append({'id': row['id'], 'reason': 'trace_crosses_calibration_boundary'}); continue
        if row['model_eligible']: groups[tuple(row['cohort'])][role].append(row)
    for row in targets: groups[tuple(row['cohort'])]['review'].append(row)
    # An invoice identity cannot be both a learned/calibration document and a
    # target document, even if it has different exported row/order identifiers.
    key_roles = defaultdict(set)
    key_processes = defaultdict(set)
    for role in ('train','calibration','review'):
        for group in groups.values():
            for row in group[role]:
                for key in row['invoice_keys']:
                    key_roles[tuple(key)].add(role)
                    key_processes[tuple(key)].add(('current' if role=='review' else 'reference',row['id']))
    overlapping = {key for key, found in key_roles.items() if len(found)>1}
    shared_processes = {key for key,found in key_processes.items() if len(found)>1}
    for group in groups.values():
        for role in ('train','calibration','review'):
            keep = []
            for row in group[role]:
                if any(tuple(key) in shared_processes for key in row['invoice_keys']):
                    reason='invoice_identity_crosses_partitions' if any(tuple(key) in overlapping for key in row['invoice_keys']) else 'invoice_identity_shared_by_processes'
                    result['purged_processes'].append({'id': ('reference:' if role!='review' else '')+row['id'], 'reason':reason})
                else: keep.append(row)
            group[role] = keep
    for group in groups.values(): result['findings'].extend(wait_findings(group))
    if model_runtime=='unavailable': return result | {'status':'model_library_unavailable'}
    try:
        import numpy as np
        from sklearn.ensemble import IsolationForest
        from threadpoolctl import threadpool_limits
        versions = {name: version(name) for name in ('scikit-learn','numpy','scipy','joblib','threadpoolctl')}
    except ImportError:
        return result | {'status': 'model_library_unavailable'}
    result['runtime_versions'] = versions
    for cohort, group in sorted(groups.items()):
        if not group['review']: continue
        train = sorted(group['train'],key=lambda r:r['id']); calibration = sorted(group['calibration'],key=lambda r:r['id'])
        info = {'cohort': list(cohort), 'train_process_ids': [r['id'] for r in train], 'calibration_process_ids': [r['id'] for r in calibration],
                'parameters': dict(PARAMETERS), 'feature_names': FEATURES, 'threshold': None, 'tree_sha256': None,
                'state': 'insufficient_reference', 'minimum_train': MIN_TRAIN, 'minimum_calibration': MIN_CALIBRATION}
        result['models'].append(info)
        eligible = [r for r in group['review'] if r['model_eligible']]
        if len(train)<MIN_TRAIN or len(calibration)<MIN_CALIBRATION: continue
        x = np.array([[r['features'][f] for f in FEATURES] for r in train], dtype=float)
        if not np.ptp(x,axis=0).any(): info['state']='constant_reference'; continue
        cal = np.array([[r['features'][f] for f in FEATURES] for r in calibration],dtype=float)
        with threadpool_limits(limits=1):
            model = IsolationForest(**PARAMETERS).fit(x)
            calibration_scores = -model.score_samples(cal)
            threshold = float(np.quantile(calibration_scores,.95,method='higher'))
            scores = -model.score_samples(np.array([[r['features'][f] for f in FEATURES] for r in eligible],dtype=float)) if eligible else []
        trees = [{'left': tree.tree_.children_left.tolist(), 'right': tree.tree_.children_right.tolist(),
                  'feature': tree.tree_.feature.tolist(), 'threshold': tree.tree_.threshold.tolist(),
                  'samples': tree.tree_.n_node_samples.tolist()} for tree in model.estimators_]
        info.update(state='fitted', threshold=threshold, tree_sha256=digest(trees), calibration_scores=[float(s) for s in calibration_scores],
                    training_matrix_sha256=digest(x.tolist()), calibration_matrix_sha256=digest(cal.tolist()))
        for row, score in zip(eligible,scores):
            value = {'process_id': row['id'], 'score': float(score), 'threshold': threshold, 'flag': bool(score>threshold),
                     'model_tree_sha256': info['tree_sha256'], 'features': row['features']}
            result['scores'].append(value)
            if value['flag']:
                result['findings'].append({'id': row['id']+':isolation_forest', 'process_id': row['id'], 'origin': 'machine_learning',
                    'status': 'review_candidate', 'control': 'isolation_forest', 'reason': 'above_reference_calibration_quantile',
                    'title': 'Geçmiş süreç örüntüsüne göre istatistiksel aday', 'event_ids': [e['id'] for e in row['events']],
                    'calculation': value, 'basis': 'past_reference_training_and_separate_calibration', 'legal_verdict': 'not_determined'})
    return result
