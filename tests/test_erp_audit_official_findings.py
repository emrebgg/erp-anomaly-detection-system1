import functools
import json
import re

import pytest

from erp_audit import official_findings as of
from procurement_legal.schemas import ReviewRequest

DATA = json.loads(of.FINDINGS.read_text(encoding='utf-8'))
ITEMS = DATA['included']
KEY = re.compile(r'^[0-9A-Z-]+:(\d+|\*|\?|EK\d+)$')


def test_findings_frozen_and_complete():
    assert len(ITEMS) >= 40
    assert len({i['id'] for i in ITEMS}) == len(ITEMS)
    assert {i['stratum'] for i in ITEMS} == {'S1', 'S2', 'S3', 'S4', 'S5', 'S6'}
    assert DATA['protocol_commit'] == 'f8a6f14'
    seen = set()
    for i in ITEMS:
        src = i['source']
        assert src['url'] == f"https://www.sayistay.gov.tr/KararlarDaire/Detay/{src['record_id']}/"
        assert i['id'] == f"SAY-D-{src['record_id']}"
        assert re.fullmatch('[0-9a-f]{64}', src['text_sha256'])
        assert re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', src['retrieved_at'])
        assert all(KEY.match(k) for k in i['gold']), i['gold']
        # Some records carry no ilam number; the decision number + date identifies them instead.
        pair = (src['chamber'], src['ilam_no'] or (src['decision_no'], src['decision_date']), src['item_no'])
        assert pair not in seen
        seen.add(pair)


@pytest.mark.parametrize('shift', [None, 2025])
def test_every_case_is_a_valid_request(shift):
    for i in ITEMS:
        body = of.build_case(i, shift)
        if i['event']['kind'] == 'none':
            assert body is None and not i['representable']
        else:
            ReviewRequest.model_validate(body)


def test_norm_gold_and_score():
    assert of.norm_gold(['MDMK:7', 'MDMK:6', '5018:71']) == ['5018:71', 'MDMK:*']
    s = of.score([({'a', 'b'}, {'a', 'c'}), (set(), {'d'}), ({'e'}, set())])
    assert (s['tp'], s['fp'], s['fn']) == (1, 2, 2)
    assert s['precision'] == pytest.approx(1 / 3) and s['recall'] == pytest.approx(1 / 3)
    assert s['hit_at_1'] == pytest.approx(1 / 3)
    assert of.score([(set(), {'a'})])['precision'] is None


def test_bootstrap_is_deterministic_and_bounded():
    pairs = [({'a'}, {'a'}), ({'b'}, {'c'}), (set(), {'d'}), ({'e'}, {'e', 'f'})]
    ci = of.bootstrap(pairs, rounds=200)
    assert ci == of.bootstrap(pairs, rounds=200)
    for lo, hi in ci.values():
        assert 0 <= lo <= hi <= 1


def _item(kind, day, **event):
    return {'id': 'T', 'stratum': 'S0', 'source': {'decision_date': '2026-01-01'},
            'event': {'kind': kind, 'date': day, **event}, 'gold': [], 'representable': True}


def test_engine_keys_on_synthetic_events():
    from erp_audit.legal_supplement import SupplementedCorpus
    corpus = SupplementedCorpus()
    dup = of.system_keys(_item('duplicate_payment', '2021-05-10'), corpus)
    assert {'5018:33', '5018:71'} <= set(dup['all_keys'])
    # 22/d limit has no corpus version before 2024-02: nothing cited with the real date, cited when shifted.
    assert '4734:22' not in of.system_keys(_item('limit', '2021-05-10'), corpus)['all_keys']
    assert '4734:22' in of.system_keys(_item('limit', '2021-05-10'), corpus, 2025)['all_keys']


def test_run_reproduces_committed_results(tmp_path):
    out = tmp_path / 'r.json'
    of.run(out=out)
    fresh = json.loads(out.read_text(encoding='utf-8'))
    committed = json.loads(of.RESULTS.read_text(encoding='utf-8'))
    assert fresh == committed
    assert committed['legal_validation'] is False and committed['semantic_validation'] is False
    assert committed['expert_evaluation_performed'] is False and committed['llm_used'] is False
    k1 = committed['runs']['K1_actual_dates']['metrics']['all_keys']['all']
    assert (k1['cases'], k1['tp'], k1['fp'], k1['fn']) == (44, 2, 14, 140)


def test_prose_keys_attaches_article_to_nearest_law():
    out = {'case_summary': '4734 sayılı Kanunun 22 nci maddesi ve 5018 sayılı Kanunun 71 inci maddesi, m. 61.',
           'connections': [{'explanation': 'Aynı Kanunun m. 33 hükmü.'}]}
    # Each text field stands alone: an article with no law number in its own field is not guessed.
    assert of.prose_keys(out) == ['4734:22', '5018:61', '5018:71']
    assert of.prose_keys(None) == []
    assert of.prose_keys({'case_summary': 'madde 5'}) == []


def test_llm_stops_without_writing_when_model_unreachable(tmp_path, monkeypatch):
    from erp_audit import llm_eval
    monkeypatch.setattr(llm_eval, 'attempt_with_provider',
                        functools.partial(llm_eval.attempt_with_provider, sleep=lambda s: None))

    def down(settings):
        raise OSError('connection refused')

    out = tmp_path / 'llm.json'
    with pytest.raises(SystemExit):
        of.llm(out=out, client_factory=down)
    assert not out.exists()
