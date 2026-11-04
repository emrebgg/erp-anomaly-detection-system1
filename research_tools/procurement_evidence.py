"""Preserve indexed source versions without rewriting published evidence hashes."""
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def _inside(root, path):
    root = Path(root).resolve()
    candidate = Path(path)
    candidate = (candidate if candidate.is_absolute() else root/candidate).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError('path_outside_workspace')
    return candidate


def _matches(raw, item):
    return len(raw) == item['bytes'] and sha256(raw).hexdigest() == item['sha256']


def _index(root, phase):
    phase = _inside(root, phase)
    raw = _inside(root, phase/'evidence-index.json').read_bytes()
    index = json.loads(raw)
    rows = index.get('files') if isinstance(index, dict) else None
    if not isinstance(rows, list) or not rows or len(rows) > 10000:
        raise ValueError('invalid_evidence_index')
    seen = set()
    for item in rows:
        if (not isinstance(item, dict) or not isinstance(item.get('path'), str)
                or not isinstance(item.get('sha256'), str) or not re.fullmatch('[a-f0-9]{64}', item['sha256'])
                or type(item.get('bytes')) is not int or item['bytes'] < 0):
            raise ValueError('invalid_evidence_entry')
        if Path(item['path']).is_absolute():
            raise ValueError('absolute_evidence_path')
        path = _inside(root, item['path'])
        if path in seen:
            raise ValueError('duplicate_evidence_path')
        seen.add(path)
    return phase, sha256(raw).hexdigest(), rows


def _mutable(root, item):
    """Named output artifacts stay at their original path; working sources can evolve."""
    return not _inside(root, item['path']).is_relative_to(_inside(root, 'output'))


def _snapshot_root(root, phase):
    value = _inside(root, phase/'source-snapshots')
    if not value.is_relative_to(phase):
        raise ValueError('snapshot_outside_phase')
    return value


def capture_index(root, phase, recoveries=None):
    root = Path(root).resolve()
    phase, index_hash, rows = _index(root, phase)
    manifest_path = _inside(root, phase/'source-snapshots.json')
    if manifest_path.exists():
        return verify_index(root, phase)
    recoveries = recoveries or {}
    if not isinstance(recoveries, dict) or not set(recoveries) <= {r['path'] for r in rows}:
        raise ValueError('invalid_recovery_map')
    plans = []
    # Read and validate every input before writing any snapshots.
    for item in rows:
        path = _inside(root, item['path'])
        raw = path.read_bytes() if path.is_file() else None
        origin = 'working_source_verified'
        recovery = None
        if raw is None or not _matches(raw, item):
            if not _mutable(root, item) or item['path'] not in recoveries:
                raise ValueError('indexed_bytes_unavailable: '+item['path'])
            recovery = _inside(root, recoveries[item['path']])
            raw = recovery.read_bytes()
            if not _matches(raw, item):
                raise ValueError('recovery_hash_mismatch: '+item['path'])
            origin = 'recovery_verified_against_original_index'
        if _mutable(root, item):
            relative = path.relative_to(root)
            target = _inside(root, _snapshot_root(root, phase)/relative)
            if not target.is_relative_to(_snapshot_root(root, phase)):
                raise ValueError('snapshot_outside_phase')
            if target.exists() and (not target.is_file() or not _matches(target.read_bytes(), item)):
                raise ValueError('snapshot_conflict: '+item['path'])
            plans.append((item, raw, target, origin, recovery))
    snapshots = []
    for item, raw, target, origin, recovery in plans:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open('xb') as stream:
                stream.write(raw)
        if not _matches(target.read_bytes(), item):
            raise ValueError('snapshot_write_failed')
        snapshots.append({'original_path': item['path'], 'snapshot_path': target.relative_to(root).as_posix(),
                          'sha256': item['sha256'], 'bytes': item['bytes'], 'origin': origin,
                          'recovery_path': recovery.relative_to(root).as_posix() if recovery else None})
    manifest = {'format': 'procurement_source_snapshots_v1', 'index_sha256': index_hash,
                'captured_at': datetime.now(timezone.utc).isoformat(), 'snapshots': snapshots,
                'original_index_modified': False, 'source_authentication_claimed': False}
    with manifest_path.open('x', encoding='utf-8') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    return verify_index(root, phase)


def verify_index(root, phase):
    root = Path(root).resolve()
    phase, index_hash, rows = _index(root, phase)
    manifest = json.loads(_inside(root, phase/'source-snapshots.json').read_text(encoding='utf-8'))
    if (not isinstance(manifest, dict) or manifest.get('format') != 'procurement_source_snapshots_v1'
            or manifest.get('index_sha256') != index_hash or not isinstance(manifest.get('snapshots'), list)):
        raise ValueError('snapshot_manifest_mismatch')
    mapped = {}
    for item in manifest['snapshots']:
        if not isinstance(item, dict) or not isinstance(item.get('original_path'), str) or item['original_path'] in mapped:
            raise ValueError('invalid_snapshot_entry')
        mapped[item['original_path']] = item
    if set(mapped) != {r['path'] for r in rows if _mutable(root, r)}:
        raise ValueError('snapshot_coverage_mismatch')
    drift = []
    for item in rows:
        current = _inside(root, item['path'])
        if _mutable(root, item):
            snapshot = mapped[item['path']]
            if snapshot.get('sha256') != item['sha256'] or snapshot.get('bytes') != item['bytes']:
                raise ValueError('snapshot_identity_mismatch')
            target = _inside(root, snapshot.get('snapshot_path', ''))
            if not target.is_relative_to(_snapshot_root(root, phase)):
                raise ValueError('snapshot_outside_phase')
            if not target.is_file() or not _matches(target.read_bytes(), item):
                raise ValueError('snapshot_integrity_failed: '+item['path'])
            if not current.is_file() or not _matches(current.read_bytes(), item):
                drift.append(item['path'])
        elif not current.is_file() or not _matches(current.read_bytes(), item):
            raise ValueError('artifact_integrity_failed: '+item['path'])
    return {'passed': True, 'phase': phase.relative_to(root).as_posix(), 'indexed_files': len(rows),
            'source_snapshots': len(mapped), 'working_source_drift': drift, 'index_sha256': index_hash,
            'original_index_modified': False, 'source_authentication_claimed': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['capture', 'verify'])
    parser.add_argument('phase')
    parser.add_argument('--recoveries', type=Path)
    args = parser.parse_args()
    recoveries = json.loads(args.recoveries.read_text(encoding='utf-8')) if args.recoveries else None
    value = capture_index(ROOT, args.phase, recoveries) if args.action == 'capture' else verify_index(ROOT, args.phase)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
