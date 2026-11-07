"""Verify why the frozen access probe does not authorize temporal promotion."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY='a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9'


def verify(folder):
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('source_probe_changed: '+name)
    def read(name):return json.loads((folder/name).read_text(encoding='utf8'))
    assessment=read('assessment.json')
    assert assessment['baseline_registry_sha256']==REGISTRY
    assert sha256((ROOT/'procurement_legal/corpus_v7/registry.json').read_bytes()).hexdigest()==REGISTRY
    for field in ('source_history_complete','temporal_extension_authorized','runtime_corpus_modified','legal_validation','expert_validated'):
        assert assessment[field] is False,field
    query=read('justice-query.json');response=read('justice-query.response');control=read('control-publication.json')
    request=json.loads(query['requests'][0]['body'])
    assert query['legislation_search_response_mocked'] is False and query['tls_verification_disabled'] is False
    assert query['response']['status']==200 and response['metadata']['FMTY']=='SUCCESS'
    assert response['data']['total']==0 and response['data']['mevzuatList']==[]
    assert request['data']['resmiGazeteSayisi']==control['gazette_number']=='33420'
    assert 'UY' in request['data']['mevzuatTurList'] and control['publication_date']=='2026-11-04'
    assert control['url']=='https://www.resmigazete.gov.tr/eskiler/2026/11/20261104-1.htm'
    assert control['raw_http_bytes_saved'] is False and control['used_as_rag_legal_basis'] is False
    assert read('page-limit-attempt/response.body')['metadata']['FMTY']=='ERROR'
    tree=read('justice-tree.response');transport=read('justice-tree.json')
    assert transport['status']==200 and transport['article_tree_response_mocked'] is False
    assert tree['metadata']['FMTY']=='SUCCESS'
    rows=[]
    def walk(value):
        if isinstance(value,dict):
            if 'maddeId' in value:rows.append(value)
            for child in value.values():walk(child)
        elif isinstance(value,list):
            for child in value:walk(child)
    walk(tree['data'])
    selected=[r for r in rows if r.get('maddeNo') in (33,71)]
    assert len(selected)==2 and all(r['mevzuatId']=='102938' and r['content'] is None for r in selected)
    assert all(r['guncellemeTarihi']=='2026-08-10T14:08:16.000+00:00' for r in selected)
    assert not {'effective_from','effective_to','validFrom','validTo','versions','history'}&set().union(*(r.keys() for r in rows))
    return {'passed':True,'files_verified':len(manifest),'recorded_search_total':0,'known_publication_not_returned_by_query':True,
        'tree_nodes':len(rows),'selected_nodes_have_no_explicit_legal_period':True,'source_history_complete':False,
        'temporal_extension_authorized':False,'new_model_calls':0,'legal_validation':False,'expert_validated':False}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);print(json.dumps(verify(p.parse_args().folder),ensure_ascii=False))
