"""Collect accepted, already-stored real model drafts from benchmark evidence.

Only attempts whose ``status`` is ``llm_draft`` and that carry the exact model
packet are used. Drafts are de-duplicated by the normalised output text so the
same generation copied into several evidence folders is counted once. No new
model call is made.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GLOB = 'docs/benchmarks/**/*.json'
MAX_BYTES = 30 * 1024 * 1024


def _walk(value, found):
    if isinstance(value, dict):
        if 'packet' in value and 'output' in value and 'status' in value:
            found.append(value)
            return
        for v in value.values():
            _walk(v, found)
    elif isinstance(value, list):
        for v in value:
            _walk(v, found)


def output_sha256(output: dict) -> str:
    return sha256(json.dumps(output, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def harvest(root: Path = ROOT, pattern: str = DEFAULT_GLOB) -> list[dict]:
    items: dict[str, dict] = {}
    for path in sorted(root.glob(pattern)):
        if path.stat().st_size > MAX_BYTES:
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        found: list[dict] = []
        _walk(data, found)
        for attempt in found:
            out, packet = attempt.get('output'), attempt.get('packet')
            if attempt.get('status') != 'llm_draft' or not isinstance(out, dict) or not isinstance(packet, dict):
                continue
            if not {'case_summary', 'connections'} <= set(out):
                continue
            key = output_sha256(out)
            rel = path.relative_to(root).as_posix()
            if key in items:
                items[key]['evidence_files'].append(rel)
                continue
            items[key] = {
                'draft_id': key[:16],
                'output_sha256': key,
                'policy_version': packet.get('version'),
                'control': packet.get('control'),
                'finding_id': packet.get('finding_id'),
                'model': (attempt.get('model_identity') or {}).get('model'),
                'model_digest': (attempt.get('model_identity') or {}).get('model_digest'),
                'generated_at': attempt.get('generated_at'),
                'packet_sha256': attempt.get('packet_sha256'),
                'reply_sha256': attempt.get('reply_sha256'),
                'evidence_files': [rel],
                'packet': packet,
                'output': out,
            }
    return sorted(items.values(), key=lambda d: (str(d['policy_version']), str(d['control']), d['draft_id']))
