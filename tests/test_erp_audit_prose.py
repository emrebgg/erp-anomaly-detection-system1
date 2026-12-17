"""Supplementary text audit of accepted LLM rationales (erp_audit.prose_audit)."""
import csv
import io
import json
import time
from decimal import Decimal

import pytest

from erp_audit import prose_audit, service
from erp_audit.prose_audit import audit
from erp_audit.synth import generate

DEV = 501
IDS = {'supplier_ids': {'TED-0036'}, 'buyer_ids': {'HASTANE-901'}}
OPEN = 'Hükmün bütün koşulları asıl belgelerle doğrulanırsa, '


def codes(output, known=()):
    return [w['code'] for w in audit(output, **IDS, known=known)]


def draft(summary, *explanations):
    return {'case_summary': summary, 'connections': [{'explanation': e, 'fact_ids': ['F1'], 'source_ids': ['S']}
                                                     for e in explanations], 'question_ids': ['Q1']}


@pytest.mark.parametrize('sentence', [
    'Bu işlemin mevzuata aykırı olduğu açıktır.',
    'Ödemenin kanuna aykırı olduğu görülmektedir.',
    'Bu durum kamu zararı oluşturmaktadır.',
    'Kabulden önce ödeme ile 5018 m.33 ihlal edilmiştir.',
    'İşlem açıkça usulsüzdür.',
    'Bölünmüş alım nedeniyle hükmün ihlali kesinleşmiştir.',
])
def test_definite_verdicts_missed_by_v3_are_flagged_even_after_the_mandatory_opener(sentence):
    assert codes(draft('Olgular kayıtlardan hesaplandı.', OPEN + sentence[0].lower() + sentence[1:])) == ['verdict']


@pytest.mark.parametrize('sentence', [
    'Belge yokluğu tek başına ihlal olarak değerlendirilemez.',
    'Mevzuata aykırı olup olmadığı asıl belgelerle doğrulanmalıdır.',
    'Bu durumun ihlal edildiği iddiası için bölünme amacı kanıtlanmalıdır.',
    'Kabul yoksa ödeme kamu zararı riskini doğurabilir.',
    '4734 m.5 uyarınca alımların kısımlara bölünmesi yasaktır.',
])
def test_hedged_or_quoted_rule_text_is_not_flagged(sentence):
    assert codes(draft('Olgular kayıtlardan hesaplandı.', OPEN + sentence)) == []


def test_unhedged_risk_term_without_certainty_marker():
    assert codes(draft('Kayıtta ihlal izi görülüyor.')) == ['unhedged']


def test_role_confusion_both_directions():
    assert codes(draft('Aynı alıcı (TED-0036) için üç alım yapıldı.')) == ['role']
    assert codes(draft('HASTANE-901 tedarikçisi faturayı kesti.')) == ['role']
    assert codes(draft('TED-0036 tedarikçisi HASTANE-901 idaresine fatura kesti.')) == []


def test_turkish_thousands_artifact_for_small_counts():
    # V3 normalises "20.000" to the decimal 20 and accepts it; a Turkish reader reads twenty thousand.
    assert codes(draft('Ödeme kabulden 20.000 gün önce yapıldı.'), known={Decimal('20')}) == ['number']
    assert codes(draft('Aralık 3.000 olarak hesaplandı.'), known={Decimal('3')}) == ['number']
    assert codes(draft('Fark 3.000 TRY olarak hesaplandı.'), known={Decimal('3000')}) == []
    assert codes(draft('Toplam 880.329,99 TRY ve limit 800.366 TRY.'), known={Decimal('800366')}) == []


def test_odd_input_never_raises():
    assert audit(None) == [] and audit({'connections': [None, {'explanation': 5}]}) == []


def test_retro_report_matches_committed_file():
    stored = json.loads(prose_audit.RETRO.read_text(encoding='utf-8'))
    again = prose_audit.retro()
    assert {k: again[k] for k in ('drafts_checked', 'drafts_flagged', 'by_code', 'rows')} == \
        {k: stored[k] for k in ('drafts_checked', 'drafts_flagged', 'by_code', 'rows')}
    assert stored['legal_validation'] is False and stored['semantic_validation'] is False
    assert all(r['matched_alert'] for r in stored['rows'])
    # 901/E00054 called the supplier "alıcı" (manual reading in docs/ERP_AUDIT_2026-12-16.md §6).
    assert any(r['stored_alert'] == 'E00054' and [w['code'] for w in r['warnings']] == ['role'] for r in stored['rows'])


