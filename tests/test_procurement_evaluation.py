from pathlib import Path
import json
import pytest

from procurement_legal import evaluation
from procurement_legal.engine import analyze
from procurement_legal.explanation import payload_for
from procurement_legal.schemas import ReviewRequest


def test_fixed_scenarios_have_separate_control_and_legal_policy_results():
    report = evaluation.verified_report()
    assert report['cases'] == 67 and report['suite_parts'] == {'historical_v3': 44, 'v4_additions': 23}
    assert report['operational_controls']['passed'] == report['operational_controls']['checks'] == 136
    assert report['legal_reference_policy']['passed'] == report['legal_reference_policy']['checks'] == 18
    assert report['llm_reasoning'] == {'measured': False, 'expert_review_required': True, 'legal_accuracy': None}
    assert report['real_precision'] is report['real_recall'] is None
    assert report['expert_validated'] is report['independent_holdout'] is report['ml_model_metrics_modified'] is False


def test_changed_report_is_rejected_and_old_code_is_explicitly_archived(tmp_path, monkeypatch):
    path = tmp_path/'report.json'
    path.write_bytes(evaluation.REPORT.read_bytes()+b' ')
    with pytest.raises(ValueError, match='hash_mismatch'): evaluation.verified_report(path)
    monkeypatch.setattr(evaluation, 'fingerprint', lambda: 'changed')
    report = evaluation.verified_report()
    assert report['archived'] is True and report['current_compatible'] is False
    assert report['current_code_sha256'] == 'changed'
    monkeypatch.setattr('procurement_desktop.history.ARCHIVE', tmp_path / 'missing.zip')
    with pytest.raises(ValueError, match='historical_archive'): evaluation.verified_report()


def test_changed_expected_answers_not_silently_adopted(tmp_path, monkeypatch):
    for name in ('inputs.json', 'answers.json'):
        (tmp_path/name).write_bytes((evaluation.CASES/name).read_bytes())
    p = tmp_path/'answers.json'; p.write_bytes(p.read_bytes()+b' ')
    monkeypatch.setattr(evaluation, 'CASES', tmp_path)
    with pytest.raises(ValueError, match='artifact_hash_mismatch'): evaluation.read_set()


def test_answers_and_case_names_are_outside_llm_boundary():
    cases, _ = evaluation.read_set()
    item = cases['items'][0]
    result = analyze(ReviewRequest.model_validate(item['input']))
    raw = json.dumps(payload_for(result))
    assert item['id'] not in raw
    assert all(k not in raw for k in ('expected', 'expert_validated', 'control_checks', 'answers_sha256'))


def test_expert_export_contains_blank_annotations_without_answer_key():
    packet = evaluation.expert_packet()
    assert packet['synthetic'] is True and packet['expert_validated'] is False
    assert len(packet['items']) == 67
    assert all(all(v is None for v in r['review'].values()) for r in packet['items'])
    assert 'expected' not in json.dumps(packet)


def test_v4_additions_have_separate_pins_and_cannot_silently_change(tmp_path, monkeypatch):
    for name in ('inputs.json', 'answers.json', 'inputs_v4_additions.json', 'answers_v4_additions.json'):
        (tmp_path/name).write_bytes((evaluation.CASES/name).read_bytes())
    p = tmp_path/'answers_v4_additions.json'; p.write_bytes(p.read_bytes()+b' ')
    monkeypatch.setattr(evaluation, 'CASES', tmp_path)
    with pytest.raises(ValueError, match='artifact_hash_mismatch'): evaluation.read_set()
