"""A broadly retrievable provision is not a basis for every finding."""
from copy import deepcopy

import pytest

from payables_system2.protocol import digest
from procurement_desktop.dataset_library.explanations import legal_packet
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag import policy, rationales_v2, rationales_v3
from tests.test_procurement_rag_rationales import FakeClient


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def review(name, corpus):
    value = next(e['payload'] for e in examples()['items'] if e['id'] == name)
    return analyze(ReviewRequest.model_validate(value), corpus=corpus)


@pytest.mark.parametrize('name,control,expected', [
    ('approval_sequence', 'approval_research_sequence', {'TR-DT-4'}),
    ('medical_22f_review', 'medical_22f_basis', {'TR-4734-22F'}),
    ('committee_signals', 'goods_committee_formation', {'TR-GOODS-COMMITTEE-6'}),
    ('committee_signals', 'goods_committee_attendance', {'TR-GOODS-COMMITTEE-7B'}),
    ('line_signals', 'line_acceptance', {'TR-GOODS-ACCEPTANCE'}),
])
def test_only_finding_bound_sources_enter_model_context(corpus, name, control, expected):
    result = review(name, corpus)
    finding = next(f for f in result['findings'] if f['control'] == control)
    context = rationales_v3.packet(result, finding['id'], corpus)
    assert {s['source_id'] for s in context['sources']} == expected
    assert context['abstention_reason'] is None
    assert context['source_gate_rejections']
    assert not expected & {s['source_id'] for s in context['source_gate_rejections']}
    bindings = {ref['source_id']: ref['connection'] for ref in finding['legal_references']}
    assert all(s['finding_connection'] == bindings[s['source_id']] for s in context['sources'])
    assert set(context['allowed_source_ids']) <= set(bindings)
    import json
    supplied = json.loads(rationales_v3.request_body(context)['messages'][1]['content'])
    assert 'retrievals' not in supplied and 'source_gate_rejections' not in supplied
    assert {s['source_id'] for s in supplied['sources']} == expected


def test_unrelated_source_cannot_be_cited_or_rehashed_into_a_bundle(corpus):
    result = review('approval_sequence', corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'approval_research_sequence')
    FakeClient.calls = []
    FakeClient.mutation = None
    attempt = rationales_v3.generate(result, finding['id'], FakeClient, corpus=corpus)
    assert attempt['status'] == 'llm_draft'
    prose = deepcopy(attempt['output'])
    prose['connections'][0]['source_ids'] = ['TR-LIMIT-22D']
    from payables_system2.protocol import canonical
    with pytest.raises(ValueError, match='prose_citations'):
        rationales_v3.validate_prose(canonical(prose), attempt['packet'])
    bundle = rationales_v3.append(result, attempt, corpus)
    assert policy.validate_bundle(bundle, result, corpus) == bundle
    changed = deepcopy(bundle)
    context = changed['attempts'][0]['packet']
    context['allowed_source_ids'].append('TR-LIMIT-22D')
    changed['attempts'][0]['packet_sha256'] = digest(context)
    changed['bundle_sha256'] = digest({k: v for k, v in changed.items() if k != 'bundle_sha256'})
    with pytest.raises(ValueError, match='rag_packet'):
        policy.validate_bundle(changed, result, corpus)


def test_unrelated_matches_alone_abstain_without_a_model_call(corpus, monkeypatch):
    result = review('approval_sequence', corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'approval_research_sequence')
    retrieve = rationales_v3.retrieve

    def only_unrelated(request, source):
        value = deepcopy(retrieve(request, source))
        value['matches'] = [s for s in value['matches'] if s['source_id'] != 'TR-DT-4']
        value['retrieval_sha256'] = digest({k: v for k, v in value.items() if k != 'retrieval_sha256'})
        return value

    monkeypatch.setattr(rationales_v3, 'retrieve', only_unrelated)

    def never(settings):
        raise AssertionError('No model call without a finding-bound provision')

    attempt = rationales_v3.generate(result, finding['id'], never, corpus=corpus)
    assert attempt['status'] == 'abstained'
    assert attempt['failure_code'] == 'no_verified_retrieval'
    assert attempt['attempts'] == 0
    assert attempt['packet']['sources'] == []
    assert attempt['packet']['source_gate_rejections']


def test_dataset_library_uses_the_same_finding_gate(corpus):
    result = review('approval_sequence', corpus)
    law = legal_packet({'id': 'synthetic-approval', 'module': 'procurement'}, result)
    assert {s['source_id'] for s in law['matches']} == {'TR-DT-4'}


def test_old_v2_policy_is_preserved(corpus):
    result = review('approval_sequence', corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'approval_research_sequence')
    assert policy.for_version() is rationales_v3
    assert policy.for_version(rationales_v2.VERSION) is rationales_v2
    assert rationales_v2.policy_hash() == '51000c4d28ed39b84f089ed8b53196a3d2e27db5b60710eb98adb41bcc984982'
    assert 'TR-LIMIT-22D' in {s['source_id'] for s in rationales_v2.packet(result, finding['id'], corpus)['sources']}
