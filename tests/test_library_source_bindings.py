import json

import pytest

from procurement_desktop.dataset_library import explanations
from procurement_rag.policy import for_version


@pytest.mark.parametrize('cross_finding',[False,True])
def test_native_draft_cannot_borrow_a_different_findings_statute(monkeypatch,cross_finding):
    case={'id':'source-case','module':'procurement','input':{}}
    findings=[{'id':f'F{i}','title':f'Bulgu {i}','origin':'rule','control':'example','status':'review_candidate','evidence_ids':[f'E{i}']} for i in (1,2)]
    monkeypatch.setattr(explanations.native,'review',lambda case:{'findings':findings})
    monkeypatch.setattr(for_version(),'packet',lambda result,fid:{'finding_id':fid,'sources':[{'source_id':f'S{fid[1:]}','excerpt':{'text':f'Kendi bulgusunun kaynağı {fid}'}}]})
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            assert kw['json']['format']['properties']['drafts']['items']['properties']['source_ids']['minItems']==1
            packet=json.loads(kw['json']['messages'][1]['content'])
            assert packet['source_bindings_by_finding']=={'F1':['0'],'F2':['1']}
            draft={'finding_id':'F1','evidence_ids':['E1'],'source_ids':['1' if cross_finding else '0'],
                'reasoning':'Kaynak kayıt ve belgeler incelenmelidir.',
                'legal_context':'Yalnız ilgili bulgunun kaynağı koşullu bağlam sağlar.',
                'missing_information':'Özgün işlem belgeleri ayrıca doğrulanmalıdır.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[draft]})}}
    receipt=explanations.generate(case,{'findings':findings},'a'*64,Fake)
    assert receipt['state']==('failed' if cross_finding else 'accepted')
    if cross_finding:assert receipt['failure_code']=='model_unverified_source_ids'
    else:assert receipt['legal_sources'][0]['source_id']=='S1'


def test_another_findings_source_does_not_turn_abstention_into_retrieval(monkeypatch):
    monkeypatch.setattr(explanations,'legal_packet',lambda *a,**kw:{'state':'retrieved','matches':[{'finding_ids':['F2'],'source_id':'S2'}]})
    case={'id':'C'};row={'findings':[{'id':'F1','title':'Kaynak yok','status':'review_candidate','evidence_ids':['E1']}]}
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            d={'finding_id':'F1','evidence_ids':['E1'],'source_ids':[],
                'reasoning':'Kaynak kayıt ve belgeler incelenmelidir.',
                'legal_context':'Bu bulgu için hukuki dayanak kurulamadı.',
                'missing_information':'Özgün işlem belgeleri incelenmelidir.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[d]})}}
    receipt=explanations.generate(case,row,'a'*64,Fake)
    assert receipt['state']=='accepted' and receipt['legal_scope']=='scope_abstention' and receipt['legal_sources']==[]
