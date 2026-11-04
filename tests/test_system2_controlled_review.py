import json
from pathlib import Path

import pytest

from research_tools.system2_controlled_review import create,sha


def test_blind_packet_omits_gold_and_provider_mapping_and_preserves_existing_work(tmp_path):
    artifacts={}
    for provider in ['ollama','evren']:
        dest=tmp_path/provider;dest.mkdir()
        case={'sample':{'source':'finrca','sample_id':'private-sample','actual_class':'GOLD_MUST_NOT_LEAK'},
              'arm':'v3_full','mode':'template_fallback','verdict':{'summary':'</script><img src=x>',
              'classification':'insufficient_evidence','claims':[],'counterevidence':[],
              'missing_information':[],'recommended_actions':[]},'evidence':{'records':[],'computed_facts':[]}}
        path=dest/'cases.json';path.write_text(json.dumps([case]),encoding='utf-8')
        artifacts[provider+'/cases.json']=sha(path)
    (tmp_path/'evaluation_lock.json').write_text(json.dumps({'artifacts':artifacts}),encoding='utf-8')
    path=create(tmp_path);html=path.read_text(encoding='utf-8')
    assert 'GOLD_MUST_NOT_LEAK' not in html and 'private-sample' not in html
    assert 'evren' not in html and 'ollama' not in html
    assert '</script><img' not in html and '\\u003c/script' in html
    assert json.loads((path.parent/'protocol.json').read_text(encoding='utf-8'))['human_review_completed'] is False
    assert len(json.loads((tmp_path/'human_review_private_mapping.json').read_text(encoding='utf-8'))['mapping'])==2
    assert create(tmp_path)==path
    path.write_text('reviewer work',encoding='utf-8')
    with pytest.raises(FileExistsError):create(tmp_path)
    assert path.read_text(encoding='utf-8')=='reviewer work'
