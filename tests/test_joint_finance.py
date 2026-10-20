from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import csv

import numpy as np
import pandas as pd
import pytest

from joint_finance import core, features, metrics, pipeline, worlds
from portable_invoices import features as history


def definitions():
    return SimpleNamespace(registry=SimpleNamespace(FEATURES=[
        SimpleNamespace(name='invoice_total', source_tables='invoices', feature_type='numeric'),
        SimpleNamespace(name='missing_po', source_tables='purchase_orders', feature_type='binary'),
        SimpleNamespace(name='invoice_status', source_tables='invoices', feature_type='categorical'),
        SimpleNamespace(name='fx_event_count', source_tables='audit_log', feature_type='numeric'),
        SimpleNamespace(name='vendor_name_length', source_tables='vendors', feature_type='numeric'),
    ]))


def test_unobserved_relations_are_unknown_not_failed_joins():
    modules = definitions().__dict__
    original = pd.DataFrame(np.ones((2, 41)), index=['i1', 'i2'], columns=history.COLUMNS)
    result = features.expand_history(original, modules)
    assert result['relations_observed'].tolist() == [0., 0.]
    assert result['relation__missing_po'].isna().all()
    assert not any('status' in c or 'fx_event' in c or 'vendor_name' in c for c in result)
    np.testing.assert_array_equal(result.iloc[:, :41], original)
    with pytest.raises(ValueError, match='schema'):
        features.validate(result.assign(failure_type=1), modules)
    with pytest.raises(ValueError, match='Infinite'):
        features.validate(result.assign(relation__invoice_total=np.inf), modules)


def test_equal_source_weights_do_not_let_larger_source_dominate():
    groups = ['synb2b_a'] * 20 + ['synb2b_b'] * 10 + ['finrca_a'] * 3 + ['finrca_b'] * 7 + ['finrca_c'] * 5
    weights = pipeline.equal_source_weights(groups)
    assert weights.sum() == pytest.approx(len(groups))
    for source in ['synb2b', 'finrca']:
        mask = np.asarray([g.startswith(source) for g in groups])
        assert weights[mask].sum() == pytest.approx(len(groups) / 2)
        totals = [weights[np.asarray(groups) == g].sum() for g in set(groups) if g.startswith(source)]
        assert len(set(round(t, 8) for t in totals)) == 1


@pytest.mark.parametrize('feasible', [True, False])
def test_global_threshold_matches_exhaustive_equal_world_selection(feasible):
    y = np.array([0, 1] * 20 + [0, 1] * 15)
    group = np.array(['source'] * 40 + ['finance'] * 30)
    scores = np.linspace(.01, .99, len(y)) if not feasible else np.where(y, .7, .1) + np.arange(len(y)) * .001
    selected, record = metrics.operating_point(y, scores, group)
    all_options = [(float(t), metrics.grouped(y, scores, group, float(t))) for t in np.unique(scores)]
    eligible = [(t, r) for t, r in all_options if r['precision_gate']]
    if eligible:
        expected = max(eligible, key=lambda pair: (pair[1]['macro_recall'], pair[1]['macro_f1'], pair[1]['macro_precision'], pair[0]))
    else:
        expected = max(all_options, key=lambda pair: (pair[1]['macro_f1'], pair[1]['macro_recall'], pair[1]['macro_precision'], pair[0]))
    assert selected == expected[0]
    assert record['precision_gate'] == feasible
    with pytest.raises(ValueError):
        metrics.operating_point(y, scores, ['same'] * len(y))


def test_generation_requires_registered_role_and_frozen_weights(tmp_path):
    from finrca_benchmark.core import write_once
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(ValueError, match='Unregistered'):
        worlds.generate(tmp_path, 'finrca', core.FIN_TRAIN[0], 'test')
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'finrca', core.FIN_TEST[0], 'test')
    assert not (out / 'worlds').exists()


def test_raw_labels_are_verified_again_before_evaluation_read(tmp_path):
    from finrca_benchmark.core import write_once, sha
    out = tmp_path / 'outputs' / core.VERSION
    folder = out / 'worlds' / 'finrca_test'; folder.mkdir(parents=True)
    write_once(out / 'plan.json', {}); write_once(out / 'freeze.json', {})
    label = folder / 'evaluation_labels.csv'; label.write_text('case_id,y\na,0\n')
    write_once(folder / 'generation.json', {'role': 'test', 'plan_sha256': sha(out / 'plan.json'),
        'freeze_sha256': sha(out / 'freeze.json'), 'files_sha256': {'evaluation_labels.csv': sha(label)}})
    pipeline.verify_world(tmp_path, folder, 'test')
    label.write_text('case_id,y\na,1\n')
    with pytest.raises(ValueError, match='source bytes differ'):
        pipeline.verify_world(tmp_path, folder, 'test')


