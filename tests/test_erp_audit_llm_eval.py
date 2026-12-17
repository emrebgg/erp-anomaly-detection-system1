"""Local-LLM batch check on the direct-procurement alerts (main v4/v5 types), with a stand-in for Ollama.

The real V3 validator runs unchanged; only the model is replaced by a fixed, well-formed reply. This checks the
plumbing (packet, validator, text audit, report path), not the quality of any model.
"""
import json
import re

from erp_audit import llm_eval
from procurement_rag import rationales_v3

OPEN = rationales_v3.CONDITIONAL_PREFIX


class FakeOllama:
    def __init__(self, settings):
        self.settings = settings

    def verify_free(self):
        return {'provider': 'ollama', 'model': rationales_v3.MODEL, 'model_digest': 'a' * 64}

    def request(self, method, path, json=None, timeout=None):
        text = __import__('json').dumps(json, ensure_ascii=False)
        # Other alert types may carry other id shapes; a bad reply is then simply rejected by V3.
        fact = (re.search(r'\b(F\d+)\b', text) or [None, 'F1'])[1]
        question = (re.search(r'\b(Q\d+)\b', text) or [None, 'Q1'])[1]
        reply = {'case_summary': 'Doğrudan temin siparişinin onay ve fiyat araştırması belgeleri incelenmelidir.',
                 'connections': [{'explanation': OPEN + 'onay belgesi ve piyasa fiyat araştırması sırası asıl '
                                  'belgelerle incelenmelidir; kayıt tek başına hüküm kurmaz.',
                                  'fact_ids': [fact], 'source_ids': ['TR-DT-4']}],
                 'question_ids': [question]}
        return {'model': rationales_v3.MODEL, 'done': True, 'done_reason': 'stop',
                'message': {'content': __import__('json').dumps(reply, ensure_ascii=False)}}

    def close(self):
        pass


def test_direct_procurement_alerts_go_through_v3_and_the_text_checks(tmp_path, monkeypatch):
    monkeypatch.setattr(llm_eval, '_client', lambda: FakeOllama)
    out = tmp_path / 'r.json'
    llm_eval.main([931], 1, out)
    report = json.loads(out.read_text(encoding='utf-8'))
    rows = {r['group']: r for r in report['rows']}
    for group in ('missing_documents', 'research_before_approval'):
        assert rows[group]['status'] == 'llm_draft', rows[group]
        assert rows[group]['sources'] == ['TR-DT-4']
    assert report['legal_validation'] is False
