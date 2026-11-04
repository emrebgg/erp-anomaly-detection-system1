"""Record real local model batch behavior in the three additional procurement stages."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import time
import urllib.request
from procurement_tender.examples import example as tender_example
from procurement_contract.examples import example as contract_example
from procurement_payment.examples import example as payment_example
from procurement_tender.schemas import TenderRequest
from procurement_contract.schemas import ContractRequest
from procurement_payment.schemas import PaymentRequest


def inputs(count=13):
    tender=tender_example(); row=tender['tenders'][0]
    tender['tenders']=[{**deepcopy(row),'id':f'T-{i+1}'} for i in range(count)]
    contract=contract_example();row=contract['contracts'][0];contract['contracts']=[]
    for i in range(count):
        item={**deepcopy(row),'id':f'C-{i+1}'}
        for table in ('increases','transfers'):
            for j,event in enumerate(item[table]):event['id']=f'{table}-{i}-{j}'
        contract['contracts'].append(item)
    payment=payment_example();original=deepcopy(payment)
    for table in ('invoices','payments','bank_transactions','allocations'):payment[table]=[]
    for i in range(count):
        for table in ('invoices','payments','bank_transactions','allocations'):
            for row in original[table]:
                item=deepcopy(row)
                for key in ('id','invoice_id','payment_id','bank_transaction_id','bank_reference','transaction_key'):
                    if key in item:item[key]=f'{i}-{item[key]}'
                payment[table].append(item)
    return [(kind,model.model_validate({**body,'provider':'ollama'}).model_dump(mode='json',exclude_none=True))
            for kind,model,body in [('tender',TenderRequest,tender),('contract',ContractRequest,contract),('payment',PaymentRequest,payment)]]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--base',default='http://127.0.0.1:8788')
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--calls',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    rows=[]
    cases=inputs();(args.output/'plan.json').write_text(json.dumps({'synthetic_capacity_cases':True,'cases':cases},ensure_ascii=False,indent=2),encoding='utf-8')
    for kind,body in cases:
        before=len(json.loads(args.calls.read_text(encoding='utf-8'))) if args.calls.exists() else 0
        start=time.monotonic();request=urllib.request.Request(args.base+f'/api/operator/{kind}s/review',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(request,timeout=240) as response: result=json.load(response)
        (args.output/(kind+'-response.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        value=result[kind+'_review'];meta=value['generation']
        assert meta['eligible_findings']>12 and meta['model_findings']+meta['template_findings']==meta['eligible_findings']
        assert value['mode'] in ('llm_selection','llm_partial')
        if kind=='payment':assert value['source_promotion_allowed'] is False and value['llm_role']=='follow_up_selection_only'
        calls=json.loads(args.calls.read_text(encoding='utf-8'))[before:]
        assert all(not c['injected_failure'] for c in calls)
        row={'kind':kind,'mode':value['mode'],'eligible_findings':meta['eligible_findings'],'model_findings':meta['model_findings'],
             'template_findings':meta['template_findings'],'post_attempts':value['attempts'],'forwarded_posts':sum(c['forwarded_to_ollama'] for c in calls),
             'injected_failures':0,'elapsed_seconds':round(time.monotonic()-start,3),'legal_accuracy_measured':False}
        rows.append(row);print(json.dumps(row),flush=True)
    (args.output/'report.json').write_text(json.dumps({'passed':True,'cases':rows},indent=2),encoding='utf-8')


if __name__=='__main__':main()
