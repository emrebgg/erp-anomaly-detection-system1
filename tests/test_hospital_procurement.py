"""The NHS pilot must not turn incomplete/unlabelled award notices into fraud findings."""
import copy

from general_benchmark.hospital import normalized_awards, score_awards


def release(status='active', amount=100, date='2025-01-01', buyer='Example Hospital NHS Trust'):
    return {'id': 'release-1', 'ocid': 'ocds-example', 'date': date,
        'buyer': {'name': buyer, 'id': 'hospital'},
        'tender': {'title': 'Medical supplies', 'classification': {'id': '33100000'}, 'procurementMethod': 'open'},
        'awards': [{'id': 'award-1', 'status': status, 'value': {'amount': amount, 'currency': 'GBP'}}]}


def test_latest_cancellation_does_not_retain_earlier_active_award():
    before, after = release(), release(status='cancelled', date='2025-01-02')
    assert normalized_awards([after, before])[0] == []


def test_latest_invalid_value_cannot_silently_use_older_value():
    assert normalized_awards([release(), release(amount=None, date='2025-01-02')])[0] == []


def test_non_nhs_buyer_and_boolean_amount_are_excluded():
    assert normalized_awards([release(buyer='Example Council'), release(amount=True)])[0] == []


def test_awards_are_unique_not_fraud_labels_or_invoices():
    rows, _ = normalized_awards([release(), release(amount=200, date='2025-01-02')])
    assert len(rows) == 1 and rows[0]['award_amount'] == 200
    assert rows[0]['label'] is None
    assert rows[0]['source_url'].endswith('/Published/OCDS/Record/ocds-example')


def test_small_missing_and_cross_currency_peers_not_mixed():
    row = normalized_awards([release()])[0][0]
    rows = [{**row, 'id': str(i), 'award_amount': i + 1} for i in range(19)]
    rows += [{**row, 'id': 'usd' + str(i), 'currency': 'USD', 'award_amount': i + 1} for i in range(19)]
    rows += [{**row, 'id': 'no_method', 'procurement_method': None}]
    assert score_awards(rows) == ([], [])


def test_outlier_queue_preserves_label_unknown_and_source_without_mutating_rows():
    row = normalized_awards([release()])[0][0]
    rows = [{**row, 'id': str(i), 'award_amount': 100 + i} for i in range(39)]
    rows.append({**row, 'id': 'large', 'award_amount': 1e12})
    original = copy.deepcopy(rows)
    scored, candidates = score_awards(rows)
    assert len(scored) == 40 and candidates[0]['id'] == 'large'
    assert candidates[0]['label'] is None and len(candidates) <= 2
    assert rows == original
