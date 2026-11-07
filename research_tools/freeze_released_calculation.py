"""Archive all calculation assets from a verified release; do not guess extensions."""
import argparse
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
PACKAGES={'procurement_desktop','procurement_legal','procurement_grounding','procurement_reasoning',
    'procurement_tender','procurement_contract','procurement_payment','procurement_budget',
    'procurement_rag','procurement_process','payables_system2','payables_model'}


def freeze(release,destination,expected_engine,stamp,verify_existing=False):
    release=release.resolve();destination=destination.resolve()
    if not release.is_relative_to(ROOT/'output/local-build/releases'):raise ValueError('use_a_local_verified_release')
    if not (destination.is_relative_to(ROOT/'procurement_desktop/history') or destination.is_relative_to(ROOT/'output')):raise ValueError('archive_destination_outside_workspace')
    if destination.exists() and not verify_existing:raise FileExistsError(destination)
    manifest_raw=(release/'manifest.json').read_bytes();manifest=json.loads(manifest_raw)['files'];files={}
    for name,expected in manifest.items():
        parts=Path(name).parts
        if parts[0] not in PACKAGES or 'history' in parts or '__pycache__' in parts:continue
        source=(release/name).resolve()
        if not source.is_relative_to(release):raise ValueError('release_member_path')
        raw=source.read_bytes()
        if sha256(raw).hexdigest()!=expected:raise ValueError('release_member_changed: '+name)
        files[name]=raw
    if not files or sum(map(len,files.values()))>32*1024*1024:raise ValueError('calculation_archive_size')
    program="import sys,json;sys.path.insert(0,sys.argv[1]);from procurement_legal.analysis_identity import engine_fingerprint;from procurement_desktop import VERSION;print(json.dumps({'engine':engine_fingerprint(),'version':VERSION}))"
    process=subprocess.run([sys.executable,'-I','-c',program,str(release)],capture_output=True,text=True,check=True,timeout=20)
    identity=json.loads(process.stdout)
    if identity['engine']!=expected_engine:raise ValueError('released_engine_mismatch')
    packed=BytesIO()
    with ZipFile(packed,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):
            info=ZipInfo(name,date_time=(stamp.year,stamp.month,stamp.day,0,0,0));info.create_system=0;info.compress_type=ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,raw,compress_type=ZIP_DEFLATED,compresslevel=9)
    raw=packed.getvalue()
    if verify_existing:
        if destination.read_bytes()!=raw:raise ValueError('existing_archive_differs_from_released_assets')
    else:
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open('xb') as f:f.write(raw)
    return {'archive_sha256':sha256(raw).hexdigest(),'engine_sha256':identity['engine'],'source_version':identity['version'],
        'source_manifest_sha256':sha256(manifest_raw).hexdigest(),'files':{k:sha256(v).hexdigest() for k,v in sorted(files.items())},
        'uncompressed_bytes':sum(map(len,files.values())),'verified_existing':verify_existing,'model_calls':0}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('release',type=Path);p.add_argument('destination',type=Path)
    p.add_argument('--expected-engine',required=True);p.add_argument('--stamp',type=date.fromisoformat,required=True);p.add_argument('--verify-existing',action='store_true')
    a=p.parse_args();print(json.dumps(freeze(a.release,a.destination,a.expected_engine,a.stamp,a.verify_existing)))