SOURCE = Path(__file__).resolve().parents[1] / 'data/finrca/raw/76c93ec32536e29826e2ab9e68b58e0351410bc7'


@pytest.fixture
def financial_source():
    if not SOURCE.exists():
        pytest.skip('Pinned public FinRCA source must be prepared locally')
    from finrca_benchmark import source
    return source.modules(SOURCE)


def fixture_tables(folder, modules):
    schema = modules['schema'].TABLE_SCHEMAS
    rows = {name: [] for name in schema}
    rows['vendors'] = [{'vendor_id': 'V1', 'vendor_name': 'Ordinary', 'currency': 'USD', 'payment_terms': 'NET30', 'vendor_status': 'ACTIVE'}]
    rows['purchase_orders'] = [{'po_id': 'P1', 'vendor_id': 'V1', 'currency': 'USD', 'po_total': '100', 'subtotal': '100', 'tax': '0', 'shipping': '0', 'po_date': '2025-01-01'}]
    rows['po_lines'] = [{'po_id': 'P1', 'po_line_id': 'PL1', 'quantity': '2', 'unit_price': '50', 'line_amount': '100'}]
    rows['invoices'] = [{'invoice_id': 'I1', 'vendor_id': 'V1', 'po_id': 'P1', 'invoice_number': 'NORMAL1', 'currency': 'USD',
        'invoice_total': '120', 'subtotal': '100', 'tax': '20', 'shipping': '0', 'invoice_date': '2025-01-02',
        'received_date': '2025-01-02', 'due_date': '2025-02-01', 'created_at': '2025-01-02T10:00:00', 'payment_terms': 'NET30', 'status': 'OPEN'}]
    rows['invoice_lines'] = [{'invoice_id': 'I1', 'invoice_line_id': 'IL1', 'po_line_id': 'PL1', 'quantity': '2', 'unit_price': '50', 'line_amount': '100'}]
    for table, fields in schema.items():
        with (folder / (table + '.csv')).open('w', encoding='utf8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader(); writer.writerows([{k: r.get(k, '') for k in fields} for r in rows[table]])


def test_operational_joins_and_forbidden_provenance_boundary(tmp_path, financial_source, monkeypatch):
    modules = financial_source
    fixture_tables(tmp_path, modules)
    (tmp_path / 'audit_log.csv').write_text('THIS FILE MUST NEVER BE OPENED')
    original = Path.open
    opened = []
    def guarded(path, *a, **kw):
        opened.append(path.name)
        assert path.name not in ['audit_log.csv', 'evaluation_labels.csv', 'case_entity_records.jsonl']
        return original(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', guarded)
    route = [{'case_id': 'C1', 'primary_entity_type': 'invoice', 'primary_entity_id': 'I1'}]
    x, audit = features.finrca(tmp_path, route, 'ledger', modules)
    assert len(x.columns) == 159
    assert x.relation__invoice_po_total_abs_diff.iloc[0] == 20
    assert x.relation__invoice_po_vendor_match.iloc[0] == 1
    assert x.relation__po_found.iloc[0] == 1
    assert x.relations_observed.iloc[0] == 1
    assert audit['source_access']['status'] == 'PASS' and len(set(opened)) == 13
    assert audit['source_access']['prohibited_column_accesses'] == []
    # Note/provenance values are not consulted even when present in raw schema.
    with original(tmp_path / 'invoices.csv', encoding='utf8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    rows[0]['duplicate_reference'] = 'FRAUD_LABEL_DO_NOT_READ'
    with original(tmp_path / 'invoices.csv', 'w', encoding='utf8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=modules['schema'].TABLE_SCHEMAS['invoices'])
        writer.writeheader(); writer.writerows(rows)
    poisoned, _ = features.finrca(tmp_path, route, 'ledger', modules)
    pd.testing.assert_frame_equal(x, poisoned)
    with pytest.raises(ValueError, match='Unwhitelisted'):
        features.finrca(tmp_path, [{**route[0], 'failure_type': 'F02'}], 'ledger', modules)


def test_joint_plan_will_keep_world_roles_disjoint():
    assert not set(core.SOURCE_TEST) & set(core.SOURCE_TRAIN + core.SOURCE_CAL)
    assert not set(core.FIN_TEST) & set(core.FIN_TRAIN + core.FIN_CAL)
    assert core.CANDIDATE == 'joint_catboost'
    assert all(m in core.PARAMETERS for m in core.METHODS)
