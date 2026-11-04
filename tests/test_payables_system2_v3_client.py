import json
import httpx
from payables_system2_v3.client import Client,Settings
from payables_system2.protocol import canonical
from tests.test_payables_system2_v2_protocol import base,verdict


def tags(request):
    return httpx.Response(200,json={'models':[{'name':'qwen3.5:9b-q8_0','digest':'frozen-model'}]})


def test_invalid_literal_is_repaired_once_and_first_output_usage_is_preserved():
    calls=[];bad=verdict();bad['claims'][0]['statement']='Tutar 99999.00.'
    good=verdict()
    def handle(request):
        if request.url.path=='/api/tags':return tags(request)
        calls.append(json.loads(request.content))
        value=bad if len(calls)==1 else good
        return httpx.Response(200,json={'done':True,'message':{'content':canonical(value)},
                                      'prompt_eval_count':10,'eval_count':20})
    client=Client(Settings('ollama','qwen3.5:9b-q8_0',None,1800),transport=httpx.MockTransport(handle))
    try:answer=client.infer(base())
    finally:client.close()
    assert answer['status']=='validated_llm' and len(calls)==2
    assert answer['attempts'][0]['validation_error'].startswith('unsupported_number')
    assert answer['usage']=={'input_tokens':20,'output_tokens':40}


def test_provider_failure_during_repair_keeps_first_raw_response_and_falls_back():
    calls=[];bad=verdict();bad['claims'][0]['statement']='F002 kanıtı.'
    def handle(request):
        if request.url.path=='/api/tags':return tags(request)
        calls.append(request)
        if len(calls)==2:return httpx.Response(503)
        return httpx.Response(200,json={'done':True,'message':{'content':canonical(bad)},
                                      'prompt_eval_count':10,'eval_count':20})
    client=Client(Settings('ollama','qwen3.5:9b-q8_0',None,1800),transport=httpx.MockTransport(handle))
    try:answer=client.infer(base())
    finally:client.close()
    assert answer['status']=='template_fallback' and answer['verdict']['classification']=='insufficient_evidence'
    assert len(answer['attempts'])==2 and answer['attempts'][0]['text']==canonical(bad)
    assert answer['attempts'][1]['provider_error']=='HTTP_503'
    assert answer['usage']['output_tokens']==20


def test_nonfree_provider_never_receives_a_generation_request(tmp_path):
    key=tmp_path/'test-key.txt';key.write_text('test-only',encoding='utf-8');calls=[]
    def handle(request):
        calls.append(request.method)
        if request.url.path=='/v1/terms/status':return httpx.Response(200,json={'accepted':True})
        return httpx.Response(200,json={'data':[{'id':'deepseek-v4.1-flash','task':'chat',
            'pricing':{'prompt_token_price':1,'completion_token_price':0}}]})
    client=Client(Settings('evren','deepseek-v4.1-flash',str(key),1800),transport=httpx.MockTransport(handle))
    try:answer=client.infer(base())
    finally:client.close()
    assert 'POST' not in calls and answer['status']=='template_fallback'
