import json
import pytest
from ledger_benchmark.artifacts import active_output
from ledger_release import release


def test_release_defaults_to_previous_model_and_only_allows_known_folders(tmp_path):
    assert active_output(tmp_path)==tmp_path/'outputs/ledger2026_advanced'
    (tmp_path/'outputs').mkdir()
    path=tmp_path/'outputs/ledger_release.json'
    path.write_text(json.dumps({'output_folder':'ledger2026_relations'}))
    assert active_output(tmp_path)==tmp_path/'outputs/ledger2026_relations'
    path.write_text(json.dumps({'output_folder':'../other'}))
    with pytest.raises(ValueError):
        active_output(tmp_path)


def test_release_uses_validation_even_when_test_results_favour_other_model(tmp_path):
    for folder, val, test in [('ledger2026_advanced', .8, .999), ('ledger2026_controls', .95, .1)]:
        output=tmp_path/'outputs'/folder
        output.mkdir(parents=True)
        plan={'test_labels_used_for_selection':False, 'selected_model':'model',
              'validation_metrics':{'model':{'precision':val,'recall':val,'f1':val,'average_precision':val}}}
        (output/'development.json').write_text(json.dumps(plan))
        (output/'benchmark.json').write_text(json.dumps({'test_f1':test}))
        (output/'models.joblib').write_bytes(b'frozen')
        (output/'operating_points.json').write_text('{}')
    result=release(tmp_path)
    assert result['output_folder']=='ledger2026_controls'
    assert result['selected_using_test_results'] is False
    assert active_output(tmp_path)==tmp_path/'outputs/ledger2026_controls'
