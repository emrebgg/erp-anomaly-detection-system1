from pathlib import Path
import shutil

import pytest
from pypdf import PdfReader

from research_tools.audit_5018_sources import DEFAULT, analyse, effectivity, load, verify


def inputs():
    return ((DEFAULT/'5018-original-tbmm.html').read_bytes(), (DEFAULT/'5436-ab.pdf').read_bytes(),
            load(DEFAULT/'snapshot-excerpt.json')['text'])


def test_actual_amendment_edge_is_not_promoted_to_current_law():
    proof=verify()
    assert proof['verified'] and proof['historical_edge']
    assert proof['current_2026_status']=='not_established'
    assert proof['llm_source_promotion_allowed'] is False
    result=analyse(*inputs())
    assert result['effectivity']['effective_from']=='2006-01-01'
    assert result['locators']['amendment_pdf_page_1based']==4
    assert result['locators']['effectivity_pdf_page_1based']==16
    assert result['verified_through'] is None and not result['complete_amendment_chain_verified']


def test_commencement_exception_not_silently_given_residual_date():
    text=' '.join(p.extract_text() or '' for p in PdfReader(DEFAULT/'5436-ab.pdf').pages)
    assert effectivity(text,9)['effective_from']=='2006-01-01'
    with pytest.raises(ValueError,match='item_uses_exception_rule'):
        effectivity(text,19)


def test_meaning_changing_negation_in_snapshot_breaks_text_equivalence():
    original,amendment,snapshot=inputs()
    changed=snapshot.replace('ödenmesiyle','ödenmemesiyle')
    assert changed!=snapshot
    result=analyse(original,amendment,changed)
    assert not result['reconstruction_matches_packaged_snapshot']
    assert not result['historical_amendment_edge_verified']
    assert not result['llm_source_promotion_allowed']


def test_archive_byte_change_detected_without_network(tmp_path):
    folder=tmp_path/'audit'; shutil.copytree(DEFAULT,folder)
    path=folder/'5436-ab.pdf'; path.write_bytes(path.read_bytes()+b'\nchanged')
    with pytest.raises(ValueError,match='audit_file_changed'): verify(folder)
