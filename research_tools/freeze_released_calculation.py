"""Archive all calculation assets from a verified release; do not guess extensions."""
import argparse
from datetime import date
from email.parser import BytesParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
PACKAGES={'procurement_desktop','procurement_legal','procurement_grounding','procurement_reasoning',
    'procurement_tender','procurement_contract','procurement_payment','procurement_budget',
    'procurement_rag','procurement_process','payables_system2','payables_model'}
MAX_BYTES=32*1024*1024
NORMALIZER_PACKAGE='snowballstemmer'
NORMALIZER_DIST='snowballstemmer-3.1.1.dist-info'
NORMALIZER_PREFIX='runtime/Lib/site-packages/'


def canonical_hash(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def member_name(value):
    if not isinstance(value,str) or not value or '\\' in value or ':' in value:raise ValueError('release_member_path')
    path=PurePosixPath(value)
    if not path.parts or path.is_absolute() or '..' in path.parts or value!=path.as_posix():raise ValueError('release_member_path')
    return path.parts


def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('release_manifest_duplicate_key')
        result[key]=value
    return result


def normalizer_description(files,expected):
    required=[f'{NORMALIZER_PACKAGE}/{name}' for name in ('__init__.py','turkish_stemmer.py','basestemmer.py','among.py')]
    required += [f'{NORMALIZER_DIST}/{name}' for name in ('METADATA','WHEEL','RECORD','top_level.txt','licenses/COPYING')]
    if any(name not in files for name in required):raise ValueError('released_normalizer_incomplete')
    metadata=BytesParser().parsebytes(files[f'{NORMALIZER_DIST}/METADATA'])
    wheel=BytesParser().parsebytes(files[f'{NORMALIZER_DIST}/WHEEL'])
    if metadata['Name']!=NORMALIZER_PACKAGE or metadata['Version']!='3.1.1' or wheel.get('Root-Is-Purelib','').lower()!='true':
        raise ValueError('released_normalizer_metadata')
    if files[f'{NORMALIZER_DIST}/top_level.txt'].decode().split()!=[NORMALIZER_PACKAGE]:raise ValueError('released_normalizer_metadata')
    for name in metadata.get_all('License-File',[]):
        member_name(name)
        if f'{NORMALIZER_DIST}/licenses/{name}' not in files:raise ValueError('released_normalizer_license_missing')
    hashes={name:sha256(files[f'{NORMALIZER_PACKAGE}/{name}']).hexdigest() for name in ('turkish_stemmer.py','basestemmer.py','among.py')}
    identity=canonical_hash({'library':NORMALIZER_PACKAGE,'version':'3.1.1','files':hashes})
    if identity!=expected:raise ValueError('released_normalizer_identity')
    return {'library':NORMALIZER_PACKAGE,'version':'3.1.1','normalization_sha256':identity,
        'vendored_files_sha256':canonical_hash({k:sha256(v).hexdigest() for k,v in sorted(files.items()) if k.startswith((NORMALIZER_PACKAGE+'/',NORMALIZER_DIST+'/'))})}


NORMALIZER_PROBE='''
import inspect,json,sys
from pathlib import Path
from importlib.metadata import distribution,version
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root));sys.path.insert(1,sys.argv[2])
sys.modules['Stemmer']=None
import snowballstemmer.turkish_stemmer as turkish
import snowballstemmer.basestemmer as base
import snowballstemmer.among as among
from procurement_rag import retrieval_v2,rationales_v2
from procurement_legal.analysis_identity import engine_fingerprint
for module in (turkish,base,among):
    if not Path(module.__file__).resolve().is_relative_to(root):raise ValueError('host_normalizer_loaded')
if Path(distribution('snowballstemmer').locate_file('')).resolve()!=root:raise ValueError('host_metadata_loaded')
if version('snowballstemmer')!='3.1.1':raise ValueError('archived_normalizer_version')
if retrieval_v2.normalization_identity()!=sys.argv[3]:raise ValueError('archived_normalizer_identity')
if engine_fingerprint()!=sys.argv[4]:raise ValueError('archived_engine_changed')
if retrieval_v2.normalized('sınırları limitleri')!=['limit','limit']:raise ValueError('archived_normalization_changed')
print(json.dumps({'normalizer_module':str(Path(inspect.getsourcefile(retrieval_v2.TurkishStemmer)).relative_to(root)).replace(chr(92),'/'),
    'version':version('snowballstemmer'),'normalization_sha256':retrieval_v2.normalization_identity(),
    'rag_policy_sha256':rationales_v2.policy_hash(),'engine_sha256':engine_fingerprint(),'future_host_version':'9.9.9','future_host_is_simulated':True,'host_accelerator_disabled':True,'model_calls':0}))
'''


def verify_archived_normalizer(raw,expected_normalizer,expected_engine):
    folder=ROOT/'output/tests';folder.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='frozen-normalizer-',dir=folder) as temporary:
        root=Path(temporary)/'calculation';root.mkdir()
        with ZipFile(BytesIO(raw)) as z:
            names=z.namelist()
            if len(names)!=len(set(n.casefold() for n in names)) or len(names)>1024 or sum(i.file_size for i in z.infolist())>MAX_BYTES:
                raise ValueError('calculation_archive_shape')
            for name in names:member_name(name)
            z.extractall(root)
        future=Path(temporary)/'future-site';(future/NORMALIZER_PACKAGE).mkdir(parents=True)
        (future/NORMALIZER_PACKAGE/'__init__.py').write_text("raise RuntimeError('future_host_normalizer_must_not_load')\n",encoding='utf8')
        (future/'Stemmer.py').write_text("raise RuntimeError('future_host_accelerator_must_not_load')\n",encoding='utf8')
        (future/'snowballstemmer-9.9.9.dist-info').mkdir()
        (future/'snowballstemmer-9.9.9.dist-info/METADATA').write_text('Metadata-Version: 2.4\nName: snowballstemmer\nVersion: 9.9.9\n',encoding='utf8')
        process=subprocess.run([sys.executable,'-I','-B','-c',NORMALIZER_PROBE,str(root),str(future),expected_normalizer,expected_engine],
            cwd=root,capture_output=True,encoding='utf8',timeout=45)
        if process.returncode:raise ValueError('archived_normalizer_probe_failed: '+process.stderr[-1200:])
        return json.loads(process.stdout)


