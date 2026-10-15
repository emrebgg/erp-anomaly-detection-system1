import json

import pytest

from sales_invoices import integrity_v2
from sales_invoices.ingest import sha256


def fixture_run(tmp_path, monkeypatch, **scope):
    parent_output = tmp_path / 'outputs/sales_invoices_v1'
    output = tmp_path / 'outputs/sales_invoices_v2'
    parent_output.mkdir(parents=True)
    output.mkdir(parents=True)
    for filename in ('model.joblib', 'lines.parquet'):
        (parent_output / filename).write_bytes(b'inherited bytes')
    parent = {'analysis_id': 'parent', 'source': {'path': 'raw', 'sha256': 'pinned'},
              'artifacts': {filename: sha256(parent_output / filename) for filename in ('model.joblib', 'lines.parquet')}}
    (parent_output / 'manifest.json').write_text(json.dumps(parent))
    monkeypatch.setattr(integrity_v2, 'verify_parent', lambda root, parent_dir: parent)
    for relative in integrity_v2.CODE:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# fixed source\n')
    for relative in integrity_v2.REQUIRED:
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'inherited bytes')
    policy = {'guard': 100}
    frozen = {'code': {path: sha256(tmp_path / path) for path in integrity_v2.CODE},
              'parent_analysis_id': parent['analysis_id'], 'model_sha256': sha256(output / 'model.joblib'),
              'guardrails_sha256': sha256(output / 'guardrails.joblib'), 'policy': policy,
              'prior_test_seen': True, 'independent_test': False, 'base_model_refitted': False,
              'guards_fit_training_only': True, **scope}
    report = {'version': 'v2', 'policy': policy, 'parent_analysis_id': 'parent',
              'evaluation_kind': 'reused_sales_invoice_development_v2',
              'prior_test_seen': True, 'independent_test': False, 'real_precision': None, 'real_recall': None}
    controlled = {'target_definition': 'injected_change_present', 'prior_test_seen': True,
                  'independent_test': False, 'real_precision': None, 'real_recall': None}
    for name, value in [('freeze.json', frozen), ('report.json', report), ('controlled_report.json', controlled)]:
        (output / name).write_text(json.dumps(value), encoding='utf8')
    integrity_v2.register(tmp_path, output, parent_output, parent)
    return output, parent_output


def test_v2_binds_seen_parent_and_reused_base_bytes(tmp_path, monkeypatch):
    output, parent = fixture_run(tmp_path, monkeypatch)
    manifest = integrity_v2.verify_run(tmp_path, output)
    assert manifest['parent']['analysis_id'] == 'parent'
    (parent / 'manifest.json').write_text('{}')
    with pytest.raises(ValueError, match='parent changed'):
        integrity_v2.verify_run(tmp_path, output)


@pytest.mark.parametrize('scope', [
    {'prior_test_seen': False}, {'independent_test': True},
    {'base_model_refitted': True}, {'guards_fit_training_only': False},
])
def test_v2_rejects_incorrect_frozen_scope_even_if_locally_registered(tmp_path, monkeypatch, scope):
    output, _ = fixture_run(tmp_path, monkeypatch, **scope)
    with pytest.raises(ValueError, match='frozen evaluation scope'):
        integrity_v2.verify_run(tmp_path, output)
