"""Build an offline Windows x64 bundle with an attributed small public sample.

Run with a Python installation that has pip. Does not modify frozen engine files.
"""
import argparse
import ast
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
PYTHON_URL='https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip'
PYTHON_SHA256='90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159'


def copy_public_samples(destination):
    from procurement_desktop.dataset_demo import catalog
    sample = catalog()  # Refuse to package a missing or changed source sample.
    # Catalog entries below are admitted individually by copy_library.
    shutil.copytree(ROOT/'procurement_desktop/datasets', destination/'procurement_desktop/datasets',
                    ignore=shutil.ignore_patterns('library'))
    return [{'name': sample['provenance']['name'], 'license': sample['provenance']['license'],
             'source_url': sample['provenance']['source_url'], 'counts': sample['counts'],
             'sha256': sample['input_sha256'], 'path': 'procurement_desktop/datasets/bpi2019_sample.json'}]


def copy_full_source(destination):
    """Ship a lossless original, not a prepared alarm or sample selection."""
    from procurement_desktop import dataset_full as full
    source = full.source_path()
    if source is None:
        raise ValueError('Pinned original BPI source is required for --with-bpi-source.')
    before = source.stat()
    target = destination / 'procurement_desktop/datasets/BPI_Challenge_2019.xes.gz'
    target.parent.mkdir(parents=True, exist_ok=True)
    content_hash = sha256()
    opener = gzip.open if source.suffix == '.gz' else open
    with opener(source, 'rb') as original, target.open('xb') as output:
        with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0, compresslevel=6) as compressed:
            for block in iter(lambda: original.read(1024 * 1024), b''):
                content_hash.update(block)
                compressed.write(block)
    after = source.stat()
    if content_hash.hexdigest() != full.SOURCE_SHA256 or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Original BPI source changed or failed SHA-256 verification.')
    return {'name': 'BPI Challenge 2019 — full original XES', 'license': 'CC BY 4.0',
            'citation': full.demo.load_sample()['provenance']['citation'],
            'source_url': full.demo.load_sample()['provenance']['source_url'],
            'counts': full.SOURCE_COUNTS, 'content_sha256': content_hash.hexdigest(),
            'container_sha256': sha256(target.read_bytes()).hexdigest(),
            'path': target.relative_to(destination).as_posix(), 'bytes': target.stat().st_size,
            'compression': 'gzip; original XES bytes preserved exactly'}


def copy_library(destination):
    """Ship verified normalized inputs; never redistribute unverified licenses."""
    from procurement_desktop.dataset_library import registry
    target = destination / 'procurement_desktop/datasets/library'
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(registry.INDEX, target/registry.INDEX.name)
    shipped, omitted = [], []
    for entry in registry.index()['datasets']:
        if 'input_file' not in entry:
            continue  # Full BPI source has its own packaging/verification path.
        if not entry.get('redistributable'):
            omitted.append({'id': entry['id'], 'license': entry['license'],
                            'reason': 'Redistribution license not established; source remains listed, input omitted.'})
            continue
        for field in ('input_file', 'labels_file'):
            if field not in entry:
                continue
            registry.load(entry, labels=field == 'labels_file')
            source = registry.path_for(entry, field)
            checksum = entry['input_sha256' if field == 'input_file' else 'labels_sha256']
            path = target / entry[field]
            shutil.copy2(source, path)
            if sha256(path.read_bytes()).hexdigest() != checksum:
                raise ValueError('Packaged library SHA-256 mismatch: ' + entry['id'])
        shipped.append({'id': entry['id'], 'family_id': entry['family_id'], 'license': entry['license'],
                        'source_url': entry['source_url'], 'cases': entry['cases'],
                        'input_sha256': entry['input_sha256'], 'path': path.parent.relative_to(destination).as_posix() + '/' + entry['input_file']})
    # Historical derived trial statistics contain no model pickle or source rows.
    trial_source = registry.INDEX.parent / 'model-trial-v4.json'
    if trial_source.is_file():
        from procurement_desktop.dataset_library.trial import ARTIFACT_SHA256
        if sha256(trial_source.read_bytes()).hexdigest() != ARTIFACT_SHA256:
            raise ValueError('Model trial evidence SHA-256 mismatch')
        shutil.copy2(trial_source, target / trial_source.name)
    research_source = registry.INDEX.parent / 'research-desk-v5.json'
    if research_source.is_file():
        from procurement_desktop.dataset_library.research_desk import ARTIFACT_SHA256 as research_hash
        if sha256(research_source.read_bytes()).hexdigest() != research_hash:
            raise ValueError('Research desk evidence SHA-256 mismatch')
        shutil.copy2(research_source, target / research_source.name)
    # The host builder needs only stdlib/pip; runtime dependencies are installed
    # inside the bundle. Read the literal source pin without importing pandas
    # through the application's retrieval package on the builder machine.
    module=ast.parse((ROOT/'procurement_desktop/dataset_library/eu_law.py').read_text(encoding='utf-8'))
    pin=next(ast.literal_eval(n.value) for n in module.body if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id=='BUNDLE_SHA256' for t in n.targets))
    law=registry.INDEX.parent/'law';raw=(law/'tfeu-101.json').read_bytes()
    if sha256(raw).hexdigest()!=pin:raise ValueError('EU law bundle SHA-256 mismatch')
    provenance=json.loads(raw);archive=(law/'tfeu-2012.html.gz').read_bytes()
    if sha256(archive).hexdigest()!=provenance['archive_sha256']:raise ValueError('EU law archive SHA-256 mismatch')
    with gzip.open(law/'tfeu-2012.html.gz','rb') as stream:document=stream.read(2*1024*1024+1)
    if len(document)>2*1024*1024 or sha256(document).hexdigest()!=provenance['document_sha256']:
        raise ValueError('EU law original SHA-256 mismatch')
    shutil.copytree(registry.INDEX.parent/'law',target/'law',dirs_exist_ok=True)
    return {'catalog_sha256': registry.INDEX_SHA256, 'datasets': shipped, 'omitted': omitted}


