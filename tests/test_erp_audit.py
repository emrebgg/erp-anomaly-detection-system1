"""Ledger audit: generator, matcher, engine confirmation, legal gating, API and locked-test reproduction."""
import json
from pathlib import Path
import time
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from erp_audit import benchmark, service
from erp_audit.detect import Matcher, confirm, scan, score, units
from erp_audit.duplicates import FEATURES, damerau, norm, pair_labels, pair_matrix
from erp_audit.synth import generate
from erp_audit.legal_supplement import SupplementedCorpus
from procurement_legal.corpus import CorpusError
from procurement_legal.schemas import Context, Invoice, Order, Payment, Receipt
from procurement_rag.rationales_v3 import packet

DEV = 501  # neither a training nor a locked-test ledger


@pytest.fixture(scope='module')
def corpus():
    return SupplementedCorpus()


@pytest.fixture(scope='module')
def matcher():
    return Matcher()


@pytest.fixture(scope='module')
def matcher_v1():
    """Published v1-v5 results predate the matcher v2 gate; they are reproduced with it off."""
    m = Matcher()
    m.gate = False
    m.cross_year = False
    return m


@pytest.fixture(scope='module')
def ledger():
    return generate(DEV)


@pytest.fixture(scope='module')
def run(ledger, matcher, corpus):
    return scan(ledger, matcher, corpus)


def test_generator_is_deterministic_and_schema_valid(ledger):
    assert generate(DEV) == ledger
    Context.model_validate(ledger['context'])
    for table, model in (('orders', Order), ('invoices', Invoice), ('receipts', Receipt), ('payments', Payment)):
        assert ledger[table]
        for row in ledger[table]:
            model.model_validate(row)
    assert all(ledger['labels'][k] for k in ledger['labels'])


def test_normalisation_and_distance():
    assert norm('abc-2025 0O01') == norm('ABC20250001')
    assert damerau('12345', '12435') == 1
    assert damerau('ABC', 'ABD') == 1


def test_every_true_pair_reaches_the_matcher(ledger):
    pairs, matrix = pair_matrix(ledger)
    assert matrix.shape[1] == len(FEATURES)
    labels, truth = pair_labels(ledger, pairs)
    assert labels.sum() == len(truth)


def test_matcher_state_was_chosen_without_test_ledgers(matcher):
    state = matcher.state
    assert state['test_seeds_used'] is False
    assert set(state['train_seeds']).isdisjoint(benchmark.TEST)
    assert DEV not in state['train_seeds'] and DEV not in benchmark.TEST
    assert 0 < state['threshold'] < 1


def test_scan_alerts_are_engine_confirmed_and_legally_gated(run, ledger):
    assert run['alerts']
    for alert in run['alerts']:
        assert alert['engine']['status'] == 'confirmed'
        assert alert['engine']['legal_ready'], alert
    per = score(ledger, run['alerts'])
    assert per['duplicate_invoice']['tp'] > 0 and per['overpayment']['tp'] > 0


def test_split_below_limit_is_not_an_alert(run):
    held = [u for u in run['unconfirmed'] if u['type'] == 'split_purchase']
    assert held and all(u['engine']['status'] == 'below_threshold' for u in held)
    assert all(not (u['engine'].get('threshold_pattern') or {}).get('combined_above') for u in held)


def test_near_duplicate_finding_builds_a_v3_packet(run, ledger, corpus):
    alert = next(a for a in run['alerts'] if a['method'] == 'near_duplicate_model')
    verdict, result, fid = confirm(ledger, alert, corpus)
    finding = next(f for f in result['findings'] if f['id'] == fid)
    assert finding['legal_verdict'] == 'not_determined' and finding['model']['probability'] >= 0.5
    assert result['derived_from_analysis_sha256'] != result['analysis_sha256']
    context = packet(result, fid, corpus)
    assert context['abstention_reason'] is None
    assert [s['source_id'] for s in context['sources']] == ['TR-213-230']


def test_foreign_ledger_gets_no_turkish_law(run, ledger, corpus):
    foreign = deepcopy(ledger)
    foreign['context'] = {**ledger['context'], 'country': 'foreign'}
    alert = next(a for a in run['alerts'] if a['type'] == 'overpayment')
    verdict, result, fid = confirm(foreign, alert, corpus)
    assert verdict['status'] == 'confirmed' and verdict['legal_ready'] is False
    assert packet(result, fid, corpus)['abstention_reason'] is not None


def test_unlabelled_scoring_and_units(ledger):
    assert sum(len(v) for v in units({'labels': {}}).values()) == 0
    assert all(v['tp'] == 0 for v in score(ledger, []).values())


def test_upload_validation():
    with pytest.raises(service.LedgerError):
        service.parse_ledger(b'[]')
    with pytest.raises(service.LedgerError):
        service.parse_ledger(json.dumps({'context': {'audit_date': '2026-01-31'}, 'orders': [], 'invoices': []}).encode())
    small = generate(DEV)
    small['invoices'] = small['invoices'][:5] + small['invoices'][:1]
    with pytest.raises(service.LedgerError, match='benzersiz'):
        service.parse_ledger(json.dumps(small).encode())
    late = generate(DEV)
    late['payments'][0]['date'] = '2026-06-01'
    with pytest.raises(service.LedgerError, match='denetim tarihinden'):
        service.parse_ledger(json.dumps(late).encode())
    with pytest.raises(service.LedgerError, match='Tanınmayan'):
        service.parse_ledger(json.dumps({**generate(DEV), 'extra': 1}).encode())


