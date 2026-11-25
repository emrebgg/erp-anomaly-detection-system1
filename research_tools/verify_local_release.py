"""Verify every ZIP member against the manifest before extracting a fresh copy."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zipfile


def verify(archive, destination):
    destination=destination.resolve()
    if destination.exists(): raise ValueError('Extraction destination must be new.')
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(set(names))!=len(names): raise ValueError('Duplicate archive members')
        top={name.split('/')[0] for name in names}
        if len(top)!=1: raise ValueError('Unexpected archive roots')
        prefix=top.pop()+'/'
        manifest=json.loads(z.read(prefix+'manifest.json'))
        expected={prefix+p for p in manifest['files']}|{prefix+'manifest.json'}
        if set(names)!=expected: raise ValueError('Archive content differs from manifest')
        for relative,checksum in manifest['files'].items():
            if sha256(z.read(prefix+relative)).hexdigest()!=checksum: raise ValueError('Member SHA-256 mismatch: '+relative)
        if any(name.endswith('incelemeler.sqlite3') or name.startswith(prefix+'user_data/') or '/__pycache__/' in name or any(part in name.casefold() for part in ('/dataset-library/','/dataset-full/')) for name in names):
            raise ValueError('Unexpected runtime/user record in archive')
        for name in names:
            if not (destination/name).resolve().is_relative_to(destination): raise ValueError('Unsafe archive member')
        z.extractall(destination)
    return {'passed':True,'archive_sha256':sha256(archive.read_bytes()).hexdigest(),
            'verified_members':len(names),'fresh_copy':str(destination/prefix.rstrip('/')),'user_database_shipped':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('archive',type=Path); parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(args.archive,args.destination),ensure_ascii=False))
