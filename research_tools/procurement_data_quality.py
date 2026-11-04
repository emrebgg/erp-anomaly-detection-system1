"""Build a deduplicated multi-control dataset with dependency-safe partitions.

The original developer regression suite and frozen model experiments are read
only. Labels remain developer expectations, not experts' legal conclusions.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import zipfile

from procurement_legal.analysis_identity import engine_fingerprint
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from payables_system2.protocol import canonical
from .procurement_challenge_data import generate

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'docs/benchmarks/procurement_data_v2'
LEGACY = ROOT/'docs/benchmarks/procurement_study_v1'
PARTITION_SEED = 'procurement-data-v2-groups-20261102'


def digest(value): return hashlib.sha256(canonical(value).encode()).hexdigest()
def file_sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def normalise(value):
    body = ReviewRequest.model_validate(value).model_dump(mode='json', exclude={'provider'})
    for key in ('invoices','orders','payments','receipts','invoice_lines','order_lines','receipt_lines'):
        body[key].sort(key=lambda r: r['id'])
    return body


class Groups:
    def __init__(self): self.parent = {}
    def root(self, key):
        self.parent.setdefault(key, key)
        if self.parent[key] != key: self.parent[key] = self.root(self.parent[key])
        return self.parent[key]
    def union(self, a, b):
        a, b = self.root(a), self.root(b)
        if a != b: self.parent[max(a,b)] = min(a,b)


def merge(sources):
    groups = Groups(); cases = {}; questions = {}; source_ids = set(); original_groups = set()
    for origin, items, answers in sources:
        labels = {r['id']: r['checks'] for r in answers}
        if len(labels) != len(answers) or {r['id'] for r in items} != set(labels): raise ValueError('source_label_identity_mismatch')
        for item in items:
            source_id = (origin,item['id'])
            if source_id in source_ids: raise ValueError('duplicate_source_id')
            source_ids.add(source_id)
            source_group = origin+':'+item['group_id']; original_groups.add(source_group); groups.root(source_group)
            body = normalise(item['input']); checksum = digest(body); identity = 'DQ2-'+checksum[:24]
            record = cases.setdefault(checksum, {'id':identity, 'input_sha256':checksum, 'input':body, 'source_cases':[]})
            if record['source_cases']: groups.union(source_group,record['source_cases'][0]['source_group'])
            record['source_cases'].append({'origin':origin, 'id':item['id'], 'family':item['family'],
                'variant':item['variant'], 'source_group':source_group})
            seen_controls = set()
            for label in labels[item['id']]:
                control = label['control']
                if (not isinstance(control,str) or not control or label['expected'] not in
                        ('review_candidate','no_signal','insufficient_evidence')
                        or len(label['permitted_sources'])!=len(set(label['permitted_sources']))):
                    raise ValueError('invalid_control_expectation')
                if control in seen_controls: raise ValueError('duplicate_control_annotation')
                seen_controls.add(control)
                key = (identity,control)
                target = questions.setdefault(key, {'case_id':identity, 'control':control, 'expected':label['expected'],
                    'permitted_sources':sorted(label['permitted_sources']), 'source_annotations':[]})
                if target['expected'] != label['expected'] or target['permitted_sources'] != sorted(label['permitted_sources']):
                    raise ValueError('conflicting_annotations_for_identical_input')
                target['source_annotations'].append({'origin':origin, 'id':item['id'], 'family':item['family'], 'variant':item['variant']})
    components = defaultdict(list)
    for key in original_groups: components[groups.root(key)].append(key)
    group_ids = {root:'G-'+digest(sorted(keys))[:24] for root,keys in components.items()}
    assignments = {}
    for checksum, record in sorted(cases.items()):
        component = groups.root(record['source_cases'][0]['source_group'])
        record['group_id'] = group_ids[component]
        bucket = int(digest({'seed':PARTITION_SEED,'group_id':record['group_id']})[:12],16)%10
        assignments[record['id']] = 'development' if bucket < 6 else 'validation' if bucket < 8 else 'evaluation'
    items = sorted(cases.values(), key=lambda r:r['id'])
    labels = sorted(questions.values(),key=lambda r:(r['case_id'],r['control']))
    audit = {'source_cases':len(source_ids), 'unique_inputs':len(items), 'duplicate_input_rows':len(source_ids)-len(items),
             'original_related_groups':len(original_groups), 'connected_groups':len(components),
             'control_questions':len(labels), 'source_annotations':sum(len(r['source_annotations']) for r in labels),
             'repeated_control_annotations':sum(len(r['source_annotations'])-1 for r in labels),
             'duplicate_groups': [{'case_id':r['id'], 'source_cases':r['source_cases']} for r in items if len(r['source_cases'])>1]}
    return items, labels, assignments, audit


def load_sources():
    from procurement_legal.study import verified_bundle
    legacy = verified_bundle()
    old_items = legacy['inputs']['items']
    old_answers = [{'id':r['id'], 'checks':[{k:r[k] for k in ('control','expected','permitted_sources')}]} for r in legacy['answers']['items']]
    richer, labels = generate()
    return [('v1',old_items,old_answers),('richer_v2',richer,labels)]


def evaluation(items, labels):
    corpus = Corpus(); indexed = defaultdict(list)
    for row in labels: indexed[row['case_id']].append(row)
    outcomes = []
    for index,item in enumerate(items):
        result = analyze(ReviewRequest.model_validate(item['input']),corpus=corpus)
        statuses = {r['id']:r['status'] for r in result['controls']}
        for label in indexed[item['id']]:
            permitted = sorted({r['source_id'] for f in result['findings'] if f['control']==label['control']
                for r in f['legal_references'] if r['applicability']['eligibility']=='candidate' and r['applicability']['temporal_status']=='verified'})
            outcomes.append({**label, 'actual':statuses.get(label['control']), 'actual_sources':permitted,
                'passed':statuses.get(label['control'])==label['expected'], 'source_policy_passed':permitted==label['permitted_sources']})
        if (index+1)%200==0: print(f'evaluated {index+1}/{len(items)} unique inputs',flush=True)
    disagreement = [r for r in outcomes if not r['passed']]
    return {'unique_inputs':len(items), 'control_questions':len(outcomes), 'matched':sum(r['passed'] for r in outcomes),
        'source_policy_matched':sum(r['source_policy_passed'] for r in outcomes),
        'actual_status_counts':dict(Counter(r['actual'] for r in outcomes)),
        'expected_status_counts':dict(Counter(r['expected'] for r in outcomes)),
        'disagreement_counts':dict(Counter(r['control']+':'+str(r['expected'])+'->'+str(r['actual']) for r in disagreement)),
        'disagreements':disagreement, 'outcomes':outcomes,
        'interpretation':'Developer expectations compared with the current conservative control-summary policy; disagreements are preserved, not relabelled as successes.'}


def verify(folder):
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    for filename,expected in manifest['files'].items():
        if Path(filename).name != filename or file_sha(folder/filename)!=expected: raise ValueError('dataset_file_hash_mismatch')
    inputs = json.loads((folder/'inputs.json').read_text(encoding='utf-8'))
    labels = json.loads((folder/'answers.json').read_text(encoding='utf-8'))['items']
    assignments = json.loads((folder/'partitions.json').read_text(encoding='utf-8'))['assignments']
    items = inputs['items']; ids = {r['id'] for r in items}
    if len(ids)!=len(items) or set(assignments)!=ids: raise ValueError('partition_identity_mismatch')
    if len({r['input_sha256'] for r in items})!=len(items): raise ValueError('duplicate_normalised_input')
    group_partitions = defaultdict(set); source_groups = defaultdict(set); source_ids = set()
    for item in items:
        if digest(normalise(item['input']))!=item['input_sha256']: raise ValueError('input_digest_mismatch')
        if item['id']!='DQ2-'+item['input_sha256'][:24]: raise ValueError('case_content_identity_mismatch')
        if assignments[item['id']] not in ('development','validation','evaluation'): raise ValueError('unknown_partition')
        group_partitions[item['group_id']].add(assignments[item['id']])
        for source in item['source_cases']:
            key=(source['origin'],source['id'])
            if key in source_ids: raise ValueError('duplicate_source_provenance')
            source_ids.add(key); source_groups[source['source_group']].add(item['group_id'])
    if any(len(values)!=1 for values in group_partitions.values()): raise ValueError('related_group_leakage')
    if any(len(values)!=1 for values in source_groups.values()): raise ValueError('original_group_was_split')
    if any(r['case_id'] not in ids for r in labels): raise ValueError('orphan_answer')
    if len({(r['case_id'],r['control']) for r in labels})!=len(labels): raise ValueError('duplicate_control_question')
    if inputs['independent_holdout'] is not False or inputs['expert_validated'] is not False: raise ValueError('false_validation_claim')
    return {'files_verified':len(manifest['files']), 'unique_inputs':len(items), 'groups':len(group_partitions), 'related_group_leakage':False}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path,default=OUTPUT); p.add_argument('--verify',action='store_true'); a=p.parse_args()
    if a.verify: print(json.dumps(verify(a.output))); return
    if a.output.exists(): raise FileExistsError('preserve_existing_dataset_choose_new_directory')
    sources = load_sources(); items,labels,assignments,audit = merge(sources)
    _,_,_,old_audit = merge(sources[:1]); audit['legacy_v1'] = old_audit
    metadata = {'version':'procurement_data_v2','kind':'developer_synthetic_multicontrol', 'synthetic':True,
        'independent_holdout':False, 'expert_validated':False,'real_hospital_performance':False, 'legal_accuracy':None,
        'generated_at':datetime.now(timezone.utc).isoformat(), 'engine_sha256':engine_fingerprint(),
        'registry_sha256':Corpus().registry_sha256, 'labels_seen_during_development':True}
    report = evaluation(items,labels)
    a.output.mkdir(parents=True)
    write(a.output/'inputs.json',{**metadata,'items':items})
    write(a.output/'answers.json',{'kind':'separate_developer_expectations','items':labels})
    group_counts = {part:len({r['group_id'] for r in items if assignments[r['id']]==part}) for part in ('development','validation','evaluation')}
    write(a.output/'partitions.json',{'seed':PARTITION_SEED,'independent_holdout':False,
        'method':'content-hash assignment of connected original case groups; approximate 60/20/20, not label-stratified',
        'case_counts':dict(Counter(assignments.values())),'group_counts':group_counts,'assignments':assignments})
    write(a.output/'quality.json',{**metadata,**audit})
    write(a.output/'evaluation.json',{**metadata,**report})
    write(a.output/'expert_records_only.json',{**metadata,'purpose':'records only, ungraded human review preparation',
        'items':[{'case_id':r['id'],'input':r['input'],'review':{'reviewer':None,'anomaly_assessment':None,'legal_reference_assessment':None,'notes':None}} for r in items]})
    readme='''# Satın alma veri seti V2

Eski kontrol vakalarının girdileri tekilleştirildi, tüm kontrol etiketleri ayrı dosyada korundu. Taksit, banka ters kaydı, kısmi kabul, iade, alacak zinciri, çoklu fatura, birim/KDV farkı ve birlikte görülen işaretler eklendi.

`inputs.json` içindeki yalnız `items[].input` inceleme API'sine gönderilir. Metadata, kaynak kimliği, grup ve `answers.json` modele gönderilmez. Eğitim girdisi olarak ham kimlik, senaryo adı ve cevap alanları kullanılmaz.

`partitions.json` ilişkili sürümleri ve aynı girdiyi paylaşan kaynak gruplarını aynı bölümde tutar. Bölümler geliştirme sırasında görüldü; bağımsız kör test veya gerçek kurum genellemesi değildir. Aynı fiziksel girdi birden fazla kontrol sorusu taşıyabilir.

`evaluation.json` beklenen davranış ile mevcut motoru karşılaştırır. Uyuşmayan sonuçlar değiştirilmedi veya çıkarılmadı. Bekleyen/iptal/alacak kayıtlarında katı kontrol özeti çekimser kalabilir; bu, otomatik hile alarmı anlamına gelmez. Uzman hukuki başarı puanı yoktur.

`expert_records_only.json` otomatik cevap veya model çıktısı içermez. İnsan alanları boştur. Bu dosyanın hazırlanması uzman doğrulaması veya bağımsız örneklem oluşturmaz.

Kontrol: `python -m research_tools.procurement_data_quality --verify`. Yeni sürüm için farklı `--output` kullanın. Kaynak V1 ve kilitli model deneyleri değiştirilmez.
'''
    (a.output/'README.md').write_text(readme,encoding='utf-8',newline='\n')
    files={path.name:file_sha(path) for path in a.output.iterdir() if path.is_file()}
    write(a.output/'manifest.json',{'version':'procurement_data_v2','files':files,
        'source_files':{str(path.relative_to(ROOT)).replace('\\','/'):file_sha(path) for path in
            [LEGACY/'inputs.json',LEGACY/'answers.json',Path(__file__),ROOT/'research_tools/procurement_challenge_data.py']},
        'independent_holdout':False,'expert_validated':False})
    checked=verify(a.output)
    archive_name='satinalma-veri-v2-2026-11-02.zip' if a.output.resolve()==OUTPUT.resolve() else a.output.name+'-2026-11-02.zip'
    archive=ROOT/'output/meeting'/archive_name; archive.parent.mkdir(parents=True,exist_ok=True)
    if archive.exists(): raise FileExistsError('preserve_existing_archive')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for file in a.output.iterdir(): z.write(file,arcname=file.name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('archive_integrity_failed')
    print(json.dumps({**checked,'source_cases':audit['source_cases'],'control_questions':len(labels),
        'matched':report['matched'],'disagreements':len(report['disagreements']),'new_cases':len(sources[1][1]),
        'partitions':group_counts,'archive':str(archive)},ensure_ascii=False),flush=True)


if __name__=='__main__': main()
