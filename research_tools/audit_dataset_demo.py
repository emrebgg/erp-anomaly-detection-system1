"""Verify the real-data demonstration against every original BPI trace.

This is a completion audit, not a precision/recall or legal-validity evaluation.
Uses original XES + normalized source records, never stored anomaly predictions.
Run: python -m research_tools.audit_dataset_demo --output <report.json>
"""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import pandas as pd

from procurement.analysis import extract, RULES
from procurement_desktop import dataset_demo as demo

ROOT = Path(__file__).resolve().parents[1]


def utc(value):
    value = datetime.fromisoformat(value) if isinstance(value, str) else value
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')


def event_digest(events):
    h = sha256()
    for event in events:
        values = [event['event_id'], event['activity'], utc(event['timestamp']), event['resource'], event['source_order']]
        h.update(json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode())
        h.update(b'\n')
    return h.hexdigest()


def validate_numbers(case, row):
    by_id = {e['event_id']: e for e in case['events']}
    counts = Counter(e['activity'] for e in case['events'])
    temporal = {'clear_before_receipt', 'clear_before_invoice', 'invoice_before_receipt'}
    for finding in row['findings']:
        assert finding['evidence_ids'] and set(finding['evidence_ids']) <= by_id.keys()
        facts = [f['value'] for f in finding['facts']]
        if finding['control'] in temporal:
            a, b = [by_id[i] for i in finding['evidence_ids']]
            gap = (datetime.fromisoformat(b['timestamp']) - datetime.fromisoformat(a['timestamp'])).total_seconds() / 86400
            seconds = gap * 86400
            assert gap > 0 and facts == [a['timestamp'], b['timestamp'], round(gap, 4) if gap >= 1 else round(seconds, 6)]
            assert a['timestamp'] in finding['explanation'] and b['timestamp'] in finding['explanation']
            assert (f'{gap:.2f} gün' if gap >= 1 else f'{seconds:.3f} saniye') in finding['observation']
        elif finding['control'] == 'consignment_invoice':
            assert facts == [counts[demo.IR], counts[demo.CI]]
        else:
            missing = demo.GR if finding['control'] == 'clear_without_receipt' else demo.IR
            assert counts[missing] == 0
            assert facts == [counts[demo.CI], 0, len(case['events'])]
            assert set(finding['evidence_ids']) == by_id.keys()