def verify_live_model(destination):
    """Hash-check portable model/data pins without native research dependencies."""
    def constant(path, name):
        module = ast.parse(path.read_text(encoding='utf-8'))
        return next(ast.literal_eval(n.value) for n in module.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == name for t in n.targets))
    folder = destination/'procurement_desktop/datasets/live-invoices'
    raw = (folder/'manifest.json').read_bytes()
    if sha256(raw).hexdigest() != constant(destination/'procurement_desktop/live_invoice_model.py', 'MANIFEST_SHA256'):
        raise ValueError('Portable model manifest mismatch')
    model = json.loads(raw)
    if sha256((folder/'model.json.gz').read_bytes()).hexdigest() != model['model_sha256']:
        raise ValueError('Portable model weights mismatch')
    for name, expected in model['feature_sources'].items():
        if sha256((destination/name).read_bytes()).hexdigest() != expected: raise ValueError('Portable feature code mismatch')
    raw = (folder/'demo-manifest.json').read_bytes()
    if sha256(raw).hexdigest() != constant(destination/'procurement_desktop/live_invoices.py', 'DEMO_MANIFEST_SHA256'):
        raise ValueError('Portable live demo manifest mismatch')
    demo = json.loads(raw)
    if sha256((folder/'demo.json.gz').read_bytes()).hexdigest() != demo['sha256']:
        raise ValueError('Portable live demo mismatch')
    return {'model': model, 'demo': demo, 'user_records': False, 'native_catboost_required': False}


