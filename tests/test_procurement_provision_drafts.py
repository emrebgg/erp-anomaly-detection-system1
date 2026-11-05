"""Observed prose regressions and one-provision attribution; not legal-accuracy scores."""
from copy import deepcopy
import json

import pytest
from payables_system2.protocol import digest
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_desktop.reasoning import reason
from procurement_desktop.app import create_app
from fastapi.testclient import TestClient
from procurement_reasoning import drafts
from tests.test_procurement_model_drafts import FakeClient, body, prose


def multiple():
    result = analyze(ReviewRequest.model_validate(body('public_signals')))
    result['legal_reasoning'] = reason(result)
    return result


def test_each_provision_has_its_own_packet_and_visible_draft():
    result = multiple()
    a, b = 'A2:TR-5018-33', 'A2:TR-5018-71'
    first, second = [drafts.packet(result, 'main', 'A2', arg) for arg in (a, b)]
    assert [arg['id'] for arg in first['arguments']] == [a]
    assert [arg['id'] for arg in second['arguments']] == [b]
    assert first['facts'] == second['facts'] and digest(first) != digest(second)
    for arg in (a, b):
        attempt = drafts.generate(result, 'main', 'A2', FakeClient, argument_id=arg)
        assert attempt['mode'] == 'llm_draft' and attempt['body']['argument_ids'] == [arg]
        result['model_rationales'] = drafts.append(result, attempt)
    assert len(drafts.latest_attempts(result['model_rationales'])) == 2
    prior = deepcopy(drafts.latest_attempts(result['model_rationales']))
    FakeClient.reply = '{}'
    try:
        result['model_rationales'] = drafts.append(result, drafts.generate(result, 'main', 'A2', FakeClient, argument_id=a))
    finally: FakeClient.reply = None
    assert drafts.latest_attempts(result['model_rationales']) == prior


@pytest.mark.parametrize('argument', ['other:law', 'A1:TR-213-230'])
def test_foreign_provision_is_not_sent_to_the_provider(argument):
    with pytest.raises(ValueError, match='draft_no_eligible_basis'):
        drafts.generate(multiple(), 'main', 'A2', FakeClient, argument_id=argument)


