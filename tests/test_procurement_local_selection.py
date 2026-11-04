import json
from copy import deepcopy
import pytest
from procurement_desktop.reasoning import compact, expand, reason, review_tender, review_contract
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning import core as legal


@pytest.fixture(scope='module')
def result():
    data = next(e['payload'] for e in examples()['items'] if e['id'] == 'approval_sequence')
    return analyze(ReviewRequest.model_validate(data), corpus=Corpus())


class Good:
    calls = []
    def __init__(self, settings): pass
    def verify_free(self): return {'model_digest': 'a' * 64}
    def close(self): pass
    def request(self, *args, **kwargs):
        payload = json.loads(kwargs['json']['messages'][1]['content'])
        self.calls.append(payload)
        rows = {str(e['case']): {'arguments': [a['n'] for a in e['arguments']],
                                'questions': [1], 'counterpoints': [1]} for e in payload['cases']}
        return {'done': True, 'message': {'content': json.dumps({'selections': rows})}}


def test_compact_selection_keeps_all_fact_ids_and_original_legal_validator(result):
    payload = legal.packet(legal.floor(result))
    assert compact(payload)['legal_verdict_allowed'] is False
    selected = expand(json.dumps({'selections': {'1': {'arguments': [1], 'questions': [1], 'counterpoints': [1]}}}), payload)
    assert selected['selections'][0]['fact_ids'] == [f['id'] for f in payload['entries'][0]['facts']]
    assert selected['selections'][0]['argument_ids'] == [payload['entries'][0]['arguments'][0]['id']]
    dossier = reason(result, 'ollama', Good)
    assert dossier['mode'] == 'llm_selection' and dossier['attempts'] == 1
    assert legal.validate_dossier(dossier, result) == dossier
    assert dossier['telemetry']['transport'] == 'bounded_named_indices_v2'


@pytest.mark.parametrize('bad', ['missing_row', 'extra_row', 'extra_field', 'bool_stance', 'bool_argument', 'float_argument', 'foreign_argument', 'foreign_question', 'duplicate_question', 'missing_question', 'missing_counterpoint', 'wrong_role'])
def test_invalid_indices_or_legal_promotion_cannot_pass(result, bad):
    payload = legal.packet(legal.floor(result))
    raw = {'selections': {'1': {'arguments': [1], 'questions': [1], 'counterpoints': [1]}}}
    row = raw['selections']['1']
    if bad == 'missing_row': raw['selections'] = {}
    elif bad == 'extra_row': raw['selections']['2'] = deepcopy(row)
    elif bad == 'extra_field': raw['verdict'] = 'guilty'
    elif bad == 'bool_stance': row['stance'] = True
    elif bad == 'bool_argument': row['arguments'] = [True]
    elif bad == 'float_argument': row['arguments'] = [1.0]
    elif bad == 'foreign_argument': row['arguments'] = [99]
    elif bad == 'foreign_question': row['questions'] = [99]
    elif bad == 'duplicate_question': row['questions'] = [1, 1]
    elif bad == 'missing_question': row['questions'] = []
    elif bad == 'missing_counterpoint': row['counterpoints'] = []
    else: row['stance'] = 'context_only'
    with pytest.raises(ValueError): expand(json.dumps(raw), payload)


def test_unverified_source_only_case_never_calls_local_model():
    class MustNotCall:
        def __init__(self, settings): raise AssertionError('No eligible legal source')
    data = next(e['payload'] for e in examples()['items'] if e['id'] == 'consistent')
    data = deepcopy(data); data['payments'][0]['amount'] = '13000.00'
    data['context']['audit_date'] = '2026-11-04'
    for table in ('orders', 'invoices', 'payments', 'receipts'):
        for row in data.get(table, []): row['date'] = '2026-11-04'
    base = analyze(ReviewRequest.model_validate(data))
    dossier = reason(base, 'ollama', MustNotCall)
    assert dossier['mode'] == 'no_eligible_basis' and dossier['attempts'] == 0


@pytest.mark.parametrize('module', ['tender', 'contract'])
def test_module_specific_review_uses_same_bounded_transport(module):
    if module == 'tender':
        from procurement_tender.examples import example
        from procurement_tender.schemas import TenderRequest
        from procurement_tender.sources import verify
        from procurement_tender.core import validate_review
        value = review_tender(TenderRequest.model_validate(example()), 'a' * 64, verify(), Good)
    else:
        from procurement_contract.examples import example
        from procurement_contract.schemas import ContractRequest
        from procurement_contract.sources import verify
        from procurement_contract.core import validate_review
        value = review_contract(ContractRequest.model_validate(example()), 'a' * 64, verify(), Good)
    # Explicitly select the optional model in a second run.
    data = example(); data['provider'] = 'ollama'
    value = (review_tender(TenderRequest.model_validate(data), 'a' * 64, verify(), Good) if module == 'tender'
             else review_contract(ContractRequest.model_validate(data), 'a' * 64, verify(), Good))
    assert value['mode'] == 'llm_selection' and value['legal_validation'] is False
    validate_review(value, 'a' * 64)


def test_bad_model_output_falls_back_without_changing_evidence(result):
    class Bad(Good):
        def request(self, *args, **kwargs): return {'done': True, 'message': {'content': '{"selections":{"1":{"arguments":[99],"questions":[1],"counterpoints":[1]}}}'}}
    value = reason(result, 'ollama', Bad)
    assert value['mode'] == 'fallback' and value['attempts'] == 1
    legal.validate_dossier(value, result)
    assert value['entries'][0]['facts'] == legal.floor(result)[0]['facts']


def test_context_role_cannot_be_promoted_and_empty_basis_abstains(result):
    payload = legal.packet(legal.floor(result))
    payload['entries'][0]['arguments'][0]['state'] = 'context_only'
    raw = {'selections': {'1': {'arguments': [1], 'questions': [1], 'counterpoints': [1]}}}
    assert expand(json.dumps(raw), payload)['selections'][0]['stance'] == 'context_only'
    raw['selections']['1']['arguments'] = []
    assert expand(json.dumps(raw), payload)['selections'][0]['stance'] == 'abstain'


def test_duplicate_case_keys_and_old_ambiguous_arrays_rejected(result):
    payload = legal.packet(legal.floor(result))
    for raw in ('{"selections":{"1":{},"1":{}}}', '{"p":[[[1],[1,1],[1],2]]}'):
        with pytest.raises(ValueError): expand(raw, payload)
