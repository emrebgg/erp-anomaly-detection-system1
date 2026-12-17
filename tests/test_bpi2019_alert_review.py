"""Review rubric for the real BPI 2019 alert sample (docs/GERCEK_VERI_2026-12-17.md §3)."""
from research_tools.bpi2019_alert_review import review


def alert(kind, *acts):
    return {'type': kind, 'trace': [['2018-01-01', a, 1.0] for a in acts]}


def test_cancelled_invoice_clearing_is_legitimate_process():
    a = alert('overpayment', 'Create Purchase Order Item', 'Record Invoice Receipt', 'Cancel Invoice Receipt',
              'Record Invoice Receipt', 'Clear Invoice', 'Clear Invoice')
    assert review(a)[0] == 'mesru_surec'


def test_unexplained_extra_clearing_stays_undecided():
    a = alert('overpayment', 'Create Purchase Order Item', 'Record Invoice Receipt', 'Clear Invoice', 'Clear Invoice')
    assert review(a)[0] == 'belirsiz'


def test_payment_before_goods_receipt_and_missing_receipt():
    early = alert('payment_before_acceptance', 'Create Purchase Order Item', 'Record Invoice Receipt', 'Clear Invoice',
                  'Record Goods Receipt')
    missing = alert('payment_before_acceptance', 'Create Purchase Order Item', 'Record Invoice Receipt', 'Clear Invoice')
    assert review(early)[0] == 'gercek_anomali' and review(missing)[0] == 'belge_eksikligi'
