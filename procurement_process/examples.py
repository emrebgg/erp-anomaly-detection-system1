"""Explicit synthetic ERP histories; no real-institution performance labels."""
from datetime import date, timedelta
from copy import deepcopy


def empty(audit):
    return {'context': {'country':'TR','institution_type':'public_hospital','procurement_scope':'included',
                       'budget_scope':'included','acceptance_scope':'included','scope_reference':'SYNTHETIC kurum kapsamı',
                       'acceptance_scope_reference':'SYNTHETIC mal alımı','audit_date':audit,'data_origin':'synthetic_demo'},
            'orders':[],'invoices':[],'payments':[],'receipts':[],'receipts_complete':True,'payments_complete':True,'provider':'template'}


def add(body, identity, on, n=1, gap=2, split=False):
    on=date.fromisoformat(on)
    body['orders'].append({'id':identity,'buyer_id':'SYNTHETIC-HOSPITAL','supplier_id':'SYNTHETIC-SUPPLIER',
        'date':str(on),'amount':f'{n*100}.00','currency':'TRY','method':'open','status':'active'})
    for i in range(n):
        inv=f'{identity}-INV-{i}'
        body['receipts'].append({'id':f'{identity}-R-{i}','order_id':identity,'date':str(on+timedelta(days=1+i%2)),'accepted':True})
        body['invoices'].append({'id':inv,'order_id':identity,'buyer_id':'SYNTHETIC-HOSPITAL','supplier_id':'SYNTHETIC-SUPPLIER',
            'invoice_no':f'{identity}-BILL-{i}','date':str(on+timedelta(days=1+gap)),'amount':'100.00','currency':'TRY','status':'issued'})
        for p in range(2 if split else 1):
            body['payments'].append({'id':f'{identity}-P-{i}-{p}','invoice_id':inv,'date':str(on+timedelta(days=3+gap)),
                'amount':'50.00' if split else '100.00','currency':'TRY','bank_reference':f'{identity}-BANK-{i}-{p}',
                'status':'completed','kind':'settlement'})


def demo():
    reference=empty('2025-12-31')
    for i in range(30): add(reference,f'TRAIN-{i:02d}',str(date(2025,1,1)+timedelta(days=i*2)),n=1+i%2,gap=1+i%3)
    for i in range(20): add(reference,f'CAL-{i:02d}',str(date(2025,6,1)+timedelta(days=i*2)),n=1+i%2,gap=1+i%3)
    target=empty('2026-11-01')
    add(target,'CURRENT-ORDINARY','2026-10-02',n=1,gap=2)
    add(target,'CURRENT-SLOW-REPEAT','2026-10-01',n=5,gap=21,split=True)
    return {'target':deepcopy(target),'options':{'reference':reference,'calibration_start':'2025-05-01',
        'order_before_invoice':True,'acceptance_before_settlement':True,'invoice_before_settlement':True},
        'synthetic':True,'independent_performance_measurement':False}
