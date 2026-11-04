import json

import httpx
import pytest

from payables_system2_v2.client import Client,Settings
from payables_system2_v2.protocol import validate,schema_for
from tests.test_payables_system2_v2_protocol import base,verdict


def test_schema_requires_numeric_fact_field_instead_of_defaulting_to_empty():
    schema=schema_for(base())['$defs']['Claim']
    assert 'fact_ids' in schema['required']
    assert schema['properties']['fact_ids']['minItems']==1


def test_one_contract_repair_preserves_first_output_and_total_usage():
    captured=[]
    bad=verdict();bad['claims'][0].pop('fact_ids')
    def handle(request):
        captured.append(json.loads(request.content))
        content=bad if len(captured)==1 else verdict()
        return httpx.Response(200,json={'done':True,'done_reason':'stop','message':{'content':json.dumps(content)},
                                        'prompt_eval_count':10,'eval_count':20,'model':'fixed'})
    client=Client(Settings('ollama','qwen3.5:9b-q8_0',None,1800),transport=httpx.MockTransport(handle))
    try:answer=client.infer(base())
    finally:client.close()
    assert len(captured)==2 and len(answer['attempts'])==2
    assert answer['attempts'][0]['validation_error'] and answer['attempts'][1]['validation_error'] is None
    assert answer['usage']=={'input_tokens':20,'output_tokens':40}
    assert captured[1]['messages'][-2]['role']=='assistant'
    assert 'SAME supplied evidence' in captured[1]['messages'][-1]['content']
    assert validate(answer['text'],base())==verdict()


def test_repair_is_bounded_and_never_silently_rewrites_bad_citations():
    calls=[];bad=verdict();bad['claims'][0]['evidence_aliases']=['R999']
    def handle(request):
        calls.append(request)
        return httpx.Response(200,json={'done':True,'done_reason':'stop','message':{'content':json.dumps(bad)},
                                        'prompt_eval_count':10,'eval_count':20})
    client=Client(Settings('ollama','qwen3.5:9b-q8_0',None,1800),transport=httpx.MockTransport(handle))
    try:answer=client.infer(base())
    finally:client.close()
    assert len(calls)==2 and json.loads(answer['text'])['claims'][0]['evidence_aliases']==['R999']
    with pytest.raises(ValueError,match='unsupplied record'):validate(answer['text'],base())
