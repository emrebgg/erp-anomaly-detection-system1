"""Published experiment summaries, separated by source and evaluation protocol."""
from pathlib import Path
from hashlib import sha256
from math import isfinite

from payables_model import pipeline as v1
from payables_model_v2 import pipeline as v2
from payables_model_v3 import pipeline as v3

VERSIONS = [('payables_model_v1', v1.verify), ('payables_model_v2', v2.verify), ('payables_model_v3', v3.verify)]
NAMES = {'synb2b': 'SynB2B', 'finrca': 'FinRCA'}


def probability(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError('invalid_published_metric')
    return value


def experiments(root):
    root = Path(root)
    items = []
    for version, verify in VERSIONS:
        base = {'version': version, 'availability': 'unavailable', 'synthetic': True, 'promoted': False,
                'legal_validation': False, 'real_company_validated': False, 'results': [], 'report_sha256': None}
        try:
            report = verify(root)
            if (report['version'] != version or report['synthetic'] is not True or report['promoted'] is not False
                    or report['legal_validation'] is not False or report['real_company_validated'] is not False):
                raise ValueError('unsupported_published_provenance')
            rows = []
            selected = report.get('selected_profile', report.get('candidate'))
            worlds = report['worlds']
            if len({(w['kind'], w['seed']) for w in worlds}) != len(worlds):
                raise ValueError('duplicate_published_world')
            for source in NAMES:
                profile = 'retained_v2' if version == 'payables_model_v3' and source == 'finrca' else selected
                metric = report['profiles'][profile]
                if version != 'payables_model_v3':
                    metric = metric[source]
                source_worlds = [w for w in worlds if w['kind'] == source]
                counts = [w['records'] for w in source_worlds]
                if not counts or any(type(n) is not int or n <= 0 for n in counts):
                    raise ValueError('invalid_published_counts')
                rows.append({'source': source, 'profile': profile, 'records': sum(counts), 'test_groups': len(counts),
                    'precision': probability(metric['target_precision']), 'recall': probability(metric['target_recall']),
                    'average_precision': probability(metric['average_precision'])})
            if sum(r['records'] for r in rows) != report['unique_test_records']:
                raise ValueError('published_count_mismatch')
            base.update(availability='verified', results=rows,
                report_sha256=sha256((root/'docs/benchmarks'/version/'report.json').read_bytes()).hexdigest(),
                prediction_lock_sha256=report['prediction_lock_sha256'],
                acceptance_met=report['acceptance_met'], display_seed=report['display_seed'],
                metric_aggregation='mean_across_test_groups_and_training_seeds',
                detail_url='/fatura-odeme')
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass  # A failed experiment does not hide healthy sources or retain old metrics.
        items.append(base)
    return items


def model_sources(root, reports=None):
    root = Path(root)
    reports = reports if reports is not None else experiments(root)
    current = next(r for r in reports if r['version'] == 'payables_model_v3')
    result = []
    from payables_model_v3.core import cohorts
    for source, name in NAMES.items():
        metric = next((r for r in current['results'] if r['source'] == source), None)
        folders = [root/'outputs/payables_model_v3/worlds'/f'{kind}_{seed}' for kind, seed in cohorts('test') if kind == source]
        present = bool(metric) and all((f/'predictions.parquet').is_file() for f in folders)
        result.append({'id': source, 'name': name, 'synthetic': True, 'legal_labels_available': False,
            'availability': 'report_verified' if metric else 'unavailable', 'browsable': present,
            'records': metric['records'] if metric else None, 'test_groups': metric['test_groups'] if metric else None,
            'unit': 'fatura' if source == 'synb2b' else 'vaka',
            'scope': 'Sentetik fatura işlemleri' if source == 'synb2b' else 'Birincil kaydı verilen sentetik finans vakaları',
            'limitation': 'Gerçek hastane veya mevzuat ihlal etiketi değildir. Sayılar kilitli test raporundandır; kayıt bütünlüğü açılırken ayrıca denetlenir.',
            'browse_url': '/veri-kaynaklari?source='+source+'&view=all',
            'report_sha256': current['report_sha256']})
    return result
