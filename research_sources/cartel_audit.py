"""Recount the pinned Rdata without executing the publisher's R scripts."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import warnings

import pandas as pd


def run(root):
    import rdata
    root = Path(root).resolve()
    path = root / 'data/research_2026_10_19/cartels_rdata.Rdata'
    payload = path.read_bytes()
    if hashlib.md5(payload).hexdigest() != '759708282c40e9bfbf16392a791d20ff':
        raise ValueError('Publisher Rdata digest differs')
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        objects = rdata.read_rda(path)
    frames = {name: value for name, value in objects.items() if isinstance(value, pd.DataFrame)}
    result = {'version': 'cartel_source_audit_20261020', 'source_url': 'https://zenodo.org/records/17595875',
        'source_sha256': hashlib.sha256(payload).hexdigest(), 'publisher_md5_matches': True,
        'rdata_version': importlib.metadata.version('rdata'), 'publisher_code_executed': False,
        'objects': {name: type(value).__name__ for name, value in objects.items()},
        'parser_warnings': sorted(set(str(w.message) for w in captured)), 'frames': {}}
    for name, frame in frames.items():
        summary = {'rows': len(frame), 'columns': list(frame), 'memory_bytes': int(frame.memory_usage(deep=True).sum())}
        for column in ['is_cartel', 'country', 'cartel_id', 'bid_iswinning']:
            if column in frame:
                counts = frame[column].astype('string').fillna('<MISSING>').value_counts(dropna=False)
                summary[column + '_counts'] = {str(k): int(v) for k, v in counts.items()}
        if 'is_cartel' in frame:
            known = frame.is_cartel.notna()
            summary['labeled_rows_before_publisher_filters'] = int(known.sum())
            if 'country' in frame:
                summary['labeled_by_country'] = {str(k): int(v) for k, v in frame.loc[known, 'country'].value_counts().items()}
            if 'cartel_id' in frame:
                summary['labeled_cartel_groups'] = int(frame.loc[known, 'cartel_id'].nunique())
        result['frames'][name] = summary
    if not frames:
        raise ValueError('No Rdata frames found; inspect parser output')
    out = root / 'outputs/research_20261020'
    out.mkdir(parents=True, exist_ok=True)
    target = out / 'cartel_source_audit.json'
    if target.exists() and json.loads(target.read_text(encoding='utf8')) != result:
        raise ValueError('Preserve prior Rdata audit')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print(json.dumps({'objects': result['objects'], 'frames': {n: {k: v for k, v in s.items() if k in ['rows', 'labeled_rows_before_publisher_filters', 'labeled_by_country', 'labeled_cartel_groups']}
        for n, s in result['frames'].items()}}, indent=2), flush=True)
    return result


if __name__ == '__main__':
    run(Path.cwd())
