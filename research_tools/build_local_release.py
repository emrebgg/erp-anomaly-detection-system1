"""Build an offline Windows x64 bundle without user data or research datasets.

Run with a Python installation that has pip. Does not modify frozen engine files.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PYTHON_URL='https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip'
PYTHON_SHA256='90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159'


def build(destination):
    destination=destination.resolve()
    if destination.exists(): raise ValueError('Choose a fresh destination; existing releases are never overwritten.')
    if not destination.is_relative_to(ROOT/'output'): raise ValueError('Release destination must be inside output.')
    cache=ROOT/'output/local-build/cache'; cache.mkdir(parents=True,exist_ok=True)
    archive=cache/'python-3.14.10-embed-amd64.zip'
    if not archive.exists():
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
    subprocess.run([sys.executable,'-m','pip','download',*common,'-r',str(ROOT/'requirements-local.txt'),'-d',str(wheel_dir)],check=True)
    subprocess.run([sys.executable,'-m','pip','install',*common,'--no-index','--find-links',str(wheel_dir),
                    '--target',str(runtime/'Lib/site-packages'),'--no-compile','-r',str(ROOT/'requirements-local.txt'),
                    '--report',str(destination/'dependencies.json')],check=True)
    groups={'procurement_desktop':None,'procurement_process':None,'procurement_rag':None,'procurement_reasoning':None,'procurement_tender':None,'procurement_contract':None,'procurement_payment':None,'procurement_budget':None,'procurement_legal':None,'procurement_grounding':['__init__.py','core.py','runtime.py'],
            'payables_system2':['__init__.py','protocol.py','client.py'],'payables_model':['__init__.py','evidence.py']}
    for name,names in groups.items():
        target=destination/name; target.mkdir()
        for source in (ROOT/name).glob('*.py'):
            if names is None or source.name in names: shutil.copy2(source,target/source.name)
    for name in ('corpus','templates'): shutil.copytree(ROOT/'procurement_legal'/name,destination/'procurement_legal'/name,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'procurement_legal/corpus_v5',destination/'procurement_legal/corpus_v5')
    shutil.copytree(ROOT/'procurement_legal/corpus_v6',destination/'procurement_legal/corpus_v6')
    shutil.copytree(ROOT/'procurement_legal/corpus_v7',destination/'procurement_legal/corpus_v7')
    shutil.copytree(ROOT/'procurement_desktop/history',destination/'procurement_desktop/history')
    shutil.copy2(ROOT/'procurement_tender/source_registry.json',destination/'procurement_tender/source_registry.json')
    shutil.copy2(ROOT/'procurement_contract/source_registry.json',destination/'procurement_contract/source_registry.json')
    shutil.copytree(ROOT/'procurement_contract/corpus',destination/'procurement_contract/corpus')
    shutil.copy2(ROOT/'procurement_budget/source_registry.json',destination/'procurement_budget/source_registry.json')
    shutil.copytree(ROOT/'procurement_budget/corpus',destination/'procurement_budget/corpus')
    shutil.copytree(ROOT/'web/dist',destination/'web/dist')
    for name in ('Baslat.cmd','Durdur.cmd','Toplanti_Baslat.cmd','Toplanti_Durdur.cmd','KULLANIM.md','requirements-local.txt'): shutil.copy2(ROOT/name,destination/name)
    licenses=destination/'licenses'; licenses.mkdir()
    # Dependencies retain their wheel dist-info/licenses. Include bundled UI notices.
    modules=ROOT/'web/node_modules'
    for license_file in modules.rglob('*'):
        if license_file.is_file() and license_file.name.upper().startswith(('LICENSE','COPYING','OFL')):
            target=licenses/'web'/license_file.relative_to(modules)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(license_file,target)
    lock=[]
    for wheel in sorted(wheel_dir.glob('*.whl')): lock.append({'file':wheel.name,'sha256':sha256(wheel.read_bytes()).hexdigest()})
    (destination/'provenance.json').write_text(json.dumps({'created_at':datetime.now(timezone.utc).isoformat(),
        'runtime':{'version':'3.14.10','url':PYTHON_URL,'sha256':PYTHON_SHA256,
                   'source':'https://www.python.org/downloads/release/python-31410/'},'wheels':lock,
        'no_user_records':True,'no_research_datasets':True},ensure_ascii=False,indent=2),encoding='utf-8')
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
    args=parser.parse_args()
    destination=args.destination.resolve()
    if not args.seal_only: build(destination)
    print(json.dumps({'folder':str(destination)} if args.build_only else seal(destination),ensure_ascii=False))