def audit(root=ROOT):
    started = time.perf_counter()
    engine_sha256 = sha256(Path(demo.__file__).read_bytes()).hexdigest()
    reference_sha256 = sha256((root / 'procurement/analysis.py').read_bytes()).hexdigest()
    raw = root / 'data/bpi2019/raw/BPI_Challenge_2019.xes'
    sample = demo.load_sample()
    with raw.open('rb') as stream:
        source_sha256 = file_digest(stream, 'sha256').hexdigest()
    assert source_sha256 == sample['provenance']['source_sha256']
    source_cases = pd.read_parquet(root / 'data/bpi2019/normalized/cases.parquet')
    source_events = pd.read_parquet(root / 'data/bpi2019/normalized/events.parquet')
    # Recompute the established vectorized controls, with no saved audit/results.
    reference, _ = extract(source_cases, source_events)
    expected = reference.set_index('case_id')
    print('Reference controls recomputed; hashing normalized source events.', flush=True)
    hashes = {}
    positions = {}
    for event in source_events.itertuples(index=False):
        if event.case_id not in hashes:
            hashes[event.case_id] = sha256()
            positions[event.case_id] = 0
        assert event.source_order == positions[event.case_id]
        positions[event.case_id] += 1
        values = [event.event_id, event.activity, utc(event.timestamp), event.resource, event.source_order]
        hashes[event.case_id].update(json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode())
        hashes[event.case_id].update(b'\n')
    hashes = {identity: h.hexdigest() for identity, h in hashes.items()}
    del source_events
    print('Reference controls recomputed; checking every original XES trace.', flush=True)
    bundled = {c['case_id']: c for c in sample['cases']}
    matched_sample = set()
    seen = set()
    status_counts, control_counts = Counter(), Counter()
    case_count = event_count = finding_count = 0
    context = ET.iterparse(raw, events=('start', 'end'))
    _, document = next(context)
    for action, element in context:
        if action != 'end' or element.tag.rsplit('}', 1)[-1] != 'trace':
            continue
        values = {c.attrib.get('key'): c.attrib.get('value') for c in element if 'key' in c.attrib}
        identity = values['concept:name']
        assert identity not in seen
        seen.add(identity)
        case = {'case_id': identity, 'item_category': values.get('Item Category', 'UNKNOWN'),
                'goods_receipt_required': values.get('Goods Receipt') == 'true', 'events': []}
        for index, event in enumerate(c for c in element if c.tag.rsplit('}', 1)[-1] == 'event'):
            v = {c.attrib.get('key'): c.attrib.get('value') for c in event}
            case['events'].append({'event_id': f'{identity}:{index}', 'activity': v.get('concept:name', 'UNKNOWN'),
                'timestamp': v['time:timestamp'], 'resource': v.get('org:resource', 'NONE'), 'source_order': index})
        # All original events, identities, times, activities and resources must
        # match the normalized data used by the independent vectorized engine.
        assert event_digest(case['events']) == hashes[identity], identity
        baseline = expected.loc[identity]
        assert case['item_category'] == baseline.item_category
        assert case['goods_receipt_required'] == bool(baseline.goods_receipt_required)
        assert values.get('Purchasing Document', 'UNKNOWN') == baseline.purchase_document
        actual = demo.analyze_case(case)
        found = {f['control'] for f in actual['findings']}
        assert found == {code for code in RULES if baseline[code]}, identity
        assert (actual['status'] != 'excluded') == bool(baseline.control_eligible), identity
        validate_numbers(case, actual)
        if identity in bundled:
            b = bundled[identity]
            assert b['events'] == case['events'], identity
            assert all(case[k] == b[k] for k in ('case_id', 'item_category', 'goods_receipt_required'))
            assert all(b.get(k) == values.get(field, 'UNKNOWN') for field, k in {
                'Purchasing Document': 'purchase_document', 'Item': 'item', 'Item Type': 'item_type',
                'Company': 'company', 'Vendor': 'vendor', 'Name': 'vendor_name', 'Source': 'source_system',
                'Spend area text': 'spend_area', 'Sub spend area text': 'sub_spend_area',
                'Spend classification text': 'spend_classification', 'Document Type': 'document_type'}.items())
            assert b['gr_based_invoice'] == (values.get('GR-Based Inv. Verif.') == 'true')
            matched_sample.add(identity)
        case_count += 1
        event_count += len(case['events'])
        finding_count += len(actual['findings'])
        status_counts[actual['status']] += 1
        control_counts.update(found)
        element.clear()
        document.clear()
        if case_count % 50000 == 0:
            print(f'Checked {case_count} original traces / {event_count} events.', flush=True)
    assert seen == set(expected.index)
    assert case_count == sample['provenance']['source_cases'] == 251734
    assert event_count == sample['provenance']['source_events'] == 1595923
    assert matched_sample == bundled.keys()

    # Repair one temporal difference in memory, then recompute. This challenges
    # prewritten answers without altering any bundled or original source record.
    example = deepcopy(bundled['2000013508_00001'])
    before = demo.analyze_case(example)
    clearing = next(e for e in example['events'] if e['activity'] == demo.CI)
    receipt = next(e for e in example['events'] if e['activity'] == demo.GR)
    clearing['timestamp'] = receipt['timestamp']
    after = demo.analyze_case(example)
    assert any(f['control'] == 'clear_before_receipt' for f in before['findings'])
    assert not any(f['control'] == 'clear_before_receipt' for f in after['findings'])
    assert sha256(Path(demo.__file__).read_bytes()).hexdigest() == engine_sha256, 'Engine changed during audit'
    assert sha256((root / 'procurement/analysis.py').read_bytes()).hexdigest() == reference_sha256
    return {'schema_version': 1, 'checked_at': datetime.now(timezone.utc).isoformat(), 'passed': True,
        'source_sha256': source_sha256, 'sample_sha256': demo.SAMPLE_SHA256,
        'engine_sha256': engine_sha256, 'reference_engine_sha256': reference_sha256,
        'checked_original_cases': case_count, 'checked_original_events': event_count,
        'sample_exact_cases': len(matched_sample), 'sample_exact_events': sum(len(c['events']) for c in bundled.values()),
        'full_source_status_counts': dict(status_counts), 'full_source_control_counts': {c: control_counts[c] for c in RULES},
        'full_source_findings': finding_count, 'control_mismatches': 0, 'normalized_event_mismatches': 0,
        'numeric_or_evidence_mismatches': 0, 'sample_source_mismatches': 0,
        'perturbation_challenge': {'kind': 'synthetic_in_memory_change_to_real_trace',
            'case_id': example['case_id'], 'change': 'Set first clearing time equal to first receipt time.',
            'target_control_before': True, 'target_control_after': False, 'source_files_changed': False},
        'elapsed_seconds': round(time.perf_counter() - started, 3),
        'limitations': ['This verifies process calculations and provenance, not fraud or legal accuracy.',
            'Full-source checks ran in this research audit. The portable UI analyzes the explicitly identified 87-case sample.',
            'The independent implementation shares process definitions; agreement is not independent expert labeling.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
