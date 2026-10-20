"""Fetch only pinned operational data, source and specs; never execute source."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath

import requests

REPO = 'PratikGhawate/FinRCA-AI-Bench'
COMMIT = '76c93ec32536e29826e2ab9e68b58e0351410bc7'
BASE = f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/'
TOP = {'README.md', 'LICENSE', 'requirements.txt', 'config.yaml', 'generate_finrca_bench.py'}


def selected(path):
    return (path in TOP or path.startswith(('src/', 'docs/', 'tests/'))
        or (path.startswith('data/benchmark/') and not path.startswith('data/benchmark/internal/')
            and not path.endswith('causal_edges.csv') and path != 'data/benchmark/benchmark_questions.jsonl'))


def file_path(root, path):
    parts = PurePosixPath(path).parts
    if not parts or PurePosixPath(path).is_absolute() or any(p in ('..', '.') or ':' in p or '\\' in p for p in parts):
        raise ValueError('Unsafe publisher path')
    result = root.joinpath(*parts).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError('Publisher path outside source directory')
    return result


def git_blob(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def fetch(root):
    root = Path(root).resolve()
    folder = root / 'data/finrca/raw' / COMMIT
    folder.mkdir(parents=True, exist_ok=True)
    response = requests.get(f'https://api.github.com/repos/{REPO}/git/trees/{COMMIT}?recursive=1', timeout=45)
    response.raise_for_status()
    tree = response.json()
    if tree.get('truncated') or not isinstance(tree.get('tree'), list):
        raise ValueError('Incomplete publisher tree')
    items = [x for x in tree['tree'] if x['type'] == 'blob' and selected(x['path'])]
    if not items or sum(x['size'] for x in items) > 100_000_000:
        raise ValueError('Unexpected source inventory/budget')

    def one(item):
        path = file_path(folder, item['path'])
        if path.exists():
            data = path.read_bytes()
        else:
            reply = requests.get(BASE + item['path'], timeout=60)
            reply.raise_for_status()
            data = reply.content
        if len(data) != item['size'] or git_blob(data) != item['sha']:
            raise ValueError('Preserve mismatched publisher file: ' + item['path'])
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return item['path'], {'bytes': len(data), 'git_blob_sha1': item['sha'], 'sha256': hashlib.sha256(data).hexdigest()}

    with ThreadPoolExecutor(max_workers=6) as workers:
        files = dict(workers.map(one, items))
    manifest = {'repo': REPO, 'commit': COMMIT, 'base_url': BASE, 'file_count': len(files),
        'bytes': sum(x['bytes'] for x in files.values()), 'publisher_code_executed': False,
        'excluded': ['results/', 'data/raw_clean/', 'data/benchmark/internal/', 'causal_edges.csv', 'root benchmark_questions.jsonl'],
        'files': files}
    encoded = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    path = folder / 'download_manifest_routing_v2.json'
    if path.exists() and json.loads(path.read_text(encoding='utf8')) != manifest:
        raise ValueError('Preserve prior download manifest')
    path.write_text(encoded, encoding='utf8', newline='\n')
    print(json.dumps({k: manifest[k] for k in ['repo', 'commit', 'file_count', 'bytes', 'publisher_code_executed']}, indent=2))
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    fetch(args.root)