def build(destination, with_bpi_source=False, offline=False):
    destination=destination.resolve()
    if destination.exists(): raise ValueError('Choose a fresh destination; existing releases are never overwritten.')
    if not destination.is_relative_to((ROOT/'output').resolve()): raise ValueError('Release destination must be inside output.')
    cache=ROOT/'output/local-build/cache'; cache.mkdir(parents=True,exist_ok=True)
    archive=cache/'python-3.14.10-embed-amd64.zip'
    if not archive.exists():
        if offline: raise ValueError('Offline build requires the pinned Python archive in output/local-build/cache.')
        with urllib.request.urlopen(PYTHON_URL,timeout=60) as response: archive.write_bytes(response.read(32*1024*1024))
    if sha256(archive.read_bytes()).hexdigest()!=PYTHON_SHA256: raise ValueError('Official Python SHA-256 mismatch.')
    runtime=destination/'runtime'; runtime.mkdir(parents=True)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            if not (runtime/member.filename).resolve().is_relative_to(runtime): raise ValueError('Unsafe runtime archive member')
        z.extractall(runtime)
    (runtime/'python314._pth').write_text('python314.zip\n.\nLib/site-packages\n..\nimport site\n',encoding='utf-8')
    wheel_dir=cache/'wheels-cp314'; wheel_dir.mkdir(exist_ok=True)
    common=['--only-binary=:all:','--platform','win_amd64','--implementation','cp','--python-version','3.14','--abi','cp314']
    source_args=['--no-index','--find-links',str(wheel_dir)] if offline else []
    subprocess.run([sys.executable,'-m','pip','download',*source_args,*common,'-r',str(ROOT/'requirements-local.txt'),'-d',str(wheel_dir)],check=True)
    subprocess.run([sys.executable,'-m','pip','install',*common,'--no-index','--find-links',str(wheel_dir),
                    '--target',str(runtime/'Lib/site-packages'),'--no-compile','-r',str(ROOT/'requirements-local.txt'),
                    '--report',str(destination/'dependencies.json')],check=True)
    groups={'procurement_desktop':None,'procurement_process':None,'procurement_rag':None,'procurement_reasoning':None,'procurement_tender':None,'procurement_contract':None,'procurement_payment':None,'procurement_budget':None,'procurement_legal':None,'procurement_grounding':['__init__.py','core.py','runtime.py'],
            'payables_system2':['__init__.py','protocol.py','client.py'],'payables_model':['__init__.py','evidence.py'],
            'invoice_benchmark':['__init__.py','features.py','pair_features_v2.py']}
    for name,names in groups.items():
        target=destination/name; target.mkdir()
        for source in (ROOT/name).glob('*.py'):
            if names is None or source.name in names: shutil.copy2(source,target/source.name)
    shutil.copytree(ROOT/'procurement_desktop/dataset_library', destination/'procurement_desktop/dataset_library',
                    ignore=shutil.ignore_patterns('__pycache__'))
    for name in ('corpus','templates'): shutil.copytree(ROOT/'procurement_legal'/name,destination/'procurement_legal'/name,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'procurement_legal/corpus_v5',destination/'procurement_legal/corpus_v5')
    shutil.copytree(ROOT/'procurement_legal/corpus_v6',destination/'procurement_legal/corpus_v6')
    shutil.copytree(ROOT/'procurement_legal/corpus_v7',destination/'procurement_legal/corpus_v7')
    shutil.copytree(ROOT/'procurement_desktop/history',destination/'procurement_desktop/history')
    public_samples = copy_public_samples(destination)
    library = copy_library(destination)
    live_model = verify_live_model(destination)
    public_datasets = [copy_full_source(destination)] if with_bpi_source else []
    shutil.copy2(ROOT/'procurement_tender/source_registry.json',destination/'procurement_tender/source_registry.json')
    shutil.copy2(ROOT/'procurement_contract/source_registry.json',destination/'procurement_contract/source_registry.json')
    shutil.copytree(ROOT/'procurement_contract/corpus',destination/'procurement_contract/corpus')
    shutil.copy2(ROOT/'procurement_budget/source_registry.json',destination/'procurement_budget/source_registry.json')
    shutil.copytree(ROOT/'procurement_budget/corpus',destination/'procurement_budget/corpus')
    shutil.copytree(ROOT/'web/dist',destination/'web/dist')
    for name in ('Baslat.cmd','Durdur.cmd','Toplanti_Baslat.cmd','Toplanti_Durdur.cmd','KULLANIM.md','requirements-local.txt'): shutil.copy2(ROOT/name,destination/name)
    guides = [ROOT/'docs'/name for name in ('USER_READINESS_2026-11-14.md','MULTI_DATASET_2026-11-10.md','LIBRARY_LEARNING_V2_2026-11-10.md','LIBRARY_LEARNING_PROTOCOL_V2.md','LIBRARY_FLOW_V3_2026-11-10.md',
              'LIBRARY_REFERENCE_V3_2026-11-11.md','APPLICATION_SCOPE_VERIFICATION_2026-11-11.md','MODEL_PERFORMANCE_2026-11-11.md',
              'LIBRARY_MODEL_TRIAL_PROTOCOL_V4.md','LIBRARY_MODEL_TRIAL_V4.md','RESEARCH_DESK_PROTOCOL_V5.md','RESEARCH_DESK_V5.md','HOCA_GOSTERIM_V5.md','LIVE_INVOICES_V1.md','INVOICE_WORKFLOW_V1.md','RESEARCHER_EVALUATION_PROTOCOL_V1.md','RESEARCHER_EVALUATION_V1.md')]
    if any(guide.is_file() for guide in guides):
        (destination/'docs').mkdir(exist_ok=True)
        for guide in guides:
            if guide.is_file():shutil.copy2(guide,destination/'docs'/guide.name)
        for name in ('dataset_library_v1','bpi_full_live_v1','library_learning_v2','library_flow_v3','library_reference_v3','scope_verification_v4','research_desk_v5','live_invoices_v1','invoice_workflow_v1','researcher_evaluation_v1','model_performance_v1','library_model_trial_v4'):
            evidence = ROOT/'docs/benchmarks'/name
            if evidence.is_dir():
                shutil.copytree(evidence,destination/'docs/benchmarks'/name)
    licenses=destination/'licenses'; licenses.mkdir()
    # Dependencies retain their wheel dist-info/licenses. Include bundled UI notices.
    modules=ROOT/'web/node_modules'
    for license_file in modules.rglob('*'):
        if license_file.is_file() and license_file.name.upper().startswith(('LICENSE','COPYING','OFL')):
            target=licenses/'web'/license_file.relative_to(modules)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(license_file,target)
    installed = json.loads((destination/'dependencies.json').read_bytes())['install']
    downloads = [package['download_info'] for package in installed]
    lock = sorted(({'file': Path(unquote(urlsplit(info['url']).path)).name,
                    'sha256': info['archive_info']['hashes']['sha256']} for info in downloads), key=lambda wheel: wheel['file'])
    (destination/'provenance.json').write_text(json.dumps({'created_at':datetime.now(timezone.utc).isoformat(),
        'runtime':{'version':'3.14.10','url':PYTHON_URL,'sha256':PYTHON_SHA256,
                   'source':'https://www.python.org/downloads/release/python-31410/'},'wheels':lock,
        'no_user_records':True,'no_research_datasets':False,'no_full_research_datasets':not with_bpi_source,
        'public_samples':public_samples, 'public_datasets':public_datasets,
        'dataset_library':library, 'live_invoice_model':live_model},ensure_ascii=False,indent=2),encoding='utf-8')
    return destination


