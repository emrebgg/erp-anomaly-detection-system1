"""Explicitly synthetic goods-tender commission metadata, never external ERP."""
from copy import deepcopy


def committee_examples(base):
    value = deepcopy(base)
    value['invoices'] = []
    value['payments'] = []
    value['orders'] = [dict(id='COMMITTEE-ORDER', buyer_id='DEMO-HOSPITAL', supplier_id='DEMO-SUPPLIER',
        date='2026-10-10', amount='10000.00', currency='TRY', method='open', status='active')]
    value['receipts'] = [dict(id='COMMITTEE-RECEIPT', order_id='COMMITTEE-ORDER', date='2026-10-14', accepted=True,
        committee_recorded=True, committee_appointed_count=4, committee_chair='no', committee_specialist='yes',
        committee_reserves='yes', committee_only_interim_inspectors='yes',
        committee_appointment_date='2026-10-13', committee_appointment_reference='DEMO-COMMISSION',
        committee_inspection_date='2026-10-14', committee_attending_count=1,
        committee_attendance_reference='DEMO-PHYSICAL-ATTENDANCE', committee_notice_date='2026-09-15',
        committee_notice_reference='DEMO-TENDER-NOTICE')]
    value['context'].update(acceptance_scope='included',
        acceptance_scope_reference='DEMO: açık ihale sonucu mal alımı sözleşmesi', data_origin='synthetic_demo')
    value['provider'] = 'template'
    return [{'id': 'committee_signals', 'title': 'Mal kabulü · komisyon kuruluşu ve fiilî katılım', 'payload': value}]
