"""Historical dataset audit summaries; no download, training or fabricated metrics."""
import json
from pathlib import Path

from finrca_benchmark.core import sha


def report(root):
    folder = Path(root).resolve() / 'docs/research/2026-10-20'
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    for name, checksum in manifest['files_sha256'].items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder) or sha(path) != checksum:
            raise ValueError('Veri araştırmasının dosya özeti uyuşmuyor.')
    summary = json.loads((folder / 'availability.json').read_text(encoding='utf8'))
    audit = json.loads((folder / 'cartel_source_audit.json').read_text(encoding='utf8'))
    cache = json.loads((folder / 'cartel_cache_manifest.json').read_text(encoding='utf8'))
    frame = audit['frames']['df_full']
    counts = frame['is_cartel_counts']
    if (audit['source_sha256'] != cache['source_sha256'] or sum(counts.values()) != frame['rows']
            or counts['True'] + counts['False'] != summary['european_cartels']['labeled_rows_before_publisher_filters']
            or frame['rows'] != summary['european_cartels']['raw_rows_before_publisher_filters']
            or summary['european_cartels']['unlabeled_are_negatives'] is not False
            or summary['european_cartels']['model_trained'] is not False):
        raise ValueError('Gerçek veri sayımı veya etiket sınırları uyuşmuyor.')
    return {'version': 'dataset_readiness_20261020', **summary,
            'scope': 'Historical verified download/schema/count audit as of 2026-10-20. Not a live availability monitor or a success claim.'}
