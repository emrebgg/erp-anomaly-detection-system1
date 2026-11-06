"""Fresh isolated API fixtures for the browser contract; never calls a real model."""
from importlib import import_module
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess
import sys
from zipfile import ZipFile

from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_reasoning.drafts import SECTIONS
from tests.test_procurement_model_drafts import FakeClient, body


def fixtures():
    rows = []
    with TemporaryDirectory(prefix='model-draft-contract-') as directory:
        with patch('procurement_desktop.app.local_model_client', FakeClient), TestClient(create_app(folder=Path(directory))) as client:
            for section, example in [('main', 'public_signals'), ('main', 'medical_22f_review'),
                                     ('tender', None), ('contract', None), ('budget', None)]:
                if section == 'main':
                    payload, endpoint = body(example), '/api/procurement-legal/review'
                else:
                    payload = import_module('procurement_'+section+'.examples').example()
                    endpoint = '/api/operator/'+{'tender':'tenders','contract':'contracts','budget':'budgets'}[section]+'/review'
                response = client.post(endpoint, json=payload)
                assert response.status_code == 200, response.text
                before = response.json()
                entry = next(e for e in before[SECTIONS[section]]['entries'] if e['state'] == 'conditional_concern')
                result = before
                for argument in [a for a in entry['arguments'] if a['state'] == 'conditional_concern']:
                    before = result
                    response = client.post('/api/operator/model-rationales', json={
                        'session_id': before['review_session_id'], 'expected_analysis_sha256': before['analysis_sha256'],
                        'expected_model_rationales_sha256': before.get('model_rationales', {}).get('bundle_sha256'),
                        'section': section, 'finding_id': entry['finding_id'], 'argument_id': argument['id']})
                    assert response.status_code == 200, response.text
                    result = response.json()
                save = {'session_id':result['review_session_id'], 'expected_analysis_sha256':result['analysis_sha256'],
                        'expected_model_rationales_sha256':result['model_rationales']['bundle_sha256'],
                        'title':'SYNTHETIC browser contract '+section}
                if section != 'main': save['expected_'+section+'_sha256'] = result[SECTIONS[section]]['review_sha256']
                response = client.post('/api/operator/cases', json=save)
                assert response.status_code == 200, response.text
                rows.append({'section':section, 'example':example, 'finding_id':entry['finding_id'], 'argument_id':argument['id'], 'before':before, 'result':result, 'case':response.json()['case']})
    return rows


