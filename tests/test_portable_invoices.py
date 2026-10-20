from pathlib import Path
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from portable_invoices import adapters, core, features, pipeline, schema


def sample():
    return [{'record_id': f'r{i}', 'observed_at': f'2025-01-{i+1:02d}T10:00:00Z', 'buyer_id': 'buyer',
             'supplier_id': 'seller', 'currency': 'USD', 'amount': str(100 + i), 'payment_terms_days': 30}
            for i in range(5)]


def test_schema_rejects_labels_duplicate_ids_missing_units_and_invalid_money():
    row = sample()[0]
    for key in ['fraud_injected', 'failure_type', 'expected_answer', 'supplier_category']:
        with pytest.raises(ValidationError):
            schema.InvoiceEvent.model_validate({**row, key: 1})
    for bad in [0, -1, 'NaN', 'Infinity', True]:
        with pytest.raises(ValidationError):
            schema.InvoiceEvent.model_validate({**row, 'amount': bad})
    with pytest.raises(ValidationError):
        schema.InvoiceEvent.model_validate({k: v for k, v in row.items() if k != 'currency'})
    with pytest.raises(ValidationError):
        schema.InvoiceEvent.model_validate({**row, 'observed_at': '2025-01-01T10:00:00'})
    with pytest.raises(ValidationError):
        schema.ScoreRequest(events=[row, row])


def test_common_features_are_money_unit_and_identity_invariant():
    rows = sample()
    expected = features.build(schema.frame(rows))
    shifted = deepcopy(rows)
    for row in shifted:
        row['record_id'] += '_new'
        row['buyer_id'], row['supplier_id'] = 'different_buyer', 'different_seller'
        row['amount'] = str(float(row['amount']) * 1000000)
    actual = features.build(schema.frame(shifted))
    assert len(expected.columns) == 41
    np.testing.assert_allclose(actual.to_numpy(), expected.to_numpy(), rtol=1e-10, atol=1e-10)
    assert not any('bank' in c or 'country' in c or 'category' in c for c in expected)


def test_currency_isolation_and_missing_terms_preserved():
    rows = sample()[:3]
    rows[1]['currency'] = 'EUR'
    rows[2]['payment_terms_days'] = None
    x = features.build(schema.frame(rows))
    assert x.buyer_history_count.tolist() == [0., 0., 1.]
    assert x.edge_history_count.tolist() == [0., 0., 1.]
    assert x.payment_terms_missing.tolist() == [0., 0., 1.]
    assert x.closest7_terms_known.iloc[2] == 0
    assert x.buyer_age_days.iloc[2] == 2


def test_history_never_uses_future_or_same_timestamp_rows():
    rows = sample()
    prefix = features.build(schema.frame(rows[:3]))
    full = features.build(schema.frame(rows))
    np.testing.assert_array_equal(prefix, full.iloc[:3])
    rows[1]['observed_at'] = rows[0]['observed_at']
    rows[1]['amount'] = rows[0]['amount']
    x = features.build(schema.frame(rows))
    assert x.edge_history_count.iloc[:2].tolist() == [0., 0.]
    assert x.near7_count.iloc[:2].tolist() == [0., 0.]
    reversed_x = features.build(schema.frame(list(reversed(rows)))).loc[x.index]
    np.testing.assert_allclose(x, reversed_x)


def test_adapters_ignore_target_metadata_and_do_not_invent_vendor_fields():
    raw = pd.DataFrame({'transaction_id': ['a'], 'timestamp': [1704067200], 'buyer_id': ['b'], 'supplier_id': ['s'],
                        'amount': [100], 'payment_terms_days': [30], 'fraud_injected': [1], 'fraud_topology': ['T1']})
    first = adapters.synb2b(raw)
    raw['fraud_injected'], raw['fraud_topology'] = 0, 'T5'
    pd.testing.assert_frame_equal(first, adapters.synb2b(raw))
    invoice = pd.DataFrame({'invoice_id': ['i'], 'created_at': ['2025-01-01T08:00:00'], 'vendor_id': ['v'],
        'currency': ['EUR'], 'invoice_total': ['100'], 'payment_terms': ['NET45'], 'country': ['ZZ'],
        'vendor_type': ['company'], 'bank_account_token': ['future_bank'], 'failure_type': ['F01']})
    converted, rejected = adapters.finrca(invoice, 'tenant')
    assert not rejected and converted.payment_terms_days.iloc[0] == 45
    assert converted.buyer_id.iloc[0] == 'tenant' and list(converted) == schema.FIELDS
    invoice['invoice_total'] = '-5'
    # No valid positives is an error, not a silent empty success.
    with pytest.raises(ValueError):
        adapters.finrca(invoice, 'tenant')


def test_net_terms_parser_does_not_guess_unknown_agreements():
    assert schema.terms('NET30') == 30 and schema.terms('Net 45') == 45
    assert schema.terms('DUE_ON_RECEIPT') == 0
    assert schema.terms('2%10 unknown') is None


def test_no_refit_or_target_generation_without_freeze(tmp_path):
    with pytest.raises(FileNotFoundError, match='plan.json|freeze.json'):
        pipeline.generate(tmp_path)
    folder = tmp_path / 'outputs' / core.VERSION
    folder.mkdir(parents=True)
    (folder / 'freeze.json').write_text('{}')
    with pytest.raises(FileExistsError, match='No refitting'):
        pipeline.train(tmp_path)


def test_published_registration_binds_features_and_single_source_only_fit():
    root = Path(__file__).resolve().parents[1]
    path = root / 'docs/benchmarks' / core.VERSION / 'plan.json'
    if not path.exists():
        pytest.skip('Portable registration not published yet')
    record = pipeline.read(path)
    pipeline.unchanged(root, record)
    assert record['features'] == features.COLUMNS
    assert record['source_test_seeds'] == core.SOURCE_TEST_SEEDS
    assert not set(core.TARGET_SEEDS).intersection(core.SOURCE_TEST_SEEDS)