def _same_on_published_types(again, report):
    """Later versions add types; the published types must still come out identical."""
    keys = list(report['per_type'])
    assert {k: again['per_type'][k] for k in keys} == report['per_type']
    total = {m: sum(again['per_type'][k][m] for k in keys) for m in ('tp', 'fp', 'fn')}
    assert total == {m: report['overall'][m] for m in total}
    for key in ('duplicate_exact_rule_only', 'split_engine_heuristic_only'):
        if key in report:
            assert again[key] == report[key]


def _blob_sha(commit, path):
    import hashlib
    import subprocess
    try:
        blob = subprocess.run(['git', 'show', f'{commit}:{path}'], cwd=Path(__file__).resolve().parents[1],
                              capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f'git history with {commit[:7]} not available')
    return hashlib.sha256(blob).hexdigest()


def test_locked_test_reproduces_the_published_v3(matcher_v1):
    matcher = matcher_v1
    report = json.loads((benchmark.REPORT / 'locked_test_v3.json').read_text(encoding='utf-8'))
    first = json.loads((benchmark.REPORT / 'locked_test_first_run.json').read_text(encoding='utf-8'))
    assert report['post_test_change']['first_run_overall'] == first['overall']
    _same_on_published_types(benchmark.evaluate(benchmark.TEST, matcher), report)
    assert report['matcher']['model_sha256'] == matcher.state['model_sha256']


def test_api_sample_run_detail_and_explain_without_model(tmp_path):
    from procurement_desktop.app import create_app
    from payables_system2.client import ProviderError

    app = create_app(tmp_path)

    class Offline:
        def __init__(self, settings):
            raise ProviderError('offline')

    app.state.erp_audit  # registered
    client = TestClient(app)
    assert client.post('/api/erp-audit/runs/sample', json={'seed': 1}).status_code == 422
    rid = client.post('/api/erp-audit/runs/sample', json={'seed': 901}).json()['id']
    for _ in range(200):
        body = client.get(f'/api/erp-audit/runs/{rid}').json()
        if body['state'] != 'running':
            break
        time.sleep(0.1)
    assert body['state'] == 'done', body.get('error')
    assert body['score']['overall']['precision'] >= 0.95 and body['alerts']
    aid = body['alerts'][0]['id']
    detail = client.get(f'/api/erp-audit/runs/{rid}/alerts/{aid}').json()
    assert detail['legal']['sources'] and detail['legal_validation'] is False
    assert all(s['resolutions'][0]['status'] == 'verified' for s in detail['legal']['sources'])
    assert client.get(f'/api/erp-audit/runs/{rid}/alerts/X').status_code == 404
    assert client.get('/api/erp-audit/runs/nope').status_code == 404
    assert client.get('/api/erp-audit/benchmark').json()['overall']['tp'] > 0
    # Offline model: the attempt is recorded as unavailable, never as a draft.
    import erp_audit.api as erp_api  # noqa: F401
    from erp_audit import service as svc
    manager = app.state.erp_audit
    run = manager.get(rid)
    alert = svc.find_alert(run, aid)
    attempt = svc.explain(manager, run, alert, Offline)
    assert attempt['status'] == 'provider_unavailable' and attempt['output'] is None
    assert client.get(f'/api/erp-audit/runs/{rid}/alerts/{aid}').json()['explanation']['status'] == 'provider_unavailable'
    # An accepted draft that calls the supplier "the buyer" is kept but carries a text warning.
    from erp_audit import rationale
    original = rationale.generate
    supplier = alert['supplier_id']

    def fake(result, fid, client_factory, *, corpus, prompt):
        assert prompt == rationale.DEFAULT_PROMPT
        return {'finding_id': fid, 'packet_sha256': 'p', 'request_sha256': 'r', 'generated_at': 'now',
                'status': 'llm_draft', 'failure_code': None, 'attempts': 1, 'model_identity': None,
                'reply_sha256': 'x', 'raw_reply': None,
                'output': {'case_summary': f'Aynı alıcı ({supplier}) iki kayıt.', 'connections': [], 'question_ids': []}}
    rationale.generate = fake
    try:
        drafted = svc.explain(manager, run, alert, Offline)
    finally:
        rationale.generate = original
    assert drafted['prompt'] == rationale.DEFAULT_PROMPT
    assert drafted['status'] == 'llm_draft' and [w['code'] for w in drafted['lint']] == ['supplier_called_buyer']
    listed = next(a for a in client.get(f'/api/erp-audit/runs/{rid}').json()['alerts'] if a['id'] == aid)
    assert listed['lint'] == 1
    csv_text = client.get(f'/api/erp-audit/runs/{rid}/report.csv').content.decode('utf-8-sig')
    row = next(line for line in csv_text.splitlines() if line.startswith(aid))
    assert 'kayıtlarda tedarikçi' in row, row[-300:]
    bad = client.post('/api/erp-audit/runs/upload', files={'file': ('d.json', b'{"x": 1}', 'application/json')})
    assert bad.status_code == 422