def freeze(release,destination,expected_engine,stamp,verify_existing=False,*,include_turkish_search=False,expected_normalizer=None):
    release=release.resolve();destination=destination.resolve()
    if not release.is_relative_to(ROOT/'output/local-build/releases'):raise ValueError('use_a_local_verified_release')
    if not (destination.is_relative_to(ROOT/'procurement_desktop/history') or destination.is_relative_to(ROOT/'output')):raise ValueError('archive_destination_outside_workspace')
    if destination.is_relative_to(release):raise ValueError('archive_destination_inside_release')
    if destination.exists() and not verify_existing:raise FileExistsError(destination)
    if include_turkish_search and (not isinstance(expected_normalizer,str) or not re.fullmatch('[a-f0-9]{64}',expected_normalizer)):
        raise ValueError('expected_normalizer_required')
    if not include_turkish_search and expected_normalizer is not None:raise ValueError('normalizer_not_requested')
    manifest_raw=(release/'manifest.json').read_bytes();manifest=json.loads(manifest_raw,object_pairs_hook=unique_object)['files']
    files={};sources={};folded=set();total=0
    for name,expected in manifest.items():
        parts=member_name(name);target=name
        if '__pycache__' in parts:continue
        if parts[0] not in PACKAGES or 'history' in parts:
            if not include_turkish_search or not name.startswith(NORMALIZER_PREFIX):continue
            target=name[len(NORMALIZER_PREFIX):];target_parts=member_name(target)
            if target_parts[0] not in (NORMALIZER_PACKAGE,NORMALIZER_DIST):continue
        if target.casefold() in folded:raise ValueError('calculation_archive_name_collision')
        folded.add(target.casefold())
        source=release/name
        if source.is_symlink():raise ValueError('release_member_symlink')
        source=source.resolve()
        if not source.is_relative_to(release):raise ValueError('release_member_path')
        if not source.is_file():raise ValueError('release_member_not_file')
        size=source.stat().st_size;total+=size
        if total>MAX_BYTES or len(files)>=1024:raise ValueError('calculation_archive_size')
        with source.open('rb') as stream:raw=stream.read(size+1)
        if len(raw)!=size:raise ValueError('release_member_size_changed')
        if sha256(raw).hexdigest()!=expected:raise ValueError('release_member_changed: '+name)
        files[target]=raw;sources[target]=name
    if not files:raise ValueError('calculation_archive_size')
    normalizer=normalizer_description(files,expected_normalizer) if include_turkish_search else None
    program="import sys,json;sys.path.insert(0,sys.argv[1]);from procurement_legal.analysis_identity import engine_fingerprint;from procurement_desktop import VERSION;print(json.dumps({'engine':engine_fingerprint(),'version':VERSION}))"
    process=subprocess.run([sys.executable,'-I','-B','-c',program,str(release)],capture_output=True,text=True,check=True,timeout=20)
    identity=json.loads(process.stdout)
    if identity['engine']!=expected_engine:raise ValueError('released_engine_mismatch')
    packed=BytesIO()
    with ZipFile(packed,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):
            info=ZipInfo(name,date_time=(stamp.year,stamp.month,stamp.day,0,0,0));info.create_system=0;info.compress_type=ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,raw,compress_type=ZIP_DEFLATED,compresslevel=9)
    raw=packed.getvalue()
    with ZipFile(BytesIO(raw)) as z:
        if sorted(z.namelist())!=sorted(files) or any(z.read(name)!=body for name,body in files.items()):raise ValueError('calculation_archive_bytes_changed')
    if normalizer is not None:normalizer['isolated_probe']=verify_archived_normalizer(raw,expected_normalizer,expected_engine)
    if verify_existing:
        if destination.read_bytes()!=raw:raise ValueError('existing_archive_differs_from_released_assets')
    else:
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open('xb') as f:f.write(raw)
    report={'archive_sha256':sha256(raw).hexdigest(),'engine_sha256':identity['engine'],'source_version':identity['version'],
        'source_manifest_sha256':sha256(manifest_raw).hexdigest(),'files':{k:sha256(v).hexdigest() for k,v in sorted(files.items())},
        'uncompressed_bytes':sum(map(len,files.values())),'verified_existing':verify_existing,'model_calls':0}
    if normalizer is not None:report.update(normalizer=normalizer,source_files=sources)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('release',type=Path);p.add_argument('destination',type=Path)
    p.add_argument('--expected-engine',required=True);p.add_argument('--stamp',type=date.fromisoformat,required=True);p.add_argument('--verify-existing',action='store_true')
    p.add_argument('--include-turkish-search',action='store_true');p.add_argument('--expected-normalizer')
    a=p.parse_args();print(json.dumps(freeze(a.release,a.destination,a.expected_engine,a.stamp,a.verify_existing,include_turkish_search=a.include_turkish_search,expected_normalizer=a.expected_normalizer)))