def seal(destination):
    report_path=destination/'dependencies.json'
    report=json.loads(report_path.read_text(encoding='utf-8'))
    if 'install' in report:
        # Keep version/hash evidence without exposing builder-machine paths.
        report={'format':1,'packages':[{'name':p['metadata']['name'],'version':p['metadata']['version'],
            'sha256':p['download_info']['archive_info']['hashes']['sha256']} for p in report['install']]}
        report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    files={str(p.relative_to(destination)).replace('\\','/'):sha256(p.read_bytes()).hexdigest()
           for p in sorted(destination.rglob('*')) if p.is_file() and p!=destination/'manifest.json' and '__pycache__' not in p.parts}
    (destination/'manifest.json').write_text(json.dumps({'schema_version':1,'files':files},indent=2),encoding='utf-8')
    target=destination.parent/(destination.name+'.zip')
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for relative in [*files,'manifest.json']: z.write(destination/relative, destination.name+'/'+relative)
    return {'archive':str(target),'sha256':sha256(target.read_bytes()).hexdigest(),'files':len(files)+1,'bytes':target.stat().st_size}


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('destination',type=Path); parser.add_argument('--seal-only',action='store_true'); parser.add_argument('--build-only',action='store_true')
    parser.add_argument('--with-bpi-source',action='store_true',help='Include the hash-verified full original BPI XES, losslessly compressed.')
    parser.add_argument('--offline',action='store_true',help='Use only the pinned cached Python archive and cached dependency wheels.')
    args=parser.parse_args()
    destination=args.destination.resolve()
    if not args.seal_only: build(destination, with_bpi_source=args.with_bpi_source, offline=args.offline)
    print(json.dumps({'folder':str(destination)} if args.build_only else seal(destination),ensure_ascii=False))