def test_review_regressions_missing_order_and_large_framework_order(ledger, matcher, corpus):
    broken = deepcopy(ledger)
    pair = broken['labels']['duplicate_pairs'][0]
    ids = {pair['first'], pair['second']}
    for row in broken['invoices']:
        if row['id'] in ids:
            row['order_id'] = 'ORD-MISSING'
    run = scan(broken, matcher, corpus)  # must not raise
    assert run['alerts']
    big = deepcopy(ledger)
    order = next(o for o in big['orders'] if o['need_id'].startswith('HIZ'))
    big['receipts'] += [{'id': f'RX{n}', 'order_id': order['id'], 'date': '2025-01-03', 'accepted': True} for n in range(250)]
    inv = next(i for i in big['invoices'] if i['order_id'] == order['id'])
    extra = {'id': 'PX', 'invoice_id': inv['id'], 'date': '2025-12-20', 'amount': inv['amount'], 'currency': 'TRY',
             'bank_reference': 'BX', 'status': 'completed', 'kind': 'settlement'}
    big['payments'].append(extra)
    found = [a for a in scan(big, matcher, corpus)['alerts'] if a['type'] == 'overpayment' and a['unit'] == inv['id']]
    assert found, 'overpayment on a framework order with 250+ receipts must still be confirmed'


def test_review_regressions_pair_limit(monkeypatch, ledger):
    from erp_audit import duplicates
    monkeypatch.setattr(duplicates, 'MAX_PAIRS', 10)
    with pytest.raises(duplicates.PairLimit):
        duplicates.candidate_pairs(ledger)


def test_review_regressions_upload_cross_checks_and_labels():
    base = generate(DEV)
    bad = deepcopy(base)
    bad['invoices'][0]['supplier_id'] = 'TED-9999'
    with pytest.raises(service.LedgerError, match='tutarsız'):
        service.parse_ledger(json.dumps(bad).encode())
    bad = deepcopy(base)
    bad['labels']['split_orders'] = [{'orders': 'O001'}]
    with pytest.raises(service.LedgerError, match='labels'):
        service.parse_ledger(json.dumps(bad).encode())
    bad = deepcopy(base)
    bad['labels']['limit_orders'] = [{'order': 'NO_SUCH_ID'}]
    with pytest.raises(service.LedgerError, match='labels'):
        service.parse_ledger(json.dumps(bad).encode())
    assert service.parse_ledger(json.dumps(base).encode())['labels'] == base['labels']


def test_review_regressions_busy_and_not_ready():
    manager = service.Manager()
    run = service.Run(generate(DEV), {'kind': 'sample', 'seed': DEV})
    manager.runs[run.id] = run  # a scan still running
    with pytest.raises(service.Busy):
        manager.start(generate(DEV), {'kind': 'sample', 'seed': DEV})
    with pytest.raises(service.NotReady):
        service.find_alert(run, 'E00001')


def test_report_csv_lists_alerts_and_neutralises_formulas():
    import csv
    import io
    assert service._cell('=HYPERLINK("x")') == '\'=HYPERLINK("x")'
    assert service._cell('-5') == "'-5" and service._cell('TED-1') == 'TED-1'
    manager = service.Manager()
    run = manager.start(generate(DEV), {'kind': 'sample', 'seed': DEV})
    while run.snapshot()['state'] == 'running':
        time.sleep(0.1)
    rows = list(csv.reader(io.StringIO(service.report_csv(run).lstrip('﻿')), delimiter=';'))
    assert rows[0] == service.REPORT_COLUMNS
    assert len(rows) - 1 == len(run.snapshot()['result']['alerts'])
    assert {r[6] for r in rows[1:]} == {'Kural motoru', 'Model adayı'}
    assert all(r[13] == 'Belirlenmedi (inceleme adayı)' for r in rows[1:])


def test_supplement_adds_2024_limit_without_touching_corpus_v7(tmp_path):
    import shutil
    from erp_audit import legal_supplement
    from procurement_legal.corpus import Corpus as PlainCorpus
    plain, sup = PlainCorpus(), SupplementedCorpus()
    assert plain.limit('2025-01-15', 'metropolitan')['status'] == 'no_version_at_date'
    jan = sup.limit('2025-01-15', 'metropolitan')
    assert (jan['status'], jan['amount'], jan['supplement']) == ('verified', '622756.00', True)
    assert sup.limit('2025-01-15', 'other')['amount'] == '207453.00'
    assert sup.limit('2025-03-01', 'metropolitan')['amount'] == '800366.00'
    assert sup.limit('2024-01-15', 'metropolitan')['status'] == 'no_version_at_date'
    assert sup.resolve('TR-LIMIT-22D', '2025-01-15')['status'] == 'verified'
    assert sup.base_registry_sha256 == plain.registry_sha256 != sup.registry_sha256
    # A changed supplement byte is refused, never silently used.
    shutil.copytree(legal_supplement.SUPPLEMENT_DIR, tmp_path / 's')
    manifest = tmp_path / 's' / 'supplement.json'
    manifest.write_bytes(manifest.read_bytes().replace(b'622756.00', b'722756.00'))
    with pytest.raises(CorpusError):
        SupplementedCorpus(supplement_dir=tmp_path / 's')


