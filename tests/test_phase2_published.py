from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from finrca_benchmark.core import read
from research_upgrades import snapshot,phase2_template
from research_phase2.common import output
from research_phase2.pipeline import verify

ROOT=Path(__file__).resolve().parents[1]

# Published metadata is checked everywhere; full experiment locks stay local.
# Only a wholly absent experiment skips; partial installs must fail verification.
requires_phase2 = pytest.mark.skipif(
    not output(ROOT).exists(),
    reason='Full local phase-two experiment artifacts not installed')
requires_operations = pytest.mark.skipif(
    not output(ROOT).exists(),
    reason='Local locked operations population and review sample not installed')


@requires_phase2
def test_completed_experiments_match_published_snapshot_and_all_locks():
    reports=verify(ROOT)
    published=snapshot(ROOT,'research_phase2_v1')
    assert published['fits']==42 and not published['promoted']
    assert reports==published['experiments']
    assert all(not r['promoted'] for r in reports.values())


def test_full_population_capacity_is_not_labeled_case_capacity():
    report=snapshot(ROOT,'research_phase2_v1')['experiments']['operations']
    policies={r['policy']:r for r in report['policies']}
    for fraction in [.01,.05]:
        row=policies[f'capacity_{int(fraction*100)}pct']
        assert row['alarms']==int(np.ceil(report['operational_roots']*fraction))
        assert row['whole_ledger_precision'] is None and row['whole_ledger_recall'] is None
        assert row['known_positive_detected']<=row['known_positive_cases']


@requires_operations
def test_operational_review_sample_covers_full_population():
    report=snapshot(ROOT,'research_phase2_v1')['experiments']['operations']
    sample=pd.read_csv(phase2_template(ROOT))
    assert sample.annotation.isna().all() and sample.case_id.is_unique
    assert int(sample.groupby('stratum').N_h.first().sum())==report['operational_roots']


def test_real_data_claims_respect_group_overlap_and_single_class_future():
    report=snapshot(ROOT,'research_phase2_v1')['experiments']['cartel']
    for pair in report['split_audits']['supplier_cartel_components']['overlap'].values():
        assert pair=={'cartel_id':0,'bidder_id':0}
    for result in report['results']:
        if result['variant']!='supplier_cartel_components':
            assert result['metrics']['positives']==0
            assert result['metrics']['recall'] is None and result['metrics']['average_precision'] is None


def test_missing_context_never_multiplies_unique_test_support():
    report=snapshot(ROOT,'research_phase2_v1')['experiments']['robustness']
    assert report['unique_test_records']==120000 and report['fits']==12
    for result in report['results']:
        assert result['state_calibrated']['records']==60000
        assert result['state_calibrated']['positives']==900
    discovery=snapshot(ROOT,'research_phase2_v1')['experiments']['speed']
    assert discovery['exact_features'] and discovery['exact_scores']


@requires_operations
def test_review_cli_rejects_incomplete_and_modified_templates(tmp_path):
    import pytest
    from research_phase2.review import evaluate
    template=pd.read_csv(phase2_template(ROOT),keep_default_na=False)
    source=tmp_path/'annotations.csv'; target=tmp_path/'estimate.json'
    template.to_csv(source,index=False)
    with pytest.raises(ValueError,match='annotation'): evaluate(ROOT,source,target)
    assert not target.exists()
    template['annotation']=0
    template.loc[0,'score']=.123456
    template.to_csv(source,index=False)
    with pytest.raises(AssertionError): evaluate(ROOT,source,target)
    assert not target.exists()


@requires_operations
def test_review_cli_complete_fixture_produces_weighted_estimate_without_replacing_report(tmp_path):
    from research_phase2.review import evaluate
    template=pd.read_csv(phase2_template(ROOT),keep_default_na=False)
    template['annotation']=1  # Synthetic TEST fixture, not human research labels.
    source=tmp_path/'fixture.csv'; target=tmp_path/'fixture_estimate.json'
    template.to_csv(source,index=False)
    result=evaluate(ROOT,source,target)
    assert result['estimated'] and result['sampled_count']==800
    assert result['population_count']==35122 and result['precision']==1
    assert snapshot(ROOT,'research_phase2_v1')['human_annotation_status']=='awaiting_independent_human_labels'
