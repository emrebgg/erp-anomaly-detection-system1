from copy import deepcopy

import pytest

from procurement_desktop.dataset_library import eu_law, explanations


def case(country='BG',year=2021):
    return {'_dataset_id':'eu_cartels','values':{'country':country,'tender_year':year}}


def test_official_article_is_bound_to_archived_original_and_preserves_exemptions():
    source=eu_law.source()
    assert source['document_sha256']=='c73c0c09eb9f0e53cbd14363577dce6fce8fef7bd303e514cda7c57b0b540682'
    packet=explanations.legal_packet(case())
    assert packet['state']=='conditional_context' and packet['legal_verdict_allowed'] is False
    assert packet['applicability_proven'] is False
    assert {m['article'] for m in packet['matches']}=={'101(1)','101(2)','101(3)'}
    assert all(m['excerpt']['verified'] for m in packet['matches'])
    assert 'consumers a fair share' in next(m['excerpt']['text'] for m in packet['matches'] if m['article']=='101(3)')
    assert packet['scope_basis']['historical_applicability_verified'] is False
    changed=deepcopy(case());changed['values']['is_cartel']=True
    assert explanations.legal_packet(changed)==packet


@pytest.mark.parametrize('country,year',[('TR',2021),('GB',2021),('BG',2006),('LV',2009),('ES',2012),('HU',None),('SE','2021'),('FR',2023)])
def test_unadmitted_country_or_period_does_not_receive_eu_or_turkish_law(country,year):
    packet=explanations.legal_packet(case(country,year))
    assert packet['state']=='scope_abstention' and not packet['matches']


def test_tampered_official_source_fails_closed(tmp_path,monkeypatch):
    from procurement_desktop.dataset_library import registry
    folder=tmp_path/'law';folder.mkdir()
    (folder/'tfeu-101.json').write_text('{}',encoding='utf-8')
    monkeypatch.setattr(registry,'INDEX',tmp_path/'catalog.json')
    with pytest.raises(ValueError,match='doğrulanamadı'):eu_law.source()


def test_date_order_signal_alone_does_not_retrieve_competition_law():
    assert explanations.legal_packet(case(),findings=[{'origin':'rule'}])['state']=='scope_abstention'
    assert explanations.legal_packet(case(),findings=[{'origin':'machine_learning'}])['state']=='conditional_context'
