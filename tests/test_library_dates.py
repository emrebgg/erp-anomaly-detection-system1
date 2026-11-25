from datetime import date

import pytest

from procurement_desktop.dataset_library import analysis
from research_tools.prepare_dataset_library import r_calendar_day


@pytest.mark.parametrize('raw',[None,float('nan'),float('inf'),False,18712.5,1700000000,'18712',0,-100])
def test_invalid_or_missing_r_date_never_becomes_an_event_date(raw):
    assert r_calendar_day(raw) is None


def test_source_r_date_conversion_uses_documented_epoch_and_no_year_imputation():
    assert r_calendar_day(18712)=='2021-03-26'
    assert r_calendar_day((date(2026,11,10)-date(1970,1,1)).days)=='2026-11-10'
    assert r_calendar_day((date(2026,11,11)-date(1970,1,1)).days) is None


def test_added_publication_events_do_not_change_frozen_baseline_predictors():
    entry={'numeric_fields':['bid_price'],'categorical_fields':[],'events':2,
        'learning':{'baseline_event_features':False}}
    c={'values':{'bid_price':10},'events':[{'id':'call','activity':'Call','timestamp':'2021-01-01'},
        {'id':'award','activity':'Award','timestamp':'2021-06-01'}]}
    assert analysis.features(c,entry)==analysis.features({**c,'events':[]},{**entry,'events':0})
    assert analysis.feature_names(entry)==analysis.feature_names({**entry,'events':0})


def test_wait_reference_does_not_mix_different_countries():
    def c(i,country,days):
        return {'id':str(i),'group_id':str(i),'values':{'country':country},'records':[{'id':str(i)}],
            'events':[{'id':'a','activity':'Call','timestamp':'2021-01-01','record_id':str(i)},
                {'id':'b','activity':'Award','timestamp':date(2021,1,days+1).isoformat(),'record_id':str(i)}]}
    cases=[c(i,'BG',2) for i in range(15)]+[c(99,'FR',20)]
    found,summary=analysis.waits(cases,{'calibration':list(range(15)),'evaluation':[15]},entry={'process_strata':['country']})
    assert not found and summary['calibrated_edges']==1
    assert next(t for t in summary['transitions'] if t['stratum'][-1]=='FR')['calibration_groups']==0


def test_reversed_publication_dates_raise_a_source_review_without_fraud_verdict():
    c={'records':[{'id':'bids:1'}],'events':[
        {'id':'call','activity':'İhale çağrısı yayını','timestamp':'2021-06-03'},
        {'id':'award','activity':'İhale sonuç ilanı','timestamp':'2021-06-01'}]}
    findings=analysis.rules(c,{'checks':['publication_chronology']})
    assert len(findings)==1 and findings[0]['origin']=='rule'
    assert findings[0]['evidence_ids']==['bids:1']
    assert findings[0]['legal_verdict']=='not_determined'
    c['events'][0]['timestamp']='2021-06-01'
    assert not analysis.rules(c,{'checks':['publication_chronology']})
