"""Fixed developer regression evaluation. Expected answers never enter review/LLM input."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json

from . import VERSION
from .corpus import Corpus
from .engine import analyze
from .schemas import ReviewRequest
from . import evaluation_release as release
from .analysis_identity import engine_fingerprint

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).parent/'evaluation_cases'
REPORT = ROOT/'docs/benchmarks/procurement_legal_v4_scenarios.json'
STATUSES = ('review_candidate', 'insufficient_evidence', 'no_signal')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint():
    return engine_fingerprint()


def read_set():
    raw = (CASES/'inputs.json').read_bytes(); answers = (CASES/'answers.json').read_bytes()
    if sha(raw) != release.INPUTS_SHA256 or sha(answers) != release.ANSWERS_SHA256:
        raise ValueError('scenario_artifact_hash_mismatch')
    cases, labels = json.loads(raw), json.loads(answers)
    extra_raw = (CASES/'inputs_v4_additions.json').read_bytes()
    extra_answers = (CASES/'answers_v4_additions.json').read_bytes()
    if sha(extra_raw) != release.EXT_INPUTS_SHA256 or sha(extra_answers) != release.EXT_ANSWERS_SHA256:
        raise ValueError('scenario_artifact_hash_mismatch')
    extra, extra_labels = json.loads(extra_raw), json.loads(extra_answers)
    if extra['synthetic'] is not True or extra_labels['expert_validated'] is not False or extra_labels['independent_holdout'] is not False:
        raise ValueError('unsupported_scenario_provenance')
    cases['items'].extend(extra['items'])
    labels['controls'].extend(extra_labels['controls'])
    labels['legal_reference_policy'].extend(extra_labels['legal_reference_policy'])
    if cases['synthetic'] is not True or labels['expert_validated'] is not False or labels['independent_holdout'] is not False:
        raise ValueError('unsupported_scenario_provenance')
    ids = [r['id'] for r in cases['items']]
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate_scenario_id')
    return cases, labels


def run_evaluation():
    cases, labels = read_set()
    # Analyzer receives only validated record data, never case ids/expected answers.
    results = {r['id']: analyze(ReviewRequest.model_validate(r['input'])) for r in cases['items']}
    outcomes, legal_outcomes = [], []
    confusion = {s: {t: 0 for t in STATUSES} for s in STATUSES}
    tp = fp = fn = 0
    for check in labels['controls']:
        actual = next(c['status'] for c in results[check['case_id']]['controls'] if c['id'] == check['control'])
        expected = check['expected']; confusion[expected][actual] += 1
        tp += expected == actual == 'review_candidate'
        fp += actual == 'review_candidate' and expected != 'review_candidate'
        fn += expected == 'review_candidate' and actual != 'review_candidate'
        outcomes.append({**check, 'actual': actual, 'passed': actual == expected})
    for check in labels['legal_reference_policy']:
        refs = [r for f in results[check['case_id']]['findings'] if f['control'] == check['control']
                for r in f['legal_references'] if r['source_id'] == check['source_id']]
        actual = [{k: r['applicability'][k] for k in ('eligibility', 'temporal_status')} for r in refs]
        passed = bool(actual) and all(all(r[k] == check[k] for k in r) for r in actual)
        legal_outcomes.append({**check, 'actual': actual, 'passed': passed})
    return {'version': VERSION, 'generated_at': datetime.now(timezone.utc).isoformat(),
        'kind': 'developer_synthetic_regression', 'expert_validated': False, 'independent_holdout': False,
        'real_hospital_performance': False, 'ml_model_metrics_modified': False,
        'cases': len(results),
        'suite_parts': {'historical_v3': 44, 'v4_additions': len(results)-44},
        'artifact_sha256': {'inputs_v3': release.INPUTS_SHA256, 'answers_v3': release.ANSWERS_SHA256,
                           'inputs_v4_additions': release.EXT_INPUTS_SHA256, 'answers_v4_additions': release.EXT_ANSWERS_SHA256},
        'code_sha256': fingerprint(), 'registry_sha256': Corpus().registry_sha256,
        'operational_controls': {'checks': len(outcomes), 'passed': sum(r['passed'] for r in outcomes),
            'precision': tp/(tp+fp) if tp+fp else None, 'recall': tp/(tp+fn) if tp+fn else None,
            'confusion': confusion, 'outcomes': outcomes},
        'legal_reference_policy': {'checks': len(legal_outcomes), 'passed': sum(r['passed'] for r in legal_outcomes),
            'scope': 'Kaynak seçimi, tarih ve kapsam kuralları; hukuki gerekçenin doğruluğu değildir.', 'outcomes': legal_outcomes},
        'llm_reasoning': {'measured': False, 'expert_review_required': True, 'legal_accuracy': None},
        'legal_validation': False, 'real_precision': None, 'real_recall': None}


def verified_report(path=None):
    raw = Path(path or REPORT).read_bytes()
    if sha(raw) != release.REPORT_SHA256:
        raise ValueError('evaluation_report_hash_mismatch')
    report = json.loads(raw); read_set()
    if report['version'] != VERSION:
        from procurement_desktop.history import verified_archive, LEGACY_ENGINE, LEGACY_CORPUS
        verified_archive()
        if (report['version'] != 'procurement_legal_v4' or report['code_sha256'] != LEGACY_ENGINE
                or report['registry_sha256'] != LEGACY_CORPUS or report['expert_validated'] is not False
                or report['legal_validation'] is not False):
            raise ValueError('evaluation_archived_report_invalid')
        return {**report, 'archived': True, 'current_compatible': False,
                'current_version': VERSION, 'current_code_sha256': fingerprint(),
                'verification_scope': 'pinned_v4_report_inputs_and_historical_implementation'}
    corpus = Corpus()
    if (report['version'] != VERSION or report['code_sha256'] != fingerprint()
            or report['registry_sha256'] != corpus.registry_sha256
            or corpus.summary()['verified_documents'] != corpus.summary()['total_documents']
            or not all(e['verified'] for e in corpus.excerpts.values())
            or report['expert_validated'] is not False or report['legal_validation'] is not False):
        raise ValueError('evaluation_report_stale_or_invalid')
    return report


def expert_packet():
    cases, _ = read_set()
    items = []
    for r in cases['items']:
        analysis = analyze(ReviewRequest.model_validate(r['input']))
        items.append({'case_id': r['id'], 'input': r['input'],
            'analysis': {k: analysis[k] for k in ('analysis_sha256', 'controls', 'findings', 'facts', 'evidence')},
            'llm_draft': None,
            'review': {'reviewer': None, 'reviewed_on': None, 'control_labels': None,
                       'legal_reference_relevance': None, 'reasoning_correctness': None, 'notes': None}})
    return {'version': VERSION, 'purpose': 'Unlabelled synthetic expert review pack', 'synthetic': True,
        'expert_validated': False, 'registry_sha256': Corpus().registry_sha256,
        'sources': analyze(ReviewRequest.model_validate(cases['items'][0]['input']))['sources'],
        'items': items}
