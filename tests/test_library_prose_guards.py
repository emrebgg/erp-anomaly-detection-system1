"""Finding/source binding alone cannot admit a definite legal verdict."""
import json

import pytest

from procurement_desktop.dataset_library import explanations


@pytest.mark.parametrize('field', ['reasoning', 'legal_context', 'missing_information'])
@pytest.mark.parametrize('bad_text,code', [
    ('Bu işlemde ihlal söz konusudur; kamu zararı vardır.', 'model_definite_legal_verdict'),
    ('Bu işlemde ihlal edil\u200bmiştir; kesin bir sonuç oluşmuştur.', 'model_invalid_prose'),
])
def test_unsupported_prose_is_retained_as_failed_raw_response(field, bad_text, code):
    case = {'id': 'synthetic-prose-check'}
    row = {'findings': [{'id': 'F1', 'title': 'Kaynak incelemesi', 'status': 'review_candidate', 'evidence_ids': ['E1']}]}
    draft = {'finding_id': 'F1', 'evidence_ids': ['E1'], 'source_ids': [],
             'reasoning': 'Kaynak kayıtlar asıl belgelerle incelenmelidir.',
             'legal_context': 'Bu bulgu için hukuki dayanak kurulamadı.',
             'missing_information': 'Asıl işlem belgeleri ayrıca incelenmelidir.'}
    draft[field] = bad_text

    class Fake:
        def __init__(self, *args): pass
        def verify_free(self): return {'model_digest': 'test-only'}
        def close(self): pass
        def request(self, *args, **kwargs):
            return {'done': True, 'model': explanations.MODEL, 'message': {'content': json.dumps({'drafts': [draft]})}}

    receipt = explanations.generate(case, row, 'a' * 64, Fake)
    assert receipt['state'] == 'failed'
    assert receipt['failure_code'] == code
    assert json.loads(receipt['response']['message']['content'])['drafts'][0] == draft
    assert receipt['semantic_validation'] is False and receipt['legal_validation'] is False


def test_visible_paragraph_breaks_do_not_invalidate_qualified_library_draft():
    case = {'id': 'synthetic-prose-check'}
    row = {'findings': [{'id': 'F1', 'title': 'Kaynak incelemesi', 'status': 'review_candidate', 'evidence_ids': ['E1']}]}
    draft = {'finding_id': 'F1', 'evidence_ids': ['E1'], 'source_ids': [],
             'reasoning': 'Kaynak kayıtlar asıl belgelerle incelenmelidir.\nTek gözlem hukuki sonuca yetmez.',
             'legal_context': 'Bu bulgu için hukuki dayanak kurulamadı.',
             'missing_information': 'Asıl işlem belgeleri ayrıca incelenmelidir.'}

    class Fake:
        def __init__(self, *args): pass
        def verify_free(self): return {'model_digest': 'test-only'}
        def close(self): pass
        def request(self, *args, **kwargs):
            return {'done': True, 'model': explanations.MODEL, 'message': {'content': json.dumps({'drafts': [draft]})}}

    assert explanations.generate(case, row, 'a' * 64, Fake)['state'] == 'accepted'