def test_generator_labels_follow_dated_limit():
    from erp_audit.synth import LIMIT_22D_2024, limit_on
    from datetime import date as day
    assert limit_on(day(2025, 1, 31)) == LIMIT_22D_2024 and limit_on(day(2025, 2, 1)) == 800366
    ledger = generate(DEV)
    labelled = {o for g in ledger['labels']['split_orders'] for o in g['orders']} | {g['order'] for g in ledger['labels']['limit_orders']}
    for o in ledger['orders']:
        if o['method'] == 'direct_22d' and o['id'] not in labelled:
            assert float(o['amount']) <= limit_on(day.fromisoformat(o['date']))


def test_fresh_blind_run_matches_preregistration_and_reproduces(matcher_v1):
    matcher = matcher_v1
    report = json.loads((benchmark.REPORT / 'fresh_blind_test.json').read_text(encoding='utf-8'))
    protocol = (benchmark.REPORT / 'fresh_blind_protocol.md').read_text(encoding='utf-8')
    assert report['seeds'] == list(benchmark.FRESH) and report['frozen_commit']
    for name in ('synth.py', 'duplicates.py', 'detect.py'):
        # The run used exactly the pre-registered code, as committed at the frozen commit.
        assert report['code_sha256'][name] in protocol
        assert report['code_sha256'][name] == _blob_sha(report['frozen_commit'], f'erp_audit/{name}')
    assert report['matcher']['model_sha256'] in protocol
    # Today's code (which may add types) still gives the same result on the published types.
    _same_on_published_types(benchmark.evaluate(benchmark.FRESH, matcher), report)


def test_prose_lint_flags_roles_unhedged_claims_and_unknown_records():
    from erp_audit.prose_lint import lint
    suppliers, buyers = {'TED-0036'}, {'HASTANE-901'}

    def codes(text, records=None):
        return [w['code'] for w in lint({'case_summary': text, 'connections': []}, suppliers, buyers, records)]

    assert codes('Aynı alıcı (TED-0036) ve aynı ihtiyaç için.') == ['supplier_called_buyer']
    assert codes('Hastanenin tedarikçisi TED-0036 iki fatura kesti.') == []
    assert codes('Tedarikçi HASTANE-901 ödeme aldı.') == ['buyer_called_supplier']
    assert codes('Bu durumda kamu zararı oluşmuştur.') == ['unhedged_severe_claim']
    assert codes('Kamu zararı oluşmuş olup olmadığı incelenmelidir.') == []
    assert codes('I901-000001 kaydı.', {'I901-000002'}) == ['unknown_record']
    assert lint(None, suppliers, buyers) == []


def test_prose_lint_retro_report_matches_manual_read():
    report = json.loads((benchmark.REPORT / 'llm_prose_lint.json').read_text(encoding='utf-8'))
    assert report['drafts'] == 35 and report['drafts_with_warnings'] == 1
    assert [(r['seed'], r['alert']) for r in report['rows']] == [(901, 'E00054')]


def test_triage_store_persists_clears_and_keeps_unreadable_file(tmp_path):
    from erp_audit.triage import TriageError, TriageStore

    store = TriageStore(tmp_path)
    assert store.entries('fp') == {}
    entry = store.set('fp', 'duplicate_invoice:I1,I2', 'false_alarm', '  aynı sipariş, iki teslim  ')
    assert entry['status'] == 'false_alarm' and entry['note'] == 'aynı sipariş, iki teslim'
    assert TriageStore(tmp_path).entries('fp')['duplicate_invoice:I1,I2']['status'] == 'false_alarm'
    with pytest.raises(TriageError):
        store.set('fp', 'k', 'approved')
    with pytest.raises(TriageError):
        store.set('fp', 'k', 'reviewed', 'x' * 1001)
    assert store.set('fp', 'duplicate_invoice:I1,I2', None) is None
    assert TriageStore(tmp_path).entries('fp') == {}
    store.path.write_text('{broken', encoding='utf-8')
    fresh = TriageStore(tmp_path)
    assert fresh.entries('fp') == {}
    assert list(store.path.parent.glob('triage.unreadable-*.json'))  # never overwritten silently


def test_triage_api_survives_rescan_and_reaches_csv(tmp_path):
    from procurement_desktop.app import create_app

    client = TestClient(create_app(tmp_path, folder=tmp_path / 'data'))

    def finished(rid):
        for _ in range(200):
            body = client.get(f'/api/erp-audit/runs/{rid}').json()
            if body['state'] != 'running':
                return body
            time.sleep(0.1)
        raise AssertionError('scan did not finish')

    first = finished(client.post('/api/erp-audit/runs/sample', json={'seed': 902}).json()['id'])
    assert first['triage'] == {'enabled': True, 'counts': {'open': len(first['alerts']), 'reviewed': 0,
                                                            'false_alarm': 0, 'escalated': 0}}
    alert = first['alerts'][3]
    url = f"/api/erp-audit/runs/{first['id']}/alerts/{alert['id']}/triage"
    assert client.patch(url, json={'status': 'bogus'}).status_code == 422
    saved = client.patch(url, json={'status': 'escalated', 'note': 'İç denetime gönderildi'}).json()['triage']
    assert saved['status'] == 'escalated'
    # A new scan of the same ledger gets new run ids but the same decision.
    second = finished(client.post('/api/erp-audit/runs/sample', json={'seed': 902}).json()['id'])
    again = next(a for a in second['alerts'] if a['records'] == alert['records'] and a['type'] == alert['type'])
    assert again['triage']['note'] == 'İç denetime gönderildi' and second['triage']['counts']['escalated'] == 1
    detail = client.get(f"/api/erp-audit/runs/{second['id']}/alerts/{again['id']}").json()
    assert detail['triage']['status'] == 'escalated'
    csv_text = client.get(f"/api/erp-audit/runs/{second['id']}/report.csv").content.decode('utf-8-sig')
    row = next(line for line in csv_text.splitlines() if line.startswith(again['id'] + ';'))
    assert row.endswith('Devredildi;İç denetime gönderildi')
    # Clearing returns the alert to open.
    assert client.patch(f"/api/erp-audit/runs/{second['id']}/alerts/{again['id']}/triage", json={}).json() == {'triage': None}
    assert finished(second['id'])['triage']['counts']['escalated'] == 0


