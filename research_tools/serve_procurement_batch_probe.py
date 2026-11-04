"""Isolated local UI probe with recorded Ollama calls and optional fault injection.

This helper is never included in the user release. It uses only synthetic inputs.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uvicorn
import procurement_desktop.app as desktop
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from copy import deepcopy


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8783)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--fail-at',type=int,default=0)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    base=deepcopy(next(e['payload'] for e in examples()['items'] if e['id']=='approval_sequence'))
    order=deepcopy(base['orders'][0])
    for table in ('orders','invoices','payments','receipts'):base[table]=[]
    for i in range(25):base['orders'].append({**deepcopy(order),'id':f'ORDER-{i+1}','need_id':f'NEED-{i+1}'})
    base['provider']='ollama'
    (args.output/'input.json').write_text(json.dumps(ReviewRequest.model_validate(base).model_dump(mode='json',exclude_none=True),ensure_ascii=False,indent=2),encoding='utf-8')
    original=desktop.local_model_client;requests=[]
    class Recorded:
        def __init__(self,settings):self.client=original(settings)
        def close(self):self.client.close()
        def verify_free(self):return self.client.verify_free()
        def request(self,method,path,**kwargs):
            record={'request_number':len(requests)+1,'method':method,'path':path,'body':kwargs.get('json'),
                    'started_at':datetime.now(timezone.utc).isoformat(),'injected_failure':False,'forwarded_to_ollama':False}
            requests.append(record)
            try:
                if args.fail_at and len(requests)==args.fail_at:
                    record['injected_failure']=True
                    raise ValueError('injected_batch_failure')
                record['forwarded_to_ollama']=True
                result=self.client.request(method,path,**kwargs);record['response']=result
                return result
            finally:
                (args.output/'model-calls.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2),encoding='utf-8')
    desktop.local_model_client=Recorded
    uvicorn.run(desktop.create_app(folder=args.output/'records'),host='127.0.0.1',port=args.port,log_level='warning')


if __name__=='__main__':main()
