"""Read-only, fail-closed publication of separately pinned synthetic experiments."""
import hashlib
import json
from pathlib import Path

from .analysis_identity import engine_fingerprint
from .corpus import Corpus
from . import evaluation_release

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT/'docs/benchmarks/procurement_study_v1'
FILES = {'inputs': 'inputs.json', 'answers': 'answers.json', 'controls': 'controls.json', 'llm': 'llm.json'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def study_fingerprint():
    names = ['research_tools/procurement_study_data.py', 'research_tools/procurement_study.py']
    return sha(json.dumps({p: sha((ROOT/p).read_bytes()) for p in names}, sort_keys=True).encode())


def verified_bundle(directory=None):
    folder = Path(directory or DIRECTORY)
    raw = (folder/'release.json').read_bytes()
    if sha(raw) != getattr(evaluation_release, 'STUDY_RELEASE_SHA256', None):
        raise ValueError('study_release_hash_mismatch')
    release = json.loads(raw)
    from procurement_desktop.history import LEGACY_ENGINE, LEGACY_CORPUS, verified_archive
    archived = (release['engine_sha256'], release['registry_sha256']) == (LEGACY_ENGINE, LEGACY_CORPUS)
    if archived:
        verified_archive()
        source_valid = True
    else:
        corpus = Corpus()
        source_valid = (release['engine_sha256'] == engine_fingerprint() and release['registry_sha256'] == corpus.registry_sha256
                        and all(x['verified'] for x in corpus.documents.values()) and all(x['verified'] for x in corpus.excerpts.values()))
    if not source_valid or release['study_sha256'] != study_fingerprint():
        raise ValueError('study_release_stale_or_invalid')
    data = {}
    for key, filename in FILES.items():
        content = (folder/filename).read_bytes()
        if sha(content) != release['files'][key]:
            raise ValueError('study_file_hash_mismatch')
        data[key] = json.loads(content)
    for key in ('controls', 'llm'):
        r = data[key]
        if (r['kind'] != 'developer_synthetic_stress' or r['expert_validated'] is not False
                or r['independent_holdout'] is not False or r['real_hospital_performance'] is not False
                or r['legal_accuracy'] is not None or r['engine_sha256'] != release['engine_sha256']
                or r['registry_sha256'] != release['registry_sha256']
                or r['inputs_sha256'] != release['files']['inputs']):
            raise ValueError('study_provenance_invalid')
    return data


def summary():
    bundle = verified_bundle(); controls, llm = bundle['controls'], bundle['llm']
    return {
        'version': 'procurement_study_v1', 'kind': 'developer_synthetic_stress',
        'synthetic': True, 'expert_validated': False, 'independent_holdout': False,
        'real_hospital_performance': False, 'legal_accuracy': None,
        'generated_at': controls['generated_at'], 'engine_sha256': controls['engine_sha256'],
        'registry_sha256': controls['registry_sha256'],
        'archived': controls['engine_sha256'] != engine_fingerprint(),
        'current_compatible': controls['engine_sha256'] == engine_fingerprint(),
        'cases': controls['cases'], 'groups': controls['groups'], 'families': controls['families'],
        'operational': controls['operational'], 'source_policy': controls['source_policy'],
        'invariance': controls['invariance'], 'performance': controls['performance'],
        'llm': {k: llm[k] for k in ('executed', 'model', 'selected_cases', 'attempts', 'accepted', 'fallback',
                    'not_called', 'failures', 'latency', 'expert_scored', 'selection_policy', 'model_digests')},
    }