def test_printable_report_filters_escapes_and_locks_down_scripts(tmp_path):
    from procurement_desktop.app import create_app

    client = TestClient(create_app(tmp_path, folder=tmp_path / 'data'))
    rid = client.post('/api/erp-audit/runs/sample', json={'seed': 903}).json()['id']
    for _ in range(200):
        body = client.get(f'/api/erp-audit/runs/{rid}').json()
        if body['state'] != 'running':
            break
        time.sleep(0.1)
    assert body['state'] == 'done'
    alert = next(a for a in body['alerts'] if a['type'] == 'limit_22d')
    client.patch(f"/api/erp-audit/runs/{rid}/alerts/{alert['id']}/triage",
                 json={'status': 'false_alarm', 'note': '<script>alert(1)</script> ihale dosyası var'})
    full = client.get(f'/api/erp-audit/runs/{rid}/report.html')
    assert full.status_code == 200 and full.text.count('class="alert"') == len(body['alerts'])
    csp = full.headers['content-security-policy']
    assert "default-src 'none'" in csp and "script-src 'nonce-" in csp
    assert '<script>alert(1)</script>' not in full.text and '&lt;script&gt;alert(1)&lt;/script&gt;' in full.text
    assert 'Yanlış alarm' in full.text and 'legal_validation: false' in full.text
    # Every alert's provisions come with the official excerpt and the dated status.
    assert full.text.count('<blockquote>') >= len(body['alerts']) and 'işlem tarihinde yürürlükte' in full.text
    picked = client.get(f'/api/erp-audit/runs/{rid}/report.html', params={'type': 'limit_22d', 'status': 'false_alarm'})
    assert picked.text.count('class="alert"') == 1 and f'id="{alert["id"]}"' in picked.text
    by_supplier = client.get(f'/api/erp-audit/runs/{rid}/report.html', params={'supplier': alert['supplier_id']})
    assert by_supplier.text.count('class="alert"') == sum(a['supplier_id'] == alert['supplier_id'] for a in body['alerts'])
    assert client.get(f'/api/erp-audit/runs/{rid}/report.html', params={'status': 'closed'}).status_code == 422


def test_printable_report_date_and_amount_filters(tmp_path):
    from procurement_desktop.app import create_app

    client = TestClient(create_app(tmp_path, folder=tmp_path / 'data'))
    rid = client.post('/api/erp-audit/runs/sample', json={'seed': 904}).json()['id']
    for _ in range(200):
        body = client.get(f'/api/erp-audit/runs/{rid}').json()
        if body['state'] != 'running':
            break
        time.sleep(0.1)
    alerts = body['alerts']
    params = {'date_from': '2025-03-01', 'date_to': '2025-06-30', 'min_amount': 500000}
    expected = [a for a in alerts if '2025-03-01' <= a['date'] <= '2025-06-30' and a['risk_amount'] >= 500000]
    assert 0 < len(expected) < len(alerts)
    page = client.get(f'/api/erp-audit/runs/{rid}/report.html', params=params).text
    assert page.count('class="alert"') == len(expected)
    assert 'tarih: 01.03.2025 – 30.06.2025' in page and 'risk tutarı en az ₺500.000,00' in page
    assert client.get(f'/api/erp-audit/runs/{rid}/report.html', params={'date_from': '2025-13-01'}).status_code == 422
    assert client.get(f'/api/erp-audit/runs/{rid}/report.html', params={'min_amount': -1}).status_code == 422


def test_missing_documents_type_flags_complete_files_and_spares_incomplete_transfers(matcher, corpus):
    ledger = generate(DEV)
    labelled = {d['order'] for d in ledger['labels']['missing_documents']}
    orders = {o['id']: o for o in ledger['orders']}
    lacking = {o['id'] for o in ledger['orders'] if o['method'] == 'direct_22d'
               and not (o['approval_reference'] and o['market_research_reference'])}
    decoys = lacking - labelled
    assert labelled and decoys and labelled <= lacking
    assert all(orders[o]['procurement_documents_complete'] for o in labelled)
    assert not any(orders[o]['procurement_documents_complete'] for o in decoys)
    run = scan(ledger, matcher, corpus)
    found = {a['unit'] for a in run['alerts'] if a['type'] == 'missing_documents'}
    assert found == labelled
    held = {u['unit']: u['engine']['status'] for u in run['unconfirmed'] if u['type'] == 'missing_documents'}
    assert set(held) == decoys and set(held.values()) == {'not_confirmed'}
    alert = next(a for a in run['alerts'] if a['type'] == 'missing_documents')
    assert [r['source_id'] for r in alert['engine']['legal_references']] == ['TR-DT-4'] and alert['engine']['legal_ready']


