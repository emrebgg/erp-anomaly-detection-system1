from itertools import permutations

import pandas as pd

from ledger_benchmark.core import build_features, canonical_lines
from ledger_benchmark.peers import build_peer_features, fit_peers


def _lines():
    rows = []
    # 16.60 + 3.15 - 19.75 is 0 or 1.3e-15 in floating point depending on the order of the terms.
    for posting_id, parts in [("e1", [("3400", 16.60, "D"), ("1576", 3.15, "D"), ("1600", 19.75, "C")]),
                              ("e2", [("1400", 34.18, "D"), ("8400", 28.72, "C"), ("1776", 5.46, "C")])]:
        for account, amount, side in parts:
            rows.append({"posting_id": posting_id, "document_date": "2023-03-01", "posting_date": "2023-03-01",
                         "entered_date": "2023-03-02 10:00:00", "gl_account": account, "amount": amount,
                         "cd_flag": side, "user": "u1", "tax_rate": 0.19, "ref_id": "0"})
    return pd.DataFrame(rows)


def test_canonical_lines_keep_entry_order_and_put_debits_and_larger_amounts_first():
    lines = _lines().iloc[[5, 2, 4, 0, 3, 1]]
    ordered = canonical_lines(lines)
    assert ordered.posting_id.tolist() == ["e2"] * 3 + ["e1"] * 3
    assert ordered.gl_account.tolist() == ["1400", "8400", "1776", "3400", "1576", "1600"]


def test_scoring_features_are_identical_for_every_line_order_after_canonical_ordering():
    lines = _lines()
    base, reference = build_features(lines, fit=True)
    peers = fit_peers(lines, minimum_support=1)
    peer = build_peer_features(lines, peers)
    for order in permutations(range(len(lines))):
        shuffled = canonical_lines(lines.iloc[list(order)])
        again, _ = build_features(shuffled, reference)
        pd.testing.assert_frame_equal(base, again.loc[base.index], check_exact=True)
        pd.testing.assert_frame_equal(peer, build_peer_features(shuffled, peers), check_exact=True)
