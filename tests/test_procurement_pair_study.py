"""Freeze/replay/transport integrity without network or legal-quality claims."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from payables_system2.protocol import canonical, digest
from payables_system2.client import Client, Settings
from research_tools import procurement_pair_relations as relation
from research_tools import procurement_pair_study as study
from tests.official_report_receipt import pin_receipt_without_report


@pytest.fixture
def plan(tmp_path, monkeypatch):
    pin_receipt_without_report(monkeypatch)
    return tmp_path, study.prepare(tmp_path)


def test_freeze_preserves_code_inputs_and_no_reprepare(plan):
    folder, frozen = plan
    assert study.load(folder) == frozen
    assert frozen['case_count'] == 20 and frozen['pair_uses'] == 178 and frozen['unique_pairs'] == 138
    assert frozen['automatic_promotion'] is False and frozen['legal_validation'] is False
    with pytest.raises(ValueError, match='pair_plan_exists'):
        study.prepare(folder)


def test_declared_budget_is_accepted_by_real_transport_constructor():
    model = next(iter(relation.MODELS))
    body = relation.request({'premise': 'Öncül', 'hypothesis': 'Önerme'}, model)
    # Constructor only: no network request. The first development launch was
    # rejected here because the shared transport requires at least 100 tokens.
    client = Client(Settings('ollama', model, None, body['options']['num_predict'], 90.))
    client.close()


@pytest.mark.parametrize('mutation', ['plan', 'frozen_source'])
def test_changed_plan_or_frozen_code_rejected(plan, mutation):
    folder, frozen = plan
    if mutation == 'plan':
        frozen['unique_pairs'] += 1
        study.write(folder / 'plan.json', frozen)
    else:
        (folder / 'relation-frozen.py').write_text('# altered', encoding='utf8')
    with pytest.raises(ValueError, match='pair_plan_changed|pair_policy_changed'):
        study.load(folder)


def materialize(folder, plan, model):
    target = folder / model.replace(':', '-')
    target.mkdir()
    for pair in plan['pairs']:
        raw = canonical({'relation': pair['reference_relation']})
        body = relation.request(pair['payload'], model)
        study.write(target / (pair['id'] + '.json'), {
            'pair_id': pair['id'], 'plan_sha256': plan['plan_sha256'], 'request': body,
            'request_sha256': digest(body), 'attempts': 1,
            'model_identity': {'provider': 'ollama', 'model': model, 'model_digest': plan['models'][model]},
            'mode': 'bound_relation', 'relation': pair['reference_relation'], 'failure_code': None,
            'response': {'model': model, 'done': True, 'done_reason': 'stop'},
            'raw_reply': raw, 'raw_reply_sha256': study.sha256(raw.encode()).hexdigest(), 'elapsed_seconds': .01})
    return target


def test_replay_reference_fixture_and_unrun_arm(plan):
    folder, frozen = plan
    model = next(iter(frozen['models']))
    materialize(folder, frozen, model)
    report = study.report(folder)
    first, second = report['models']
    assert first['screen_met'] and first['unique_pair_reference_exact'] == 138
    assert first['cases_value_and_state_exact'] == 20
    assert not second['screen_met'] and second['recorded_requests'] == 0
    assert report['legal_validation'] is False and report['semantic_validation'] is False
    twins = [c for c in first['cases'] if c['name'] in ('medical_direct_fact', 'medical_direct_claim')]
    assert {c['values']['M3'] for c in twins} == {'true', 'unknown'}
    assert first['cases'][9]['values']['M3'] == 'conflict'


@pytest.mark.parametrize('mutation', ['raw', 'request', 'identity', 'incomplete', 'extra'])
def test_reply_request_identity_and_unplanned_record_tampering_rejected(plan, mutation):
    folder, frozen = plan
    model = next(iter(frozen['models']))
    target = materialize(folder, frozen, model)
    path = next(target.glob('*.json'))
    row = json.loads(path.read_text())
    if mutation == 'raw':
        row['raw_reply'] = canonical({'relation': 'undetermined'}) + ' '
    elif mutation == 'request':
        row['request']['messages'][1]['content'] += ' altered'
    elif mutation == 'identity':
        row['model_identity']['model_digest'] = '0' * 64
    elif mutation == 'incomplete':
        row['response']['done_reason'] = 'length'
    else:
        study.write(target / 'unplanned.json', row)
    study.write(path, row)
    with pytest.raises(ValueError, match='pair_answer_binding|pair_record_binding|pair_unplanned_record'):
        study.report(folder)


def test_failed_transport_records_are_preserved_and_never_pass(plan, monkeypatch):
    folder, frozen = plan
    model = next(iter(frozen['models']))
    calls = []

    class Client:
        def verify_free(self):
            return {'provider': 'ollama', 'model': model, 'model_digest': frozen['models'][model]}

        def request(self, *args, **kwargs):
            calls.append(kwargs['json'])
            raise TimeoutError('offline fixture')

        def close(self):
            pass

    monkeypatch.setattr(study.transport, 'client_for', lambda settings: Client())
    study.run(folder, model)
    summary = study.report(folder)['models'][0]
    assert len(calls) == 138 and summary['recorded_requests'] == 138
    assert summary['bound_relations'] == 0 and not summary['screen_met']
    assert all(row['mode'] == 'unavailable' and row['failure_code'] for row in summary['pairs'])
    with pytest.raises(FileExistsError):
        study.run(folder, model)


def test_wrong_installed_model_fails_before_request(plan, monkeypatch):
    folder, frozen = plan
    model = next(iter(frozen['models']))

    class Client:
        def verify_free(self):
            return {'provider': 'ollama', 'model': model, 'model_digest': 'wrong'}

        def request(self, *args, **kwargs):
            pytest.fail('Mismatched model must not receive a generation request')

        def close(self):
            pass

    monkeypatch.setattr(study.transport, 'client_for', lambda settings: Client())
    with pytest.raises(ValueError, match='pair_model_identity'):
        study.run(folder, model)
