from copy import deepcopy
from datetime import date
from pathlib import Path
import pytest

from payables_system2.protocol import digest
from procurement_budget.examples import example
from procurement_budget.runtime import review, validate_review
from procurement_budget.sources import verify
from procurement_reasoning.core import default_selection


@pytest.fixture(scope='module')
def source(): return verify()


def many():
    body = example(); body['provider'] = 'ollama'
    body['scopes'][0]['appropriations'][0]['amount'] = '50000000'
    base = deepcopy(body['scopes'][0]['spending'][0])
    body['scopes'][0]['spending'] = [{**base, 'id': str(i), 'transaction_key': 'key-'+str(i),
                                    'spending_date': date(2026, 10, i).isoformat()} for i in range(1, 22)]
    return body


def selected(batch, timeout):
    return {'mode': 'llm_selection', 'attempts': 1, 'selection': default_selection(batch),
            'telemetry': {'model_digest': 'a'*64, 'input_tokens': 1, 'output_tokens': 1, 'transport': 'bounded_named_indices_v2'}}


def test_realistic_multiple_findings_have_bounded_complete_model_coverage(source):
    value = review(many(), 'a'*64, source, request_one=selected)
    assert value['mode'] == 'llm_selection' and value['attempts'] > 1
    assert value['generation']['eligible_findings'] == value['generation']['model_findings']
    assert all(e['selection_origin'] == 'llm' for e in value['entries'] if e['state'] == 'conditional_concern')
    assert validate_review(value, 'a'*64, source=source) == value


def test_one_failed_group_preserves_successes_and_all_source_facts(source):
    calls = []
    def choose(batch, timeout):
        calls.append(batch)
        return {'mode': 'fallback', 'attempts': 1, 'failure_code': 'HTTP_500'} if len(calls) == 2 else selected(batch, timeout)
    value = review(many(), 'a'*64, source, request_one=choose)
    assert value['mode'] == 'llm_partial'
    assert value['generation']['model_findings'] > 0 and value['generation']['template_findings'] > 0
    assert all(e['selection']['fact_ids'] == [f['id'] for f in e['facts']] for e in value['entries'] if e['selection'])
    assert validate_review(value, 'a'*64, source=source) == value


@pytest.mark.parametrize('mutation', ['fact', 'source', 'context', 'model_count', 'origin', 'fallback_choice'])
def test_rehashing_changed_facts_sources_and_generation_does_not_make_them_valid(source, mutation):
    value = review(many(), 'a'*64, source, request_one=lambda b,t: {'mode': 'fallback', 'attempts': 1, 'failure_code': 'HTTP_500'})
    bad = deepcopy(value)
    if mutation == 'fact': bad['entries'][0]['facts'][0]['value'] = 'forged'
    elif mutation == 'source': bad['entries'][0]['arguments'][0]['source_excerpts'][0]['text'] = 'forged'
    elif mutation == 'context': bad['input']['context']['scope_reference'] = 'forged'
    elif mutation == 'model_count': bad['generation']['model_findings'] = 999
    elif mutation == 'origin': bad['entries'][0]['selection_origin'] = 'llm'
    else: bad['entries'][0]['selection']['argument_ids'] = []
    bad['review_sha256'] = digest({k:v for k,v in bad.items() if k!='review_sha256'})
    with pytest.raises(ValueError): validate_review(bad, 'a'*64, value['input']['context'], source=source)


def test_unavailable_provider_is_only_attempted_once(source):
    calls = []
    def unavailable(batch, timeout):
        calls.append(batch); return {'mode': 'fallback', 'attempts': 0, 'failure_code': 'model_not_installed'}
    value = review(many(), 'a'*64, source, request_one=unavailable)
    assert value['mode'] == 'fallback' and value['attempts'] == 0 and len(calls) == 1
    assert all(r['status'] == 'skipped' for r in value['generation']['batches'][1:])


def test_digest_changes_preserve_prior_model_groups_only(source):
    calls = []
    def changed(batch, timeout):
        result = selected(batch, timeout); calls.append(batch)
        if len(calls) > 1: result['telemetry']['model_digest'] = 'b'*64
        return result
    value = review(many(), 'a'*64, source, request_one=changed)
    assert value['mode'] == 'llm_partial' and len(calls) == 2
    assert value['generation']['batches'][1]['failure_code'] == 'model_changed'
    validate_review(value, 'a'*64, source=source)


def test_unknown_legal_scope_never_calls_a_model(source):
    body = example(); body['provider'] = 'ollama'; body['context']['procurement_scope'] = 'unknown'
    def forbidden(*args): raise AssertionError('Ineligible facts must not reach a model')
    value = review(body, 'a'*64, source, request_one=forbidden)
    assert value['mode'] == 'no_eligible_basis' and value['attempts'] == 0
    validate_review(value, 'a'*64, source=source)


def test_time_budget_leaves_all_remaining_facts_available(source):
    moments = iter([0, 0, 181]+[181]*1000)
    value = review(many(), 'a'*64, source, request_one=selected, clock=lambda: next(moments))
    assert value['mode'] == 'llm_partial' and value['attempts'] == 1
    assert any(b['failure_code'] == 'time_limit' for b in value['generation']['batches'])
    assert value['generation']['eligible_findings'] == value['generation']['model_findings']+value['generation']['template_findings']
