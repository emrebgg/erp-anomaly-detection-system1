import json
from pathlib import Path

from general_benchmark.source import digest
from repeat_benchmark.pipeline import CODE, VERSION
from repeat_benchmark.core import FRESH_SEEDS


def test_repeat_registration_binds_code_and_explicit_scope():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / VERSION
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    assert set(plan['code_sha256']) == set(CODE)
    assert plan['fresh_seeds'] == FRESH_SEEDS
    assert plan['roles']['train'] == [0, 50000] and plan['roles']['calibration'] == [50000, 70000]
    assert plan['calibration_counts']['T2_invoice_cycling'] == 65
    assert plan['fresh_generation_requires_complete_freeze'] is True
    for path, checksum in plan['code_sha256'].items():
        assert digest(root / path) == checksum
    if (folder / 'manifest.json').exists():
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
        for path in folder.glob('*.json'):
            if path.name in manifest['files_sha256']:
                assert digest(path) == manifest['files_sha256'][path.name]