def test_explain_attaches_warnings_and_csv_survives_a_stored_draft(monkeypatch):
    from procurement_rag import rationales_v3
    manager = service.Manager()
    run = manager.start(generate(DEV), {'kind': 'sample', 'seed': DEV})
    while run.snapshot()['state'] == 'running':
        time.sleep(0.1)
    alert = next(a for a in run.snapshot()['result']['alerts'] if a['type'] == 'split_purchase')
    buyer = run.ledger['invoices'][0]['buyer_id']
    output = draft(f"Aynı alıcı ({alert['supplier_id']}) için alım yapıldı.",
                   OPEN + 'bu işlemin mevzuata aykırı olduğu açıktır.')

    def fake(result, fid, client_factory, profile, corpus):
        return {'finding_id': fid, 'packet_sha256': 'p', 'request_sha256': 'r', 'generated_at': 'now',
                'status': 'llm_draft', 'failure_code': None, 'attempts': 1,
                'model_identity': {'model': 'test'}, 'reply_sha256': 'x', 'output': output, 'raw_reply': None}

    monkeypatch.setattr(rationales_v3, 'generate', fake)
    kept = service.explain(manager, run, alert, None)
    assert kept['output'] == output  # never rewritten or dropped
    assert [w['code'] for w in kept['text_audit']['warnings']] == ['role', 'verdict']
    assert buyer not in json.dumps(kept['text_audit'])
    compact = next(a for a in service.status(run)['alerts'] if a['id'] == alert['id'])
    assert compact['explanation'] == 'llm_draft' and compact['text_warnings'] == 2
    rows = list(csv.reader(io.StringIO(service.report_csv(run).lstrip('﻿')), delimiter=';'))
    row = next(r for r in rows[1:] if r[0] == alert['id'])
    cols = service.REPORT_COLUMNS
    assert row[cols.index('LLM gerekçesi')].startswith('Aynı alıcı') and row[cols.index('Ek metin denetimi')].startswith('role:')
    assert len(row) == len(service.REPORT_COLUMNS)


def test_printable_report_escapes_and_filters():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import threading
    from erp_audit import api
    app = FastAPI()
    api.register(app, threading.Lock(), None)
    client = TestClient(app)
    run = client.post('/api/erp-audit/runs/sample', json={'seed': 901}).json()
    for _ in range(200):
        run = client.get(f"/api/erp-audit/runs/{run['id']}").json()
        if run['state'] != 'running':
            break
        time.sleep(0.1)
    assert run['state'] == 'done' and len(run['ledger']['key']) == 64
    first, second = run['alerts'][0]['id'], run['alerts'][1]['id']
    page = client.post(f"/api/erp-audit/runs/{run['id']}/report.html",
                       json={'ids': [first], 'review': {first: 'false_alarm'}})
    assert page.status_code == 200 and page.headers['content-type'].startswith('text/html')
    assert "default-src 'none'" in page.headers['content-security-policy']
    text = page.text
    assert f"id='{first}'" in text and f"id='{second}'" not in text
    assert 'Yanlış alarm' in text and 'hukuki karar değildir' in text and '<script' not in text
    bad = client.post(f"/api/erp-audit/runs/{run['id']}/report.html", json={'review': {first: '<b>'}})
    assert bad.status_code == 422
    from erp_audit.report_html import _e
    assert _e('<script>&') == '&lt;script&gt;&amp;'


def cited(text, *source_ids, summary='İki kayıt incelenmeli.'):
    out = {'case_summary': summary, 'question_ids': ['Q1'],
           'connections': [{'explanation': OPEN + text, 'fact_ids': ['F1'], 'source_ids': list(source_ids)}]}
    return [(w['code'], w['field']) for w in audit(out, **IDS)]


@pytest.mark.parametrize('text, ids', [
    ('5018 sayılı Kanunun 33. maddesi ödeme öncesi kabulü düzenler, belgelerle doğrulanmalıdır.', ['TR-5018-71']),
    ('Vergi Usul Kanunu bağlam sağlar; durum belgelerle incelenmelidir.', ['TR-5018-33']),
    ('Kamu İhale Kanunu m.21 burada incelenmelidir.', ['TR-4734-5']),
    ('4735 sayılı Kanun kapsamında sözleşme incelenmelidir.', ['TR-DT-14']),
])
def test_citation_outside_the_connection_sources_is_flagged(text, ids):
    assert cited(text, *ids) == [('citation', 'connections[0]')]


@pytest.mark.parametrize('text, ids', [
    ('5018 sayılı Kanunun m.71 hükmü belgelerle incelenmelidir.', ['TR-5018-71']),
    ('213 sayılı Vergi Usul Kanunu 230. madde fatura unsurlarını düzenler.', ['TR-213-230']),
    ('4734 sayılı Kanunun 22/d bendi ve 14. madde yöntem seçimiyle ilgilidir.', ['TR-DT-14', 'TR-LIMIT-22D']),
    ('Alımın doğrudan temin yöntemiyle yapılıp yapılamayacağı incelenmelidir.', ['TR-4734-5']),
    ('m.99 gibi anılan hüküm bilinmeyen kaynak biçiminde denetlenmez.', ['S']),
])
def test_citation_matching_the_sources_is_not_flagged(text, ids):
    assert cited(text, *ids) == []


def test_case_summary_is_checked_against_all_connections():
    assert cited('Hüküm incelenmeli.', 'TR-5018-71', summary='5018 sayılı Kanunun 33. maddesi anılır.') == \
        [('citation', 'case_summary')]
    assert cited('Hüküm incelenmeli.', 'TR-5018-71', summary='5018 sayılı Kanunun 71. maddesi anılır.') == []
