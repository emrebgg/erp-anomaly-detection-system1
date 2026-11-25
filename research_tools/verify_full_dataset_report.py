"""Recompute full-source reference controls and verify an exported live report.

Requires the independently normalized research source. No saved predictions used.
This checks calculations/provenance, not expert anomaly or legal correctness.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from procurement.analysis import extract, RULES
from procurement_desktop import dataset_demo as demo, dataset_full as full
from research_tools.audit_dataset_demo import event_digest, validate_numbers

ROOT = Path(__file__).resolve().parents[1]


def verify(report_path):
    report = json.loads(report_path.read_text(encoding='utf-8'))
    assert report['scope'] == 'full_source'
    assert report['input_sha256'] == full.SOURCE_SHA256
    assert report['engine_sha256'] == full.engine_identity()
    assert report['analysis_hash_excludes'] == ['analysis_sha256', 'executed_at', 'duration_seconds', 'run_id']
    payload = {k: v for k, v in report.items() if k not in report['analysis_hash_excludes']}
    assert demo.digest(payload) == report['analysis_sha256']
    cases = pd.read_parquet(ROOT / 'data/bpi2019/normalized/cases.parquet')
    events = pd.read_parquet(ROOT / 'data/bpi2019/normalized/events.parquet')
    reference, _ = extract(cases, events)
    expected = reference.set_index('case_id')
    expected_candidates = set(expected.loc[expected.control_flag].index)
    reported_candidates = {r['case_id'] for r in report['rows'] if r['status'] == 'review_candidate'}
    assert reported_candidates == expected_candidates
    counts = {'cases': len(cases), 'events': len(events), 'purchase_documents': cases.purchase_document.nunique(),
              'candidates': int(expected.control_flag.sum()),
              'no_signal': int((expected.control_eligible & ~expected.control_flag).sum()),
              'excluded': int((~expected.control_eligible).sum()), 'findings': int(expected[list(RULES)].sum().sum())}
    assert report['counts'] == counts
    assert {c['id']: c['flagged'] for c in report['controls']} == {c: int(expected[c].sum()) for c in RULES}
    source_cases = {c['case_id']: c for c in report['cases']}
    assert len(source_cases) == len(report['cases']) == len(report['rows'])
    groups = {identity: group.sort_values('source_order').to_dict('records')
              for identity, group in events.loc[events.case_id.isin(source_cases)].groupby('case_id')}
    for row in report['rows']:
        identity = row['case_id']
        baseline = expected.loc[identity]
        assert {f['control'] for f in row['findings']} == {c for c in RULES if baseline[c]}
        assert (row['status'] != 'excluded') == bool(baseline.control_eligible)
        assert event_digest(source_cases[identity]['events']) == event_digest(groups[identity])
        validate_numbers(source_cases[identity], row)
    changed = deepcopy(source_cases['2000013508_00001'])
    before = demo.analyze_case(changed)
    clearing = next(e for e in changed['events'] if e['activity'] == demo.CI)
    receipt = next(e for e in changed['events'] if e['activity'] == demo.GR)
    clearing['timestamp'] = receipt['timestamp']
    after = demo.analyze_case(changed)
    assert any(f['control'] == 'clear_before_receipt' for f in before['findings'])
    assert not any(f['control'] == 'clear_before_receipt' for f in after['findings'])
    return {'passed': True, 'checked_at': datetime.now(timezone.utc).isoformat(), 'counts': counts,
            'all_candidate_ids_match': True, 'all_control_totals_match': True,
            'retained_cases_verified': len(source_cases), 'retained_events_verified': sum(len(c['events']) for c in source_cases.values()),
            'source_event_mismatches': 0, 'numeric_or_evidence_mismatches': 0,
            'input_sha256': report['input_sha256'], 'engine_sha256': report['engine_sha256'],
            'reference_engine_sha256': sha256((ROOT / 'procurement/analysis.py').read_bytes()).hexdigest(),
            'analysis_sha256': report['analysis_sha256'],
            'perturbation_challenge': {'case_id': changed['case_id'],
                'change': 'In-memory only: first clearing time set equal to first goods receipt time.',
                'target_control_before': True, 'target_control_after': False, 'source_changed': False},
            'expert_labels_or_legal_accuracy_measured': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('report', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
