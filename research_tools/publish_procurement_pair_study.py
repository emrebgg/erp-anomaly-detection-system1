"""Publish exact research bytes, then replay without additional model calls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from . import procurement_pair_study as study


def publish(source, target):
    source, target = Path(source), Path(target)
    plan = study.load(source)
    result = study.report(source)
    if any(m['recorded_requests'] != m['planned_requests'] for m in result['models']):
        raise ValueError('pair_publication_incomplete')
    target.mkdir(parents=True, exist_ok=True)
    paths = [source / 'plan.json', *[source / (name + '-frozen.py') for name in study.modules()]]
    for model in plan['models']:
        folder = source / model.replace(':', '-').replace('/', '-')
        paths.extend(sorted(folder.glob('*.json')))
    for path in paths:
        destination = target / path.relative_to(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != path.read_bytes():
            raise ValueError('pair_publication_changed')
        destination.write_bytes(path.read_bytes())
    replay = study.report(target)
    if replay != result:
        raise ValueError('pair_publication_replay')
    study.write(target / 'results-summary.json', result)
    included = [p for p in target.rglob('*') if p.is_file() and p.name != 'manifest.json']
    manifest = {'plan_sha256': plan['plan_sha256'], 'offline_model_reply_replay_equal': True,
                'source_receipt_requires_original_report_pdf': True,
                'files': [{'path': p.relative_to(target).as_posix(), 'bytes': p.stat().st_size,
                           'sha256': sha256(p.read_bytes()).hexdigest()} for p in sorted(included)],
                'legal_validation': False, 'semantic_validation': False, 'model_origin_authenticated': False}
    study.write(target / 'manifest.json', manifest)
    return {'published_files': len(manifest['files']), 'recorded_model_replies': sum(m['recorded_requests'] for m in result['models']),
            'replay_equal': True, 'legal_validation': False}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('target', type=Path)
    a = p.parse_args()
    print(json.dumps(publish(a.source, a.target)))