@pytest.mark.parametrize('source', ['TR-5018-33', 'TR-5018-71'])
def test_observed_advance_offset_reversal_is_rejected_but_uncertainty_can_express_it(source):
    packet = drafts.packet(multiple(), 'main', 'A2', 'A2:'+source)
    value = prose(packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX + 'avans ve mahsup gibi karşılıkların dışlanmadığı tespit edilirse bu durum fazla ödeme yönünden aykırılık şüphesi oluşturur.'
    with pytest.raises(ValueError, match='draft_condition_reversal'): drafts.validate_prose(value, packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX + 'avans ve mahsup gibi alternatifler dışlanırsa bildirilen farkın ilgili hükümdeki koşulla ilişkisi incelenebilir.'
    value['uncertainty'] = 'Avans ve mahsup kayıtları dışlanmadığı takdirde farkın nedeni değişebilir; asıl belgelerle birlikte başka borca dağıtım dayanağı araştırılmalıdır.'
    assert drafts.validate_prose(value, packet)


def test_observed_broken_article_reference_is_not_accepted():
    packet = drafts.packet(multiple(), 'main', 'A2', 'A2:TR-5018-71')
    value = prose(packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX + 'Madde ın ilgili hükümleri uyarınca aynı borç için yapılan ödemeler bakımından şüphe incelenebilir.'
    with pytest.raises(ValueError, match='draft_ambiguous_reference'): drafts.validate_prose(value, packet)


def test_observed_broken_m_abbreviation_is_not_a_valid_bound_reference():
    packet = drafts.packet(multiple(), 'main', 'A2', 'A2:TR-5018-71')
    value = prose(packet)
    value['case_summary'] = 'Ayrı banka ödemelerinin toplam tutarı, fatura karşılığını aşarak m. ılı/ilişik ölçütü kapsamında fazla ödeme ihtimalini göstermektedir.'
    with pytest.raises(ValueError, match='draft_ambiguous_reference'): drafts.validate_prose(value, packet)


def test_reference_label_uses_only_selected_source_while_raw_model_text_is_preserved():
    context = drafts.packet(multiple(), 'main', 'A2', 'A2:TR-5018-71')
    value = prose(context)
    raw = value['rule_application']
    rendered = drafts.render_reference(raw, context)
    assert drafts.REFERENCE_TOKEN in raw and drafts.REFERENCE_TOKEN not in rendered
    assert context['arguments'][0]['law']+' · '+context['arguments'][0]['article'] in rendered
    assert value['rule_application'] == raw


@pytest.mark.parametrize('mutation', ['missing', 'twice', 'wrong_field'])
def test_model_cannot_create_an_unbound_or_duplicated_source_label(mutation):
    context = drafts.packet(multiple(), 'main', 'A2')
    value = prose(context)
    if mutation == 'missing': value['rule_application'] = value['rule_application'].replace(drafts.REFERENCE_TOKEN, 'verilen hüküm')
    elif mutation == 'twice': value['rule_application'] += ' '+drafts.REFERENCE_TOKEN
    else: value['uncertainty'] += ' '+drafts.REFERENCE_TOKEN
    with pytest.raises(ValueError, match='draft_reference_token'): drafts.validate_prose(value, context)


def test_unprovided_law_name_is_not_written_in_free_prose():
    context = drafts.packet(multiple(), 'main', 'A2')
    value = prose(context)
    value['uncertainty'] += ' Hayali Alım Kanunu bu sonucu değiştirmektedir.'
    with pytest.raises(ValueError, match='draft_unbound_reference'): drafts.validate_prose(value, context)


def test_materials_word_is_not_mistaken_for_a_broken_article_reference():
    result = analyze(ReviewRequest.model_validate(body('medical_22f_review')))
    result['legal_reasoning'] = reason(result)
    context = drafts.packet(result, 'main', 'A1')
    value = prose(context)
    value['case_summary'] = 'Üst veri kaydında verilen maddeler, ürünün teknik niteliğinin asıl belgelerle karşılaştırılmasını gerektirir.'
    assert drafts.validate_prose(value, context)


def test_identity_context_only_explanation_has_a_bound_non_verdict_reference():
    context = drafts.packet(multiple(), 'main', 'A1')
    value = prose(context)
    value['rule_application'] = drafts.CONTEXT_PREFIX+'belgenin kimliğinin asıl nüshayla karşılaştırılması inceleme için açıklayıcı olabilir.'
    assert drafts.validate_prose(value, context)


def test_notifying_a_bidder_is_not_mistaken_for_an_unprovided_regulation_name():
    from procurement_tender.core import assemble
    from procurement_tender.examples import example
    result = multiple()
    result['tender_review'] = assemble(example(), result['analysis_sha256'])
    entry = next(e for e in result['tender_review']['entries'] if e['state'] == 'conditional_concern')
    context = drafts.packet(result, 'tender', entry['finding_id'])
    value = prose(context)
    value['uncertainty'] = 'Tebliğin yapıldığı saat ve teslim bilgisi farklı olabilir; asıl tebliğ belgeleri ve alternatif açıklamalar birlikte incelenmelidir.'
    assert drafts.validate_prose(value, context)


def test_failed_draft_report_does_not_attribute_application_conditions_to_the_model():
    from procurement_reasoning.draft_report import fragments
    result = multiple()
    FakeClient.reply = '{}'
    try:
        result['model_rationales'] = drafts.append(result, drafts.generate(result, 'main', 'A2', FakeClient))
    finally: FakeClient.reply = None
    text = ''.join(fragments(result))
    assert 'Model taslağı kabul edilmedi' in text and 'Bu dayanağın koşulları' in text
    assert 'Açıklama metnini yerel model yazdı' not in text
    assert 'Bu metni yerel model yazdı' not in text


def test_observed_medical_category_verdict_is_not_a_proved_scope_decision():
    result = analyze(ReviewRequest.model_validate(body('medical_22f_review')))
    result['legal_reasoning'] = reason(result)
    packet = drafts.packet(result, 'main', 'A1')
    value = prose(packet)
    value['case_summary'] = 'Bildirilen ürünün tıbbi cihaz olarak sınıflandırılması, hükümde belirtilen tıbbi ürünler listesiyle örtüşmemektedir.'
    with pytest.raises(ValueError, match='draft_category_verdict'): drafts.validate_prose(value, packet)


def test_argument_identity_cannot_be_cleared_even_after_rehashing():
    result = multiple()
    bundle = drafts.append(result, drafts.generate(result, 'main', 'A2', FakeClient))
    bundle['attempts'][0]['argument_id'] = None
    bundle['bundle_sha256'] = digest({k:v for k,v in bundle.items() if k != 'bundle_sha256'})
    with pytest.raises(ValueError): drafts.validate_bundle(bundle, result)


def test_api_requires_the_displayed_provision_and_rejects_foreign_basis_before_call(tmp_path, monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client', FakeClient)
    FakeClient.calls = []
    with TestClient(create_app(folder=tmp_path)) as client:
        before = client.post('/api/procurement-legal/review', json=body('public_signals')).json()
        request = {'session_id':before['review_session_id'], 'expected_analysis_sha256':before['analysis_sha256'],
                   'section':'main', 'finding_id':'A2'}
        assert client.post('/api/operator/model-rationales', json=request).status_code == 422
        assert client.post('/api/operator/model-rationales', json={**request,'argument_id':'A1:TR-213-230'}).status_code == 422
        assert FakeClient.calls == []