def test_research_before_approval_type_flags_reversed_order_and_spares_same_day(matcher, corpus):
    ledger = generate(DEV)
    labelled = {d['order'] for d in ledger['labels']['research_before_approval']}
    direct = [o for o in ledger['orders'] if o['method'] == 'direct_22d']
    assert all(o['approval_date'] and o['market_research_date'] for o in direct)
    reversed_ = {o['id'] for o in direct if o['market_research_date'] < o['approval_date']}
    same_day = {o['id'] for o in direct if o['market_research_date'] == o['approval_date']}
    assert labelled and same_day and labelled == reversed_
    assert all(o['approval_date'] < o['date'] for o in direct)  # approval always precedes the order
    run = scan(ledger, matcher, corpus)
    found = {a['unit'] for a in run['alerts'] if a['type'] == 'research_before_approval'}
    assert found == labelled
    held = {u['unit']: u['engine'] for u in run['unconfirmed'] if u['type'] == 'research_before_approval'}
    assert set(held) == same_day and all(v['engine_statuses'] == ['insufficient_evidence'] for v in held.values())
    alert = next(a for a in run['alerts'] if a['type'] == 'research_before_approval')
    assert [r['source_id'] for r in alert['engine']['legal_references']] == ['TR-DT-4'] and alert['engine']['legal_ready']


def test_v4_blind_run_matches_preregistration_and_reproduces(matcher_v1):
    matcher = matcher_v1
    report = json.loads((benchmark.REPORT / 'fresh_blind_test_v4.json').read_text(encoding='utf-8'))
    protocol = (benchmark.REPORT / 'fresh_blind_protocol_v4.md').read_text(encoding='utf-8')
    assert report['seeds'] == list(benchmark.FRESH_V4) and report['protocol'] == 'fresh_blind_protocol_v4.md'
    for name in ('synth.py', 'duplicates.py', 'detect.py'):
        assert report['code_sha256'][name] in protocol
        assert report['code_sha256'][name] == _blob_sha(report['frozen_commit'], f'erp_audit/{name}')
    assert report['matcher']['model_sha256'] in protocol
    assert report['per_type']['missing_documents']['fp'] == 0
    _same_on_published_types(benchmark.evaluate(benchmark.FRESH_V4, matcher), report)


def test_benchmark_api_lists_blind_runs_newest_first(tmp_path):
    from procurement_desktop.app import create_app

    body = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()
    assert [r['version'] for r in body['fresh_runs']] == ['v8 · güncel sistem', 'v7 · eşleştirici v3', 'v6 · eşleştirici v2', 'v5', 'v4', 'v3']
    assert body['fresh']['seeds'] == list(benchmark.FRESH_V8) and 'research_before_approval' in body['fresh']['per_type']


def test_v6_blind_run_is_the_gated_matcher_and_reproduces():
    matcher = Matcher()
    matcher.gate = 2
    matcher.cross_year = False
    report = json.loads((benchmark.REPORT / 'fresh_blind_test_v6.json').read_text(encoding='utf-8'))
    assert report['seeds'] == list(benchmark.FRESH_V6) and matcher.gate
    assert report['protocol'] == '../matcher_v2/protocol.md'
    assert report['code_sha256']['duplicates.py'] == _blob_sha(report['frozen_commit'], 'erp_audit/duplicates.py')
    _same_on_published_types(benchmark.evaluate(benchmark.FRESH_V6, matcher), report)


def test_v7_blind_run_is_the_v3_matcher_and_reproduces(matcher):
    assert matcher.gate == 2  # v3 missed its criteria; the default stays v2
    matcher = Matcher()
    matcher.gate = 3
    matcher.cross_year = False
    report = json.loads((benchmark.REPORT / 'fresh_blind_test_v7.json').read_text(encoding='utf-8'))
    assert report['seeds'] == list(benchmark.FRESH_V7)
    assert report['protocol'] == '../matcher_v3/protocol.md'
    assert report['code_sha256']['duplicates.py'] == _blob_sha(report['frozen_commit'], 'erp_audit/duplicates.py')
    # Pre-registered criterion (duplicate recall >= 80%) was not met; the result stays as published.
    assert report['per_type']['duplicate_invoice']['recall'] < 0.8 and report['per_type']['duplicate_invoice']['fp'] == 0
    _same_on_published_types(benchmark.evaluate(benchmark.FRESH_V7, matcher), report)


def test_benchmark_api_reports_matcher_v2_on_two_real_ledgers(tmp_path):
    from procurement_desktop.app import create_app

    runs = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()['matcher_v2_runs']
    assert [r['source'] for r in runs] == ['fulton', 'montgomery']
    for r in runs:
        assert r['gate_on']['recall'] >= 0.8 and r['model_alert_reduction'] >= 0.8
        assert r['gate_on']['natural_by_relation'] == {'iliskili': r['gate_on']['natural_model_alerts']}
    assert runs[1]['seeds'][0] == 1021 and runs[1]['sample']['seed'] == 967


def test_benchmark_api_reports_matcher_v3_on_three_real_ledgers(tmp_path):
    from procurement_desktop.app import create_app

    runs = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()['matcher_v3_runs']
    assert [r['source'] for r in runs] == ['college_station', 'fulton', 'montgomery']
    for r in runs:
        assert r['v3']['natural_model_alerts'] <= r['v2']['natural_model_alerts']
    assert runs[0]['seeds'] == [1201, 1202, 1203] and runs[0]['v3']['recall'] < 0.8
    assert runs[2]['v3']['recall'] is None and runs[2]['v3']['likely_duplicate_share'] < 0.5


