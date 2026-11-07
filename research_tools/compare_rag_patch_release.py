"""Compare already-verified 1.20.0/1.20.1 manifests; no model calls."""
import argparse
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

PYTHON_CHANGES={'procurement_desktop/__init__.py','procurement_desktop/launcher.py','procurement_rag/service.py'}
ALLOWED=PYTHON_CHANGES|{'KULLANIM.md','provenance.json'}
CONSOLES={f'runtime/Lib/site-packages/bin/{name}.exe' for name in ('f2py','fastapi','httpx','idna','numpy-config','uvicorn')}
RECORDS={f'runtime/Lib/site-packages/{name}/RECORD' for name in ('fastapi-0.143.0.dist-info','httpx-0.28.1.dist-info','idna-3.20.dist-info','numpy-2.5.3.dist-info','uvicorn-0.54.0.dist-info')}


def console_without_zip_timestamps(path):
    raw=bytearray(path.read_bytes())
    with ZipFile(path) as archive:
        if archive.namelist()!=['__main__.py'] or archive.comment:raise ValueError('console_archive_shape')
        entry=archive.infolist()[0]
        # pip's Windows entry-point ZIP embeds build time in its local and
        # central headers. Every other byte, including PE and script, must match.
        for offset in (entry.header_offset+10,archive.start_dir+12):raw[offset:offset+4]=b'\0'*4
    return bytes(raw)


def normalized_record(root,name):
    rows=list(csv.reader((root/name).read_text(encoding='utf8').splitlines()))
    for row in rows:
        known=next((p for p in CONSOLES if row[0]=='../../bin/'+Path(p).name),None)
        if known:
            raw=(root/known).read_bytes()
            if row[1]!='sha256='+urlsafe_b64encode(sha256(raw).digest()).decode().rstrip('=') or row[2]!=str(len(raw)):
                raise ValueError('console_record_digest_changed')
            row[1]='validated_timestamp_only_console'
    return rows


def compare(original,patched):
    original=Path(original).resolve();patched=Path(patched).resolve()
    before=json.loads((original/'manifest.json').read_text(encoding='utf8'))['files']
    after=json.loads((patched/'manifest.json').read_text(encoding='utf8'))['files']
    changed=[name for name in sorted(set(before)|set(after)) if before.get(name)!=after.get(name)]
    unexpected=[name for name in changed if not name.startswith('web/dist/') and name not in ALLOWED|CONSOLES|RECORDS]
    if unexpected:raise ValueError('unexpected_patch_changes: '+','.join(unexpected))
    for name in CONSOLES:
        if console_without_zip_timestamps(original/name)!=console_without_zip_timestamps(patched/name):raise ValueError('console_code_changed: '+name)
    for name in RECORDS:
        if normalized_record(original,name)!=normalized_record(patched,name):raise ValueError('dependency_record_changed: '+name)
    py={name for name in changed if name.endswith('.py')}
    if py!=PYTHON_CHANGES:raise ValueError('patch_python_scope_changed')
    if "VERSION = '1.20.0'" not in (original/'procurement_desktop/__init__.py').read_text(encoding='utf8'):raise ValueError('original_version_changed')
    if "VERSION = '1.20.1'" not in (patched/'procurement_desktop/__init__.py').read_text(encoding='utf8'):raise ValueError('patched_version_changed')
    return {'passed':True,'original_version':'1.20.0','patched_version':'1.20.1','changed_python_files':sorted(py),
        'runtime_code_and_dependency_wheels_unchanged':True,'calculation_and_rag_policy_sources_unchanged':True,
        'console_timestamp_only_files':len([p for p in changed if p in CONSOLES]),'corresponding_record_updates':len([p for p in changed if p in RECORDS]),
        'corpus_and_history_archives_unchanged':True,'normalizer_files_unchanged':True,
        'original_manifest_sha256':sha256((original/'manifest.json').read_bytes()).hexdigest(),
        'patched_manifest_sha256':sha256((patched/'manifest.json').read_bytes()).hexdigest(),
        'model_calls':0,'requires_separate_zip_integrity_verification':True}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('original',type=Path);p.add_argument('patched',type=Path)
    a=p.parse_args();print(json.dumps(compare(a.original,a.patched),ensure_ascii=False))
