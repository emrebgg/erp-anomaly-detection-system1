"""Deterministic scale acceptance against an explicitly isolated running local release.

Uses synthetic documents only. Never targets port 8780 or an implicit store.
The corpus is many complete independent files, not slices of one annual budget.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import gzip
from pathlib import Path
import statistics
import sys
import time
from uuid import uuid4
from urllib.parse import urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from procurement_budget.schemas import BudgetRequest
from procurement_legal.schemas import ReviewRequest


def context():
    return dict(country='TR', institution_type='public_hospital', procurement_scope='included',
                budget_scope='included', acceptance_scope='included', scope_reference='SYNTHETIC-SCOPE',
                acceptance_scope_reference='SYNTHETIC-CONTRACT', audit_date='2026-11-01', data_origin='synthetic_demo')


def procurement(n, seed=0, dense=False):
    p = dict(context=context(), provider='template', receipts_complete=True, payments_complete=True,
             order_lines_complete=True, invoice_lines_complete=True, receipt_lines_complete=True,
             **{k: [] for k in ('orders', 'invoices', 'payments', 'receipts', 'order_lines', 'invoice_lines', 'receipt_lines')})
    for i in range(n):
        k = f'{seed}-{i}'; o, inv, r = 'O'+k, 'I'+k, 'R'+k
        risky = dense or (i+seed) % 10 == 0
        amount = '110.00' if risky else '100.00'
        parties = dict(buyer_id='B'+k, supplier_id='S'+k)
        p['orders'].append(dict(id=o, **parties, date='2026-10-01', amount='100.00', currency='TRY', method='open', status='active'))
        p['invoices'].append(dict(id=inv, **parties, invoice_no='N'+k, order_id=o, date='2026-10-03', amount=amount, currency='TRY', status='issued'))
        p['payments'].append(dict(id='P'+k, invoice_id=inv, date='2026-10-07', amount=amount, currency='TRY', kind='settlement', status='completed', bank_reference='BANK'+k))
        p['receipts'].append(dict(id=r, order_id=o, date='2026-10-02', accepted=True))
        for j in range(2):
            ol='L'+k+'-'+str(j); product='PRODUCT'+str(j)
            p['order_lines'].append(dict(id=ol, order_id=o, product_id=product, unit='adet', quantity='5', unit_price='10', currency='TRY', price_basis='excluding_vat', agreement_reference='SYNTHETIC'))
            p['invoice_lines'].append(dict(id='IL'+ol, invoice_id=inv, order_line_id=ol, product_id=product, unit='adet', quantity='6' if risky and j == 0 else '5', unit_price='10', currency='TRY', price_basis='excluding_vat', kind='charge'))
            p['receipt_lines'].append(dict(id='RL'+ol, receipt_id=r, order_line_id=ol, product_id=product, unit='adet', quantity='5', event='delivery'))
    return p


def payment(n, seed=0):
    p=dict(format='procurement_payment_v1', context=context(), provider='template', invoices=[], payments=[], bank_transactions=[], allocations=[], payments_complete=True, bank_extract_complete=True, allocations_complete=True)
    for i in range(n):
        k=f'{seed}-{i}'; parties=dict(buyer_id='B'+k, supplier_id='S'+k)
        p['invoices'].append(dict(id='I'+k, **parties, invoice_no='N'+k, date='2026-10-01', amount='100.00', currency='TRY', status='issued'))
        p['payments'].append(dict(id='P'+k, invoice_id='I'+k, date='2026-10-05', amount='100.00', currency='TRY', kind='settlement', status='completed', bank_reference='REF'+k))
        p['bank_transactions'].append(dict(id='T'+k, account_id='A', transaction_key='TX'+k, bank_reference='REF'+k, **parties, date='2026-10-05', amount='90.00' if (i+seed)%10==0 else '100.00', currency='TRY', direction='debit', status='posted', transaction_type='transfer', purpose='procurement', source_reference='SYNTHETIC-EXTRACT', party_mapping_reference='SYNTHETIC-MAPPING'))
        p['allocations'].append(dict(id='A'+k, payment_id='P'+k, bank_transaction_id='T'+k, reference='SYNTHETIC'))
    return p


def tender(n, seed=0, notices=10):
    p=dict(format='procurement_tender_v1', context=context(), provider='template', tenders=[])
    for i in range(n):
        k=f'{seed}-{i}'
        p['tenders'].append(dict(id='T'+k, procedure='open', approval_date='2026-10-01', approval_reference='SYNTHETIC', contract_date='2026-10-04' if (i+seed)%2==0 else '2026-10-25', contract_reference='SYNTHETIC', participant_count=notices, notifications_complete=True, special_regime='none_declared', complaint_status='none_declared', notices=[dict(recipient_id=f'N{j}', notice_date='2026-10-02', reference='SYNTHETIC') for j in range(notices)]))
    return p


def contract(n, seed=0, actions=10):
    p=dict(format='procurement_contract_v1', context=context(), provider='template', contracts=[])
    for i in range(n):
        k=f'{seed}-{i}'
        inc=[dict(id=f'INC{j}', decision_date='2026-09-15', amount='30000.00' if (i+seed)%2==0 else '1000.00', currency='TRY', status='approved', reference='SYNTHETIC', unforeseen_necessity='met', within_original_project='met', inseparable='met', same_contractor='met', conditions_reference='SYNTHETIC') for j in range(actions-2)]
        transfers=[dict(id=f'TR{j}', transfer_date='2026-10-01', reference='SYNTHETIC', written_permission='not_met' if (i+seed)%2==0 else 'met', permission_date='2026-09-30', permission_reference='SYNTHETIC', compulsory_reason='met', initial_tender_qualifications='met', conditions_reference='SYNTHETIC') for j in range(2)]
        p['contracts'].append(dict(id='C'+k, contract_date='2026-09-01', reference='SYNTHETIC', contract_scope='included', scope_reference='SYNTHETIC', procurement_method='tender', subject='goods', pricing='unit_price', amount='1000000.00', currency='TRY', amount_basis='original_contract_prices_excluding_vat', special_regime='none_declared', increases_complete=True, transfer_documents_complete=True, increases=inc, transfers=transfers))
    return p


def budget(n, seed=0, scopes=1, dense_dates=False):
    p=dict(format='procurement_annual_budget_v1', context=context(), provider='template', scopes=[])
    for s in range(scopes):
        owner=f'OWNER{seed}-{s}'
        spend=[]
        for i in range(n):
            spend.append(dict(id=f'S{i}', transaction_key=f'TX{i}', budget_owner_id=owner, category='goods', spending_date=(date(2026,1,2)+timedelta(days=i%(290 if dense_dates else 12))).isoformat(), amount=str(100000+(seed%7)*100), currency='TRY', procedure='direct_22d', purpose='ordinary', status='cancelled' if i%17==0 else 'completed', vat_basis='excluding_vat', reference='SYNTHETIC'))
        p['scopes'].append(dict(id=f'G{s}', budget_owner_id=owner, year=2026, category='goods', budget_holder_confirmed='yes', budget_kind='public_budget', scope_reference='SYNTHETIC', standard_regime='yes', limit_location='metropolitan', location_reference='SYNTHETIC', calculation_basis_reference='SYNTHETIC', appropriations_complete=True, spending_complete=True, opinions_complete=True, appropriations=[dict(id='OPENING', effective_date='2026-01-01', amount='100000000.00', reference='SYNTHETIC', start_of_day_confirmed=True)], spending=spend, opinions=[]))
    return p


CONFIG = {
    'procurement': ('/api/procurement-legal/review', '/api/procurement-legal/import-preview', None, procurement),
    'payment': ('/api/operator/payments/review', '/api/operator/payments/import-preview', 'payment_review', payment),
    'tender': ('/api/operator/tenders/review', '/api/operator/tenders/import-preview', 'tender_review', tender),
    'contract': ('/api/operator/contracts/review', '/api/operator/contracts/import-preview', 'contract_review', contract),
    'budget': ('/api/operator/budgets/review', '/api/operator/budgets/import-preview', 'budget_review', budget),
}


def rows(value):
    if isinstance(value,dict):
        return sum((len(v) + sum(rows(x) for x in v)) if isinstance(v,list) else rows(v) for v in value.values())
    return 0


def compact(value): return json.dumps(value, ensure_ascii=False, separators=(',',':')).encode('utf-8')
def normalized_bytes(schema,payload): return len(json.dumps(schema.model_validate(payload).model_dump(mode='json',exclude_none=True),ensure_ascii=False).encode('utf-8'))
def write(out,name,value): (out/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',required=True); parser.add_argument('--test-store',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True); parser.add_argument('--rounds',type=int,default=24)
    parser.add_argument('--saved-cases',type=int,default=500); parser.add_argument('--skip-model',action='store_true')
    args=parser.parse_args(); target=urlsplit(args.base)
    assert target.scheme=='http' and target.hostname in ('127.0.0.1','localhost') and target.port and target.port!=8780, 'Isolated local test port required.'
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    c=httpx.Client(base_url=args.base,trust_env=False,timeout=330)
    assert Path(c.get('/api/operator/health').json()['storage_path']).resolve()==args.test_store.resolve(), 'Explicit store does not match service.'
    checks=[]; timings=[]; count=0; started=time.monotonic()

    def emit(value):
        checks.append(value); write(out,'progress',dict(checks=checks,rows=count)); print(json.dumps(value,ensure_ascii=False),flush=True)

    def call(module,payload,tag):
        nonlocal count
        path,_,key,_=CONFIG[module]; raw=compact(payload); t=time.monotonic(); r=c.post(path,content=raw,headers={'Content-Type':'application/json'})
        seconds=time.monotonic()-t
        assert r.status_code==200, (tag,r.status_code,r.text[:800])
        value=r.json(); review=value[key] if key else value
        assert len(value['analysis_sha256'])==64 and value['legal_reasoning']['legal_validation'] is False
        if key:
            assert review['legal_validation'] is False and rows(review['input'])==rows(payload), (tag,'lost rows')
            assert review['confirmed_violation_count'] is None if 'confirmed_violation_count' in review else True
        else:
            evidence=value.get('evidence',[])
            assert len({e['id'] for e in evidence})==len(evidence)
        timings.append(dict(module=module,tag=tag,rows=rows(payload),request_bytes=len(raw),response_bytes=len(r.content),seconds=round(seconds,4)))
        count+=rows(payload)
        return value

    def save(value,title):
        hashes={f'expected_{m}_sha256':value[m+'_review']['review_sha256'] for m in ('tender','contract','payment','budget','process') if m+'_review' in value}
        r=c.post('/api/operator/cases',json=dict(session_id=value['review_session_id'],expected_analysis_sha256=value['analysis_sha256'],title=title,actor='Synthetic scale test',**hashes))
        assert r.status_code==200,r.text[:500]
        saved=r.json()['case']; reopened=c.get('/api/operator/cases/'+saved['id']); assert reopened.status_code==200
        reopened=reopened.json(); assert reopened['snapshot']['result']['analysis_sha256']==value['analysis_sha256']
        if hashes:
            for m in ('tender','contract','payment','budget','process'):
                if m+'_review' in value: assert reopened['snapshot']['result'][m+'_review']==value[m+'_review']
        return saved

    # Find practical import limits including schema-added fields; never change product limits.
    import_n=1
    for n in range(1,201):
        if normalized_bytes(ReviewRequest,procurement(n))<=256*1024: import_n=n
    budget_n=1
    for n in range(1,1001):
        if normalized_bytes(BudgetRequest,budget(n))<=240*1024: budget_n=n
        else: break
    sizes={'procurement':[10,100,200], 'payment':[10,100,200], 'tender':[1,20,40], 'contract':[1,20,40], 'budget':[10,100,budget_n]}
    peaks={}; cases={}
    for module,steps in sizes.items():
        for n in steps:
            payload=CONFIG[module][3](n); value=call(module,payload,f'ramp-{n}')
            write(out,module+'-input',payload); write(out,module+'-result',value)
        peaks[module]=value; cases[module]=save(value,'SCALE-PEAK-'+module)
        again=call(module,payload,'determinism')
        key=CONFIG[module][2]
        assert (again[key]['review_sha256'] if key else again['analysis_sha256'])==(value[key]['review_sha256'] if key else value['analysis_sha256'])
        emit(dict(check='ramp_repeat_save',module=module,rows=rows(payload),seconds=timings[-1]['seconds'],passed=True))
    write(out,'peak-cases',cases)

    # Exact arithmetic anomaly oracle, independent of display text or generated explanations.
    pv=peaks['payment']['payment_review']
    bad=[e for e in pv['entries'] if e['control']=='allocation_amount' and e['status']=='review_candidate']
    assert len(bad)==20, ('payment expected 20 known amount mismatches',len(bad))
    good=[e for e in pv['checks'] if e['control']=='allocation_amount' and e['status']=='no_signal']
    assert len(good)==180, ('payment expected 180 balanced transfers',len(good))
    emit(dict(check='payment_amount_oracle',mismatches=len(bad),balanced=len(good),passed=True))
    counts=Counter(f['control'] for f in peaks['procurement']['findings'])
    assert counts=={'line_quantity':20,'line_acceptance':20},counts
    tender_signals=[e for e in peaks['tender']['tender_review']['entries'] if e['control']=='standstill' and e['status']=='review_candidate']
    assert len(tender_signals)==20
    increases=[e for e in peaks['contract']['contract_review']['entries'] if e['control']=='increase_limit' and e['status']=='review_candidate']
    assert len(increases)==20
    last=next(e for e in peaks['budget']['budget_review']['entries'] if e['finding_id'].endswith('2026-11-01'))
    expected_total=sum(100000 for i in range(budget_n) if i%17!=0)
    assert any(f['value']==f'{expected_total}.00 TRY' for f in last['facts'])
    emit(dict(check='document_quantity_dates_contract_and_budget_oracles',invoice_quantity=20,paid_quantity=20,early_tender=20,increase_limit=20,budget_completed_total=expected_total,passed=True))

    # Test accepted JSON imports at actual supported scale, preserving every row.
    for module,n in [('procurement',import_n),('payment',200),('tender',40),('contract',40),('budget',budget_n)]:
        payload=CONFIG[module][3](n); t=time.monotonic()
        r=c.post(CONFIG[module][1],files={'file':(f'scale-{module}.json',compact(payload),'application/json')})
        assert r.status_code==200,(module,'import',r.status_code,r.text[:600])
        parsed=r.json()['input']; assert rows(parsed)==rows(payload), (module,'import row loss')
        write(out,module+'-import-input',payload)
        emit(dict(check='large_import',module=module,rows=rows(payload),seconds=round(time.monotonic()-t,3),passed=True))

    # Deliberately oversized / malformed requests must reject without damaging service.
    negatives=[]
    for module in CONFIG:
        payload=CONFIG[module][3](201 if module in ('procurement','payment') else 41 if module in ('tender','contract') else 1001)
        r=c.post(CONFIG[module][0],content=compact(payload),headers={'Content-Type':'application/json'})
        assert r.status_code in (413,422),(module,r.status_code,r.text[:300]); negatives.append(dict(module=module,kind='record_limit',status=r.status_code))
    payload=tender(40); payload['tenders'][0]['notices'].append(dict(recipient_id='EXTRA',notice_date='2026-10-02',reference='SYNTHETIC'))
    r=c.post(CONFIG['tender'][0],json=payload); assert r.status_code==422; negatives.append(dict(module='tender',kind='total_401_notices',status=r.status_code))
    r=c.post(CONFIG['procurement'][0],content=b' '*524289,headers={'Content-Type':'application/json'}); assert r.status_code==413
    r=c.post(CONFIG['procurement'][1],files={'file':('too-large.json',b' '*1048577,'application/json')}); assert r.status_code==422
    payload=procurement(10); payload['orders'][9]['id']=payload['orders'][0]['id']; r=c.post(CONFIG['procurement'][0],json=payload); assert r.status_code==422
    emit(dict(check='oversize_and_duplicate_rejection',cases=negatives,body_limit=413,file_limit=422,duplicate_id=422,passed=True))

    # Many complete independent files; seeded IDs, mixed valid/flagged/cancelled records.
    for turn in range(args.rounds):
        for module in CONFIG:
            n={'procurement':200,'payment':200,'tender':40,'contract':40,'budget':budget_n}[module]
            call(module,CONFIG[module][3](n,100+turn),f'corpus-{turn}')
        if (turn+1)%3==0: emit(dict(check='corpus_progress',files=(turn+1)*5,rows=count,passed=True))

    # Eight concurrent small analyses plus pagination/search at a 500-record store.
    def concurrent(i):
        with httpx.Client(base_url=args.base,trust_env=False,timeout=90) as client:
            t=time.monotonic(); r=client.post(CONFIG['payment'][0],json=payment(20,700+i)); assert r.status_code==200
            return round(time.monotonic()-t,3)
    with ThreadPoolExecutor(max_workers=4) as pool: concurrent_times=list(pool.map(concurrent,range(8)))
    emit(dict(check='concurrent_analyses',requests=8,parallelism=4,seconds=concurrent_times,passed=True))
    initial=c.get('/api/operator/cases').json()['total']
    # Seed volume through the actual validated backup-restore API. The content is
    # one genuinely reviewed snapshot with distinct case/session IDs and metadata.
    # This tests 500 stored records, not 500 independent anomaly scenarios.
    value=call('procurement',procurement(1,10000),'store-volume-fixture')
    fixture=save(value,'SCALE-VOLUME-SOURCE')
    initial+=1
    raw_backup=c.get('/api/operator/backup'); assert raw_backup.status_code==200
    archived=json.loads(gzip.decompress(raw_backup.content))
    source=next(item for item in archived['cases'] if item['case']['id']==fixture['id'])
    prefix='SCALE-VOLUME-'+uuid4().hex[:8]+'-'
    volume=[]
    for i in range(args.saved_cases):
        item=deepcopy(source); identity=str(uuid4())
        item['case'].update(id=identity,session_id=str(uuid4()),title=prefix+f'{i:04d}')
        for event in item['events']: event['case_id']=identity
        volume.append(item)
    batch={**archived,'cases':volume}; packed=gzip.compress(compact(batch),mtime=0)
    t=time.monotonic(); preview=c.post('/api/operator/backup/preview',files={'file':('synthetic-volume.json.gz',packed,'application/gzip')})
    assert preview.status_code==200,preview.text[:500]
    plan=preview.json(); assert plan['new']==args.saved_cases and plan['conflicts']==0
    restored=c.post('/api/operator/backup/restore',json={'preview_id':plan['preview_id']}); assert restored.status_code==200,restored.text[:500]
    assert restored.json()['added']==args.saved_cases and restored.json()['overwritten']==0
    emit(dict(check='bulk_validated_restore',new_cases=args.saved_cases,seconds=round(time.monotonic()-t,3),fixture='one_validated_snapshot_distinct_case_metadata',passed=True))
    total=c.get('/api/operator/cases').json()['total']; assert total==initial+args.saved_cases
    ids=set(); t=time.monotonic()
    for offset in range(0,total,100):
        r=c.get('/api/operator/cases',params=dict(limit=100,offset=offset)).json(); assert r['total']==total
        page_ids={x['id'] for x in r['items']}; assert not ids&page_ids; ids|=page_ids
    assert len(ids)==total
    found=c.get('/api/operator/cases',params={'q':prefix}).json(); assert found['total']==args.saved_cases
    assert c.get('/api/operator/cases',params={'q':'%'}).json()['total']==0
    backup=c.get('/api/operator/backup'); assert backup.status_code==200; (out/'scale-backup.json.gz').write_bytes(backup.content)
    t=time.monotonic(); preview=c.post('/api/operator/backup/preview',files={'file':('scale.json.gz',backup.content,'application/gzip')}); assert preview.status_code==200,preview.text[:200]
    summary=preview.json(); assert summary['total']==total and summary['new']==0 and summary['conflicts']==0,summary
    emit(dict(check='store_pagination_search_backup',cases=total,backup_bytes=len(backup.content),preview_seconds=round(time.monotonic()-t,3),passed=True))

    if not args.skip_model:
        assert c.get('/api/operator/model-status').json()['state']=='available'
        model_payload=procurement(12,33,dense=True); baseline=call('procurement',model_payload,'batch-model-baseline')
        model_payload['provider']='ollama'; generated=call('procurement',model_payload,'live-batch-model')
        assert baseline['findings']==generated['findings']; reasoning=generated['legal_reasoning']
        write(out,'live-batch-model',generated)
        emit(dict(check='live_model_large_findings',findings=len(generated['findings']),mode=reasoning['mode'],attempts=reasoning['attempts'],failure_code=reasoning.get('failure_code'),batch_execution=reasoning.get('batch_execution'),findings_unchanged=True,passed=True))

    by_module={}
    for module in CONFIG:
        values=[t['seconds'] for t in timings if t['module']==module and t['tag'].startswith('corpus-')]
        by_module[module]=dict(files=len(values),median_seconds=round(statistics.median(values),3),max_seconds=max(values)) if values else {}
    result=dict(passed=True,synthetic=True,legal_semantic_validation=False,rows=count,corpus_rows=sum(t['rows'] for t in timings if t['tag'].startswith('corpus-')),api_analyses=len(timings),corpus_files=args.rounds*5,seconds=round(time.monotonic()-started,2),import_procurement_chains=import_n,import_budget_spending=budget_n,by_module=by_module,checks=checks,timings=timings,peak_cases={m:v['id'] for m,v in cases.items()})
    write(out,'summary',result); print(json.dumps({k:v for k,v in result.items() if k not in ('checks','timings')},ensure_ascii=False),flush=True)


if __name__=='__main__': main()
