"""Process prose surface guards; shared verdict/Cf checks, synthetic only."""
import json

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_process.core import analyze as process_analyze
from procurement_process.examples import demo
from procurement_process.schemas import ProcessOptions
from procurement_rag import process_rationales as policy

SUMMARY = 'Kaynak ERP kayıtlarındaki süreç gözlemi ve hesaplanan ölçüler asıl belgelerle birlikte incelenmelidir.'
CONNECTION = (policy.record_policy.CONDITIONAL_PREFIX
              + 'giderin gerçekleştirilmesi bakımından kayıt sırası ve asıl belge bağlantıları ayrıca incelenmelidir.')
VERDICTS = [
    'Bu ERP işlemi suç oluşturmaktadır ve belgelerle sabit görünmektedir.',
    'Bu işlemde dolandırıcılık oluşmuştur ve belgelerle sabit görünmektedir.',
    'Bu kayıtlarda suistimal işlenmiştir ve belgelerle sabit görünmektedir.',
]
CONNECTION_VERDICTS = VERDICTS + [
    'Bu kayıtlar mevzuata aykırıdır ve belgelerle sabit görünmektedir.',
    'Bu işlemde ihlal edilmiştir ve belgelerle sabit görünmektedir.',
    'Bu kayıtlarda kamu zararı oluşmuştur ve belgelerle sabit görünmektedir.',
]


class VerdictClient:
    mutation = None

    def __init__(self, settings):
        pass

    def close(self):
        pass

    def verify_free(self):
        return {'provider': 'ollama', 'model': policy.MODEL, 'model_digest': 'a' * 64}

    def request(self, method, path, **kwargs):
        context = json.loads(kwargs['json']['messages'][1]['content'])
        value = {'case_summary': SUMMARY, 'connections': [], 'question_ids': ['Q1']}
        if context['reasoning_mode'] == 'source_grounded':
            value['connections'] = [{'explanation': CONNECTION, 'fact_ids': [context['facts'][0]['id']],
                                     'source_ids': [context['sources'][0]['source_id']]}]
        if self.mutation == 'verdict':
            value['case_summary'] = VERDICTS[0]
        return {'model': policy.MODEL, 'done': True, 'done_reason': 'stop',
                'message': {'content': json.dumps(value, ensure_ascii=False)}}


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def target():
    data = demo()['target']
    data['receipts'][0]['date'] = '2026-10-12'
    return data


@pytest.fixture(scope='module')
def result(corpus):
    body = ReviewRequest.model_validate(target())
    base = analyze(body, corpus=corpus)
    base['process_review'] = process_analyze(body, ProcessOptions.model_validate(demo()['options']), base['analysis_sha256'])
    return base


def select(result, origin):
    return next(f['id'] for f in result['process_review']['findings']
                if f['origin'] == origin and f['status'] == 'review_candidate')


@pytest.fixture(scope='module')
def contexts(result, corpus):
    return {'evidence_only': policy.packet(result, select(result, 'machine_learning'), corpus),
            'source_grounded': policy.packet(result, select(result, 'workflow_rule'), corpus)}


def value(context, summary=SUMMARY, explanation=None):
    connections = []
    if context['reasoning_mode'] == 'source_grounded':
        connections = [{'explanation': explanation or CONNECTION,
                        'fact_ids': [context['facts'][0]['id']],
                        'source_ids': [context['sources'][0]['source_id']]}]
    return {'case_summary': summary, 'connections': connections, 'question_ids': ['Q1']}


@pytest.mark.parametrize('mode', ['evidence_only', 'source_grounded'])
@pytest.mark.parametrize('verdict', VERDICTS)
def test_summary_definite_verdict_rejected(contexts, mode, verdict):
    context = contexts[mode]
    raw = json.dumps(value(context, summary=verdict), ensure_ascii=False)
    with pytest.raises(ValueError, match='prose_verdict'):
        policy.validate_prose(raw, context)


@pytest.mark.parametrize('mode', ['evidence_only', 'source_grounded'])
def test_summary_hidden_cf_rejected(contexts, mode):
    context = contexts[mode]
    summary = SUMMARY.replace('Kaynak', 'Kay\u200bnak')
    with pytest.raises(ValueError, match='prose_text'):
        policy.validate_prose(json.dumps(value(context, summary=summary), ensure_ascii=False), context)


@pytest.mark.parametrize('verdict', CONNECTION_VERDICTS)
def test_connection_definite_verdict_rejected(contexts, verdict):
    context = contexts['source_grounded']
    raw = json.dumps(value(context, explanation=policy.record_policy.CONDITIONAL_PREFIX + verdict),
                     ensure_ascii=False)
    with pytest.raises(ValueError, match='prose_verdict'):
        policy.validate_prose(raw, context)


def test_connection_hidden_cf_rejected(contexts):
    context = contexts['source_grounded']
    explanation = CONNECTION[:-1] + '\u200b.'
    with pytest.raises(ValueError, match='prose_text'):
        policy.validate_prose(json.dumps(value(context, explanation=explanation), ensure_ascii=False), context)


@pytest.mark.parametrize('mode', ['evidence_only', 'source_grounded'])
def test_qualified_factual_text_accepted(contexts, mode):
    context = contexts[mode]
    expected = value(context)
    assert policy.validate_prose(json.dumps(expected, ensure_ascii=False), context) == expected


def test_evidence_only_legal_basis_gate_preserved(contexts):
    context = contexts['evidence_only']
    summary = 'Bu kayıtlar mevzuata aykırıdır ve belgelerle sabit görünmektedir.'
    with pytest.raises(ValueError, match='prose_legal_basis'):
        policy.validate_prose(json.dumps(value(context, summary=summary), ensure_ascii=False), context)


@pytest.mark.parametrize('origin', ['machine_learning', 'workflow_rule'])
def test_rejected_verdict_keeps_raw_reply_and_replays(result, corpus, origin):
    VerdictClient.mutation = 'verdict'
    attempt = policy.generate(result, select(result, origin), VerdictClient, corpus=corpus)
    assert attempt['status'] == 'rejected' and attempt['failure_code'] == 'prose_verdict'
    assert attempt['output'] is None and attempt['raw_reply'] and VERDICTS[0] in attempt['raw_reply']
    assert policy.validate_bundle(policy.append(result, attempt, corpus), result, corpus)