def legacy_fixtures(*, provision_v2=False, runtime_v2=False, gemma_v3=False, gemma_v4=False, committee_v4=False):
    """Generate original snapshots using a sealed implementation, without a model."""
    from procurement_desktop import history
    engine = history.COMMITTEE_LEGACY_ENGINE if committee_v4 else history.CONDITION_INTAKE_LEGACY_ENGINE if gemma_v4 else history.GEMMA_LEGACY_ENGINE if gemma_v3 else history.RUNTIME_LEGACY_ENGINE if runtime_v2 else history.PROVISION_V2_LEGACY_ENGINE if provision_v2 else history.PROVISION_LEGACY_ENGINE
    gemma_v4 = gemma_v4 or committee_v4
    raw = history.verified_archive((engine, history.V6_CORPUS))
    script = '''
import sys,json,importlib
sys.path.insert(0,sys.argv[1])
from pathlib import Path
from fastapi.testclient import TestClient
import procurement_desktop.app as module
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
v2 = sys.argv[2] == '1'
runtime_v2 = sys.argv[3] == '1'
gemma_v3 = sys.argv[4] == '1'
gemma_v4 = sys.argv[5] == '1'
class Provider:
    def __init__(self,settings):pass
    def close(self):pass
    def verify_free(self):return {'model_digest':'a'*64}
    def request(self,*args,**kwargs):
        context=json.loads(kwargs['json']['messages'][1]['content'])
        prose={'case_summary':'Bildirilen kayıtlar belge dayanağıyla birlikte incelenmesi gereken bir tutarsızlık gösteriyor.',
          'rule_application':'Asıl belgelerle doğrulanırsa, bildirilen olguların ilgili hükümde aranan koşulla çelişmesi yönünden aykırılık şüphesi incelenebilir.',
          'uncertainty':'Eksik aktarım ve belge bağlantısındaki hatalar sonucu değiştirebilir; asıl dosyalar ile alternatif açıklamalar ayrıca incelenmelidir.'}
        if v2:
            prose['rule_application']='Belirtilen koşulların tamamı asıl belgelerle doğrulanırsa, [[DAYANAK]] uyarınca bildirilen olguların ilgili hükümde aranan koşulla çelişmesi yönünden aykırılık şüphesi incelenebilir.'
        if runtime_v2 and context['section']=='contract':
            # A real observed type of accepted V2 defect remains historical.
            prose['rule_application']='Belirtilen koşulların tamamı asıl belgelerle doğrulanırsa, [[DAYANAK]] uyarınca bildirilen artışın s'
        if gemma_v3 and context['section']=='contract':
            prose['rule_application']='Belirtilen koşulların tamamı asıl belgelerle doğrulanırsa, [[DAYANAK]] uyarınca öngörülemeyen zorunlu iş artışlarının proje içinde kalması ve idareye külfet oluşturmaması şartıyla inceleme yapılmalıdır.'
        if gemma_v3 and context['control']=='medical_22f_basis':
            prose['case_summary']='Bildirilen tıbbi ürün grubu ile sunulan acil durum gerekçesi arasındaki uyum kayıt tutarsızlığına işaret etmektedir.'
        if context['section']=='main' and not v2:
            # Preserve an old accepted semantic defect to prove v1 is an archive.
            prose['rule_application']='Asıl belgelerle doğrulanırsa, avans ve mahsup gibi karşılıkların dışlanmadığı tespit edilirse bu durum fazla ödeme yönünden aykırılık şüphesi oluşturur.'
        return {'done':True,'done_reason':'stop','message':{'content':json.dumps(prose,ensure_ascii=True)}}
module.local_model_client=Provider
rows=[]
with TestClient(module.create_app(folder=Path(sys.argv[1])/'data')) as client:
    for section in (('main','medical','tender','contract','budget') if gemma_v3 or gemma_v4 else ('main','tender','contract','budget')):
        medical = section=='medical'
        if medical:section='main'
        if section=='main':
            payload=ReviewRequest.model_validate(next(e['payload'] for e in examples()['items'] if e['id']==('medical_22f_review' if medical else 'public_signals'))).model_dump(mode='json')
            endpoint='/api/procurement-legal/review';field='legal_reasoning'
        else:
            payload=importlib.import_module('procurement_'+section+'.examples').example()
            endpoint='/api/operator/'+{'tender':'tenders','contract':'contracts','budget':'budgets'}[section]+'/review';field=section+'_review'
        r=client.post(endpoint,json=payload);assert r.status_code==200,r.text
        before=r.json();entry=next(e for e in before[field]['entries'] if e['state']=='conditional_concern')
        request={'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256'],'section':section,'finding_id':entry['finding_id']}
        if v2:request['argument_id']=next(a['id'] for a in entry['arguments'] if a['state']=='conditional_concern')
        r=client.post('/api/operator/model-rationales',json=request)
        assert r.status_code==200,r.text
        result=r.json()
        save={'session_id':result['review_session_id'],'expected_analysis_sha256':result['analysis_sha256'],'expected_model_rationales_sha256':result['model_rationales']['bundle_sha256'],'title':'SYNTHETIC original v1100 '+section}
        if section!='main':save['expected_'+section+'_sha256']=result[field]['review_sha256']
        r=client.post('/api/operator/cases',json=save);assert r.status_code==200,r.text
        rows.append({'section':section,'example':'medical_22f_review' if medical else None,'finding_id':entry['finding_id'],'before':before,'result':result,'case':r.json()['case'],'legacy':True,'legacy_version':4 if gemma_v4 else 3 if gemma_v3 else 2 if v2 else 1})
print(json.dumps(rows,ensure_ascii=True))
'''
    with TemporaryDirectory(prefix='original-model-draft-v1-') as directory:
        with ZipFile(BytesIO(raw)) as archive: archive.extractall(directory)
        response = subprocess.run([sys.executable, '-I', '-c', script, directory, '1' if provision_v2 or runtime_v2 or gemma_v3 or gemma_v4 else '0', '1' if runtime_v2 else '0', '1' if gemma_v3 else '0', '1' if gemma_v4 else '0'], cwd=directory,
            capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        if response.returncode: raise RuntimeError(response.stderr)
        return json.loads(response.stdout)


if __name__ == '__main__':
    print(json.dumps(fixtures()+legacy_fixtures()+legacy_fixtures(provision_v2=True)+legacy_fixtures(runtime_v2=True)+legacy_fixtures(gemma_v3=True)+legacy_fixtures(gemma_v4=True), ensure_ascii=True, allow_nan=False))
