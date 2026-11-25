"""Reject observed definite-verdict forms while retaining qualified review prose."""
import json

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag import rationales_v3


@pytest.fixture(scope='module')
def context():
    corpus = Corpus()
    body = next(e['payload'] for e in examples()['items'] if e['id'] == 'approval_sequence')
    result = analyze(ReviewRequest.model_validate(body), corpus=corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'approval_research_sequence')
    return rationales_v3.packet(result, finding['id'], corpus)


def prose(context):
    return {'case_summary': 'Piyasa araştırması kaydı, onay kaydından daha eski bir tarih taşımaktadır.',
            'connections': [{'explanation': rationales_v3.CONDITIONAL_PREFIX + 'kayıtlı tarihler ve belge bağlantıları asıl onay ve fiyat araştırması belgeleriyle incelenmelidir.',
                             'fact_ids': [context['facts'][0]['id']], 'source_ids': ['TR-DT-4']}],
            'question_ids': ['Q1']}


@pytest.mark.parametrize('field', ['case_summary', 'connection'])
@pytest.mark.parametrize('verdict', [
    'Bu işlemde ihlal söz konusudur.',
    'Bu işlemde mevzuat ihlali vardır.',
    'Bu işlemde kamu zararı vardır.',
    'Bu işlemde kamu zararı doğmuştur.',
    'Bu işlem suç oluşturmaktadır.',
    'Bu işlemde dolandırıcılık kanıtlanmıştır.',
    'Bu işlem mevzuata aykırı bulunmuştur.',
    'Bu işlemde ihlal tespit edilmiştir.',
])
def test_definite_verdict_is_rejected_in_each_generated_prose_field(context, field, verdict):
    value = prose(context)
    if field == 'case_summary':
        value[field] = verdict + ' Kaynak belgeler dosyada gösterilmiştir.'
    else:
        value['connections'][0]['explanation'] = rationales_v3.CONDITIONAL_PREFIX + verdict
    with pytest.raises(ValueError, match='prose_verdict'):
        rationales_v3.validate_prose(json.dumps(value, ensure_ascii=False), context)


@pytest.mark.parametrize('qualified', [
    'Bu gözlem tek başına ihlalin gerçekleştiğini kanıtlamaz.',
    'Kamu zararı değerlendirmesinde kusur ve nedensellik ayrıca incelenmelidir.',
    'Hukuki uygunluk veya ihlal konusunda kesin sonuç çıkarılamaz.',
])
def test_qualified_review_and_uncertainty_are_preserved(context, qualified):
    value = prose(context)
    value['case_summary'] = qualified
    assert rationales_v3.validate_prose(json.dumps(value, ensure_ascii=False), context) == value


def test_hidden_formatting_cannot_split_a_verdict_keyword(context):
    value = prose(context)
    value['case_summary'] = 'Bu işlemde ihlal edil\u200bmiştir; kesin bir sonuç oluşmuştur.'
    with pytest.raises(ValueError, match='prose_text'):
        rationales_v3.validate_prose(json.dumps(value, ensure_ascii=False), context)