def test_triage_backup_round_trip_never_overwrites(tmp_path):
    from procurement_desktop.app import create_app

    fp = 'a' * 64
    source = TestClient(create_app(tmp_path / 's', folder=tmp_path / 's' / 'data'))
    store = source.app.state.erp_audit.triage
    store.set(fp, 'limit_22d:O1', 'escalated', 'kaynak not')
    store.set(fp, 'overpayment:I2,P3', 'reviewed', '')
    exported = source.get('/api/erp-audit/triage/export')
    assert exported.status_code == 200 and 'attachment' in exported.headers['content-disposition']
    raw = exported.content

    target = TestClient(create_app(tmp_path / 't', folder=tmp_path / 't' / 'data'))
    mine = target.app.state.erp_audit.triage
    mine.set(fp, 'limit_22d:O1', 'false_alarm', 'hedefteki karar')  # differs: must survive
    files = {'file': ('k.json', raw, 'application/json')}
    preview = target.post('/api/erp-audit/triage/import', files=files).json()
    assert preview == {'preview': {'new': 1, 'existing': 0, 'conflicts': 1, 'total': 2, 'ledgers': 1}, 'overwrites_existing': False}
    assert mine.entries(fp).keys() == {'limit_22d:O1'}  # preview changes nothing
    done = target.post('/api/erp-audit/triage/import', params={'apply': True}, files=files).json()['result']
    assert done == {'added': 1, 'skipped_same': 0, 'kept_existing': 1, 'overwritten': 0}
    after = mine.entries(fp)
    assert after['limit_22d:O1']['note'] == 'hedefteki karar' and after['overpayment:I2,P3']['status'] == 'reviewed'
    again = target.post('/api/erp-audit/triage/import', params={'apply': True}, files=files).json()['result']
    assert again['added'] == 0 and again['skipped_same'] == 1
    for bad in (b'', b'{"kind": "procurement_local_backup", "version": 1, "cases": []}', b'not json',
                json.dumps({'kind': 'erp_audit_triage_backup', 'version': 1,
                            'ledgers': {fp: {'k': {'status': 'approved', 'note': '', 'updated': ''}}}}).encode()):
        assert target.post('/api/erp-audit/triage/import', files={'file': ('k.json', bad, 'application/json')}).status_code == 422
    assert mine.entries(fp) == after


def test_benchmark_api_lists_llm_batches_newest_first(tmp_path):
    from procurement_desktop.app import create_app

    body = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()
    runs = body['llm_runs']
    assert [r['seeds'] for r in runs] == [[903, 904, 905, 906], [901, 902]] and body['llm'] == runs[0]
    assert (runs[0]['attempts'], runs[0]['accepted']) == (108, 99) and 'missing_documents' in runs[0]['groups']
    assert runs[0]['lint'] == {'drafts_with_warnings': 10, 'codes': {'supplier_called_buyer': 10}}
    assert runs[1]['lint'] is None


def test_role_prompt_only_appends_to_the_v3_system_instruction(ledger, matcher, corpus):
    from erp_audit import rationale
    import procurement_rag.rationales_v3 as v3

    run = scan(ledger, matcher, corpus)
    alert = next(a for a in run['alerts'] if a['type'] == 'split_purchase')
    _, result, fid = confirm(ledger, alert, corpus)
    context = v3.packet(result, fid, corpus)
    base, roles = v3.request_body(context, 'standard'), rationale.request_body(context, 'erp_roles_1')
    assert rationale.request_body(context, 'v3') == base
    assert roles['messages'][1] == base['messages'][1] and roles['format'] == base['format'] and roles['options'] == base['options']
    assert roles['messages'][0]['content'] == base['messages'][0]['content'] + '\n' + rationale.ROLE_NOTE
    assert rationale.DEFAULT_PROMPT in rationale.PROMPTS
    with pytest.raises(ValueError):
        rationale.generate(result, fid, None, corpus=corpus, prompt='nope')


def test_prompt_comparison_follows_preregistered_rule(tmp_path):
    from procurement_desktop.app import create_app
    from erp_audit import rationale

    body = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()
    cmp = next(c for c in body['prompt_comparisons'] if c['protocol'] == 'llm_prompt_protocol.md')
    assert cmp['lint_rule'] == 'window'
    assert [(r['prompt'], r['accepted'], r['role_warnings']) for r in cmp['runs']] == [('v3', 101, 12), ('erp_roles_1', 98, 38)]
    assert cmp['criteria_met'] is False  # first comparison: rule not met
    second = next(c for c in body['prompt_comparisons'] if c['protocol'] == 'llm_prompt_protocol_2.md')
    assert [(r['prompt'], r['accepted'], r['role_warnings'], r['other_warnings']) for r in second['runs']] == [
        ('v3', 99, 8, 0), ('erp_roles_1', 96, 0, 0)]
    assert second['criteria_met'] is True and second['lint_rule'] == 'fixed'
    assert rationale.DEFAULT_PROMPT == 'erp_roles_1'  # the second protocol's rule decided the default


