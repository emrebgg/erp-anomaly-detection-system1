"""Never rerun a finished case or silently weaken the declared missing set."""
import pytest

from research_tools import resume_condition_study as resumer


@pytest.mark.parametrize('requested',[['G01'],['G02','G02'],[]])
def test_resume_requires_exact_missing_set(tmp_path,monkeypatch,requested):
    model='example';arm=tmp_path/model;arm.mkdir();(arm/'G01.json').write_text('original')
    monkeypatch.setattr(resumer.study,'load',lambda _: {'models':{model:'x'},'cases':[{'id':'G01'},{'id':'G02'}]})
    monkeypatch.setattr(resumer.study,'report',lambda _:None)
    with pytest.raises(ValueError,match='condition_resume_missing_set_changed'):
        resumer.pending(tmp_path,model,requested)
    assert (arm/'G01.json').read_text()=='original' and not (arm/'G02.json').exists()


def test_invalid_completed_output_stops_resume_before_generation(tmp_path,monkeypatch):
    monkeypatch.setattr(resumer.study,'load',lambda _: {'models':{'example':'x'}})
    def invalid(_):raise ValueError('condition_record_changed')
    monkeypatch.setattr(resumer.study,'report',invalid)
    with pytest.raises(ValueError,match='condition_record_changed'):resumer.pending(tmp_path,'example',['G02'])
