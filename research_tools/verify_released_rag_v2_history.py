"""Replay the SHA-pinned 1.20.1 archive under an incompatible host stemmer."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from research_tools.freeze_released_calculation import member_name, MAX_BYTES, normalizer_description

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/'procurement_desktop/history/application-1.20.1.zip'
ARCHIVE_SHA256='cc6c7ea4531aaf1b03edfac604d8ef021dce56f632b064fbb856437a1ead0921'
ENGINE='aeb257964b9801d67ec1f3941b67f85cab4d297c9c5386034bb24943c9ec26f6'
NORMALIZER='28f6ac97152f46318a67dc4bc79fcce52289974d14d90b1d67fa602c668caa00'
RUNNER='''
import json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve();future=Path(sys.argv[2]).resolve();stores=Path(sys.argv[3]).resolve()
sys.path.insert(0,str(root));sys.path.insert(1,str(future))
sys.modules['Stemmer']=None
from importlib.metadata import version,distribution
from html import unescape
from fastapi.testclient import TestClient
import procurement_desktop.app as app
from procurement_desktop.validation import validate_snapshot
from procurement_desktop.progress import summary
from procurement_rag.retrieval_v2 import normalization_identity,TurkishStemmer
from procurement_legal.analysis_identity import engine_fingerprint
from payables_system2.protocol import digest
import inspect
if not Path(inspect.getsourcefile(TurkishStemmer)).resolve().is_relative_to(root):raise ValueError('host_normalizer_loaded')
if Path(distribution('snowballstemmer').locate_file('')).resolve()!=root:raise ValueError('host_metadata_loaded')
if version('snowballstemmer')!='3.1.1' or normalization_identity()!=sys.argv[4]:raise ValueError('normalizer_changed')
if engine_fingerprint()!=sys.argv[5]:raise ValueError('archived_engine_changed')
calls=[]
def never(settings):calls.append(settings);raise AssertionError('No model calls in historical replay')
app.local_model_client=never
case=json.load(sys.stdin);snapshot=case['snapshot'];result=snapshot['result']
if case['snapshot_sha256']!=digest(snapshot):raise ValueError('fixture_snapshot_changed')
validate_snapshot(snapshot)
with TestClient(app.create_app(root=root,folder=stores/'original')) as client:
    token=client.app.state.sessions.put(snapshot)
    response=client.post('/api/operator/cases',json={'session_id':token,'expected_analysis_sha256':result['analysis_sha256'],
        'expected_rag_rationales_sha256':result['rag_rationales']['bundle_sha256'],
        'expected_process_sha256':result['process_review']['review_sha256'],
        'expected_process_rag_sha256':result['process_rag_rationales']['bundle_sha256'],
        'title':'SYNTHETIC archived RAG v2 with future host dependency'})
    assert response.status_code==200,response.text
    saved=response.json()['case'];assert saved['snapshot']==snapshot
    reopened=client.get('/api/operator/cases/'+saved['id']);assert reopened.status_code==200 and reopened.json()['snapshot']==snapshot
    report=client.get('/api/operator/cases/'+saved['id']+'/report');assert report.status_code==200
    for attempt in result['rag_rationales']['attempts']+result['process_rag_rationales']['attempts']:
        assert attempt['output']['case_summary'] in unescape(report.text)
    before=client.post('/api/procurement-legal/review',json=snapshot['input']);assert before.status_code==200,before.text
    fresh=before.json();assert 'rag_rationales' not in fresh and 'process_rag_rationales' not in fresh
    base={k:v for k,v in result.items() if k not in ('rag_rationales','process_review','process_rag_rationales')}
    assert {k:v for k,v in fresh.items() if k!='review_session_id'}==base
    process=client.post('/api/operator/process-review',json=result['process_review']['input']|{
        'session_id':fresh['review_session_id'],'expected_analysis_sha256':fresh['analysis_sha256']})
    assert process.status_code==200 and process.json()['process_review']==result['process_review']
    assert 'rag_rationales' not in process.json() and 'process_rag_rationales' not in process.json()
    backup=client.get('/api/operator/backup').content
with TestClient(app.create_app(root=root,folder=stores/'restored')) as client:
    preview=client.post('/api/operator/backup/preview',files={'file':('archive.json.gz',backup,'application/gzip')})
    assert preview.status_code==200,preview.text
    response=client.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']})
    assert response.status_code==200 and response.json()['added']==1,response.text
    reopened=client.get('/api/operator/cases/'+saved['id']);assert reopened.status_code==200 and reopened.json()['snapshot']==snapshot
    assert client.get('/api/operator/cases/'+saved['id']+'/report').status_code==200
assert not calls
print(json.dumps({'passed':True,'frozen_snapshot_unchanged':True,'coverage':summary(result),'saved_reopened':True,
    'report_original_text_preserved':True,'backup_restored_unchanged':True,'fresh_calculation_matches':True,
    'fresh_review_does_not_copy_drafts':True,'archived_normalizer_version':version('snowballstemmer'),
    'incompatible_host_version':'9.9.9','host_version_is_simulated':True,'host_accelerator_disabled':True,'module_and_metadata_loaded_from_archive':True,'new_model_calls':len(calls),
    'synthetic':True,'legal_validation':False,'expert_validated':False},ensure_ascii=True))
'''


def verify(case_path):
    case_path=Path(case_path).resolve()
    if ARCHIVE.stat().st_size>MAX_BYTES:raise ValueError('unrecognized_released_rag_v2_archive')
    raw=ARCHIVE.read_bytes()
    if sha256(raw).hexdigest()!=ARCHIVE_SHA256:raise ValueError('unrecognized_released_rag_v2_archive')
    fixture=case_path.read_bytes();case=json.loads(fixture)
    if not case['title'].startswith('SYNTHETIC'):raise ValueError('use_synthetic_acceptance_fixture')
    folder=ROOT/'output/tests';folder.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='rag-v2-released-replay-',dir=folder) as temporary:
        root=Path(temporary)/'calculation';root.mkdir()
        with ZipFile(BytesIO(raw)) as archive:
            names=archive.namelist()
            if len(names)!=len(set(n.casefold() for n in names)) or sum(i.file_size for i in archive.infolist())>MAX_BYTES:
                raise ValueError('released_archive_shape')
            for name in names:member_name(name)
            archive.extractall(root)
        future=Path(temporary)/'future-site';(future/'snowballstemmer').mkdir(parents=True)
        (future/'snowballstemmer/__init__.py').write_text("raise RuntimeError('wrong_future_host_dependency')\n",encoding='utf8')
        (future/'Stemmer.py').write_text("raise RuntimeError('wrong_future_host_accelerator')\n",encoding='utf8')
        (future/'snowballstemmer-9.9.9.dist-info').mkdir()
        (future/'snowballstemmer-9.9.9.dist-info/METADATA').write_text('Metadata-Version: 2.4\nName: snowballstemmer\nVersion: 9.9.9\n',encoding='utf8')
        process=subprocess.run([sys.executable,'-I','-B','-c',RUNNER,str(root),str(future),str(Path(temporary)/'stores'),NORMALIZER,ENGINE],
            cwd=root,input=json.dumps(case,ensure_ascii=True),capture_output=True,encoding='ascii',timeout=90)
        if process.returncode:raise ValueError('released_rag_v2_replay_failed: '+process.stderr[-2200:])
        report=json.loads(process.stdout)
    report.update(archive_sha256=ARCHIVE_SHA256,fixture_sha256=sha256(fixture).hexdigest())
    return report


def verify_evidence(folder,case_path):
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('history_evidence_changed: '+name)
    assets=json.loads((folder/'released-assets.json').read_text(encoding='utf8'))
    raw=ARCHIVE.read_bytes()
    if sha256(raw).hexdigest()!=ARCHIVE_SHA256 or assets['archive_sha256']!=ARCHIVE_SHA256:raise ValueError('history_archive_changed')
    with ZipFile(BytesIO(raw)) as z:
        if set(z.namelist())!=set(assets['files']):raise ValueError('history_asset_set_changed')
        files={name:z.read(name) for name in z.namelist()}
    if any(sha256(body).hexdigest()!=assets['files'][name] for name,body in files.items()):raise ValueError('history_asset_changed')
    for name,source in assets['source_files'].items():
        member_name(source)
        expected='runtime/Lib/site-packages/'+name if name.startswith(('snowballstemmer/','snowballstemmer-3.1.1.dist-info/')) else name
        if source!=expected:raise ValueError('history_source_mapping_changed')
    if set(assets['source_files'])!=set(files):raise ValueError('history_source_mapping_missing')
    normalizer=normalizer_description(files,NORMALIZER)
    if normalizer['vendored_files_sha256']!=assets['normalizer']['vendored_files_sha256']:raise ValueError('history_vendor_changed')
    result=verify(case_path)
    return result|{'evidence_files_verified':len(manifest),'archive_members_verified':len(files),'asset_source_mapping_verified':True}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('case',type=Path);p.add_argument('--evidence',type=Path)
    args=p.parse_args();result=verify_evidence(args.evidence,args.case) if args.evidence else verify(args.case)
    print(json.dumps(result,ensure_ascii=False))