@pytest.mark.parametrize('text, flagged', [
    ('Aynı alıcı (TED-1) ve aynı ihtiyaç.', True),
    ('Alıcı TED-1 iki kez ödendi.', True),
    ('TED-1 idaresi ödeme yaptı.', True),
    ('Tedarikçi HASTANE-9 fatura kesti.', True),
    ('Tedarikçi TED-1 tarafından HASTANE-9 idaresine düzenlenen.', False),
    ('HASTANE-9 idaresi tarafından TED-1 tedarikçisine ödeme.', False),
    ('HASTANE-9 idareli ve TED-1 tedarikçili işlemler.', False),
    ('hastanenin tedarikçisi TED-1 iki fatura.', False),
    ('kurumun TED-1 tedarikçisine ödemesi.', False),
    ("kurumun TED-1'e ödemesi.", False),
])
def test_role_check_uses_the_noun_that_names_the_id(text, flagged):
    from erp_audit.prose_lint import lint

    found = [w for w in lint({'case_summary': text, 'connections': []}, {'TED-1'}, {'HASTANE-9'})
             if w['code'] in ('supplier_called_buyer', 'buyer_called_supplier')]
    assert bool(found) is flagged


def test_v5_blind_run_matches_preregistration_and_reproduces(matcher_v1):
    matcher = matcher_v1
    report = json.loads((benchmark.REPORT / 'fresh_blind_test_v5.json').read_text(encoding='utf-8'))
    protocol = (benchmark.REPORT / 'fresh_blind_protocol_v5.md').read_text(encoding='utf-8')
    assert report['seeds'] == list(benchmark.FRESH_V5) and report['protocol'] == 'fresh_blind_protocol_v5.md'
    for name in ('synth.py', 'duplicates.py', 'detect.py'):
        assert report['code_sha256'][name] in protocol
        assert report['code_sha256'][name] == _blob_sha(report['frozen_commit'], f'erp_audit/{name}')
    assert report['matcher']['model_sha256'] in protocol
    assert report['per_type']['research_before_approval']['fp'] == 0
    _same_on_published_types(benchmark.evaluate(benchmark.FRESH_V5, matcher), report)


def test_short_summary_prompt_extends_the_role_prompt(ledger, matcher, corpus):
    from erp_audit import rationale
    import procurement_rag.rationales_v3 as v3

    run = scan(ledger, matcher, corpus)
    alert = next(a for a in run['alerts'] if a['type'] == 'overpayment')
    _, result, fid = confirm(ledger, alert, corpus)
    context = v3.packet(result, fid, corpus)
    base = v3.request_body(context, 'standard')
    short = rationale.request_body(context, 'erp_roles_2')
    assert short['messages'][0]['content'] == base['messages'][0]['content'] + '\n' + rationale.ROLE_NOTE + '\n' + rationale.SHORT_NOTE
    assert short['format'] == base['format'] and short['messages'][1] == base['messages'][1]


def test_llm_eval_retries_only_unreached_model_and_stops_if_it_stays_down():
    from erp_audit import llm_eval

    replies = iter([{'status': 'provider_unavailable', 'failure_code': 'provider_unavailable'},
                    {'status': 'rejected', 'failure_code': 'provider_error'},
                    {'status': 'rejected', 'failure_code': 'prose_text'}])
    attempt, retries = llm_eval.attempt_with_provider(lambda: next(replies), retries=5, sleep=lambda s: None)
    assert (attempt['failure_code'], retries) == ('prose_text', 2)  # a model reply is kept, never retried
    down = lambda: {'status': 'provider_unavailable', 'failure_code': 'provider_unavailable'}
    with pytest.raises(llm_eval.ProviderDown):
        llm_eval.attempt_with_provider(down, retries=2, sleep=lambda s: None)


def test_comparison_3_is_confounded_and_left_the_default(tmp_path):
    from procurement_desktop.app import create_app
    from erp_audit import rationale

    body = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()
    third = body['prompt_comparisons'][0]
    assert third['protocol'] == 'llm_prompt_protocol_3.md' and third['criteria_met'] is False and third['confounded']
    assert [(r['prompt'], r['accepted'], r['provider_failures'], r['prose_text']) for r in third['runs']] == [
        ('erp_roles_1', 116, 0, 5), ('erp_roles_2', 107, 14, 0)]
    assert rationale.DEFAULT_PROMPT == 'erp_roles_1'


def test_benchmark_api_lists_real_data_runs(tmp_path):
    from procurement_desktop.app import create_app

    body = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()
    v3 = next(r for r in body['real_data_runs'] if r['version'] == 'v3')
    assert v3['seeds'] == list(range(981, 987)) and v3['protocol'] == 'protocol_v3.md'
    assert v3['per_type']['overpayment']['injected'] == 300 and v3['sample']['seed'] == 963
    assert v3['sample']['by_type']['payment_before_acceptance'] == {'gercek_anomali': 48, 'belge_eksikligi': 37}


def test_benchmark_api_reports_real_duplicate_run(tmp_path):
    from procurement_desktop.app import create_app

    run = TestClient(create_app(tmp_path, folder=tmp_path / 'data')).get('/api/erp-audit/benchmark').json()['real_duplicate_run']
    assert run['injected'] == 480 and run['tp'] == 421 and run['sample']['seed'] == 965
    assert run['natural_alerts_unlabelled'] > 10000  # the documented weakness stays visible
