"""Selected primary text, temporal boundaries and old-edition preservation."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil

import pytest

from procurement_legal.corpus import Corpus, CorpusError, CORPUS_DIR
from procurement_legal.sources import catalog

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def test_previous_source_edition_preserved(corpus):
    old = ROOT / 'procurement_legal/corpus_v6'
    raw = (old / 'registry.json').read_bytes()
    assert sha256(raw).hexdigest() == '56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f'
    original = json.loads(raw)
    for group in ('documents', 'excerpts', 'provisions'):
        for key, value in original[group].items():
            assert corpus.data[group][key] == value
    for path in old.iterdir():
        if path.name not in ('registry.json', 'README.md'):
            assert (CORPUS_DIR / path.name).read_bytes() == path.read_bytes()


@pytest.mark.parametrize('source,day,status', [
    ('TR-GOODS-COMMITTEE-6', '2005-07-21', 'no_version_at_date'),
    ('TR-GOODS-COMMITTEE-6', '2005-07-22', 'verified'),
    ('TR-GOODS-COMMITTEE-7B', '2002-12-31', 'no_version_at_date'),
    ('TR-GOODS-COMMITTEE-7B', '2003-01-01', 'verified'),
    ('TR-GOODS-COMMITTEE-6', '2026-11-01', 'verified'),
    ('TR-GOODS-COMMITTEE-7B', '2026-11-01', 'verified'),
    ('TR-GOODS-COMMITTEE-6', '2026-11-02', 'beyond_verification_date'),
    ('TR-GOODS-COMMITTEE-7B', '2026-11-02', 'beyond_verification_date'),
])
def test_dates(corpus, source, day, status):
    assert corpus.resolve(source, day)['status'] == status


def test_original_amendment_and_current_text_agree(corpus):
    assert corpus.summary()['verified_documents'] == corpus.summary()['total_documents'] == 25
    assert all(e['verified'] for e in corpus.excerpts.values())
    for a, b in [('goods-6p1', 'goods-2005-2p1'), ('goods-6p2', 'goods-2005-2p2'),
                 ('goods-7b', 'goods-original-7b')]:
        assert corpus.excerpts[a]['text'] == corpus.excerpts[b]['text']
    assert 'önce' in corpus.excerpts['goods-2005-transition']['text']


@pytest.mark.parametrize('source,excerpt', [
    ('TR-GOODS-COMMITTEE-6', 'goods-2005-transition'),
    ('TR-GOODS-COMMITTEE-6', 'goods-2005-14'),
    ('TR-GOODS-COMMITTEE-6', 'goods-2005-publication'),
    ('TR-GOODS-COMMITTEE-6', 'goods-2005-index-date'),
    ('TR-GOODS-COMMITTEE-7B', 'goods-original-7b'),
    ('TR-GOODS-COMMITTEE-7B', 'goods-original-30'),
])
def test_missing_proof_prevents_resolution(corpus, source, excerpt):
    damaged = deepcopy(corpus)
    damaged.excerpts[excerpt]['verified'] = False
    assert damaged.resolve(source, '2024-01-01')['status'] == 'integrity_failed'


def test_changed_primary_file_is_rejected(tmp_path):
    target = tmp_path / 'corpus'
    shutil.copytree(CORPUS_DIR, target)
    with (target / 'www2-muay.kab.zip').open('ab') as f:
        f.write(b'changed')
    damaged = Corpus(target)
    assert not damaged.documents['committee-2005']['verified']
    assert damaged.resolve('TR-GOODS-COMMITTEE-6', '2024-01-01')['status'] == 'integrity_failed'


def test_untrusted_registry_is_rejected(tmp_path):
    (tmp_path / 'registry.json').write_text('{}')
    with pytest.raises(CorpusError, match='registry_hash_mismatch'):
        Corpus(tmp_path)


def test_separate_cards_do_not_expand_old_partial_acceptance_card(corpus):
    cards = {c['id']: c for c in catalog(corpus)}
    assert cards['TR-GOODS-ACCEPTANCE']['article'] == '2 ve 24'
    assert cards['TR-GOODS-COMMITTEE-6']['temporal_validation']
    assert cards['TR-GOODS-COMMITTEE-7B']['temporal_validation']
    assert all('goods-6p1' != e['id'] for e in cards['TR-GOODS-ACCEPTANCE']['source_excerpts'])
