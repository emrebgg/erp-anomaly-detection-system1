"""Fictional uploads for the real intake path; never institution accuracy data."""
import argparse
from copy import deepcopy
from datetime import date, datetime, timedelta
import json
from pathlib import Path

from openpyxl import load_workbook
from procurement_legal.imports import CONTEXT_ROWS, HEADERS, SHEETS


def empty(audit):
    return {'context':{'country':'TR','institution_type':'public_entity','procurement_scope':'included',
        'budget_scope':'included','acceptance_scope':'unknown','scope_reference':'TEST BEYANI: bütünüyle sentetik aktarım kabulü',
        'acceptance_scope_reference':'','audit_date':audit,'data_origin':'user_supplied'},
        'orders':[],'invoices':[],'payments':[],'receipts':[],
        'receipts_complete':True,'payments_complete':True,'provider':'template',
        'exception_note':'E2E SENTETİK TEST: gerçek kurum kaydı veya bağımsız başarı ölçümü değildir.'}


def add(body,identity,on,n=1,gap=2,split=False):
    on=date.fromisoformat(on)
    body['orders'].append({'id':identity,'buyer_id':'TEST-UPLOAD-ALICI','supplier_id':'TEST-UPLOAD-TEDARIK',
        'date':str(on),'amount':f'{100*n}.00','currency':'TRY','method':'open','status':'active'})
    for i in range(n):
        invoice=f'{identity}-INV-{i}'
        body['invoices'].append({'id':invoice,'order_id':identity,'buyer_id':'TEST-UPLOAD-ALICI','supplier_id':'TEST-UPLOAD-TEDARIK',
            'invoice_no':f'{identity}-BELGE-{i}','date':str(on+timedelta(days=gap+1)),'amount':'100.00','currency':'TRY','status':'issued'})
        body['receipts'].append({'id':f'{identity}-R-{i}','order_id':identity,'date':str(on+timedelta(days=1+i%2)),'accepted':True})
        for p in range(2 if split else 1):
            body['payments'].append({'id':f'{identity}-P-{i}-{p}','invoice_id':invoice,'date':str(on+timedelta(days=gap+3)),
                'amount':'50.00' if split else '100.00','currency':'TRY','bank_reference':f'{identity}-BANK-{i}-{p}','status':'completed','kind':'settlement'})


def cases():
    history=empty('2025-12-31')
    for i in range(30):add(history,f'TEST-TRAIN-{i:02d}',str(date(2025,1,1)+timedelta(days=2*i)),n=1+i%2,gap=1+i%3)
    for i in range(20):add(history,f'TEST-CAL-{i:02d}',str(date(2025,6,1)+timedelta(days=2*i)),n=1+i%2,gap=1+i%3)
    current=empty('2026-11-01')
    add(current,'UPLOAD-ORDINARY','2026-10-02')
    add(current,'UPLOAD-LONG','2026-10-01',n=5,gap=21,split=True)
    add(current,'UPLOAD-OVER','2026-10-04')
    current['receipts'][-1]['date']='2026-10-15'
    extra=deepcopy(current['payments'][-1]);extra.update(id='UPLOAD-OVER-EXTRA',bank_reference='UPLOAD-OVER-EXTRA-BANK')
    current['payments'].append(extra)
    invalid=deepcopy(current);del invalid['payments'][-1]['status']
    return {'current':current,'history':history,'invalid':invalid,'spec':{'synthetic':True,'independent_performance_measurement':False,
        'origin_field_exercises_upload_path':'user_supplied','calibration_start':'2025-05-01',
        'overpayment_invoice':'UPLOAD-OVER-INV-0','invoice_amount':'100.00','paid_amount':'200.00',
        'long_process':'UPLOAD-LONG','acceptance_to_invoice_wait_days':20,'late_acceptance_order':'UPLOAD-OVER'}}


def excel(body,path):
    template=Path(__file__).resolve().parents[1]/'procurement_legal/templates/satin-alma-sablonu.xlsx'
    workbook=load_workbook(template)
    usage=workbook['Kullanim']
    for index,(key,_,default,_) in enumerate(CONTEXT_ROWS,9):
        usage.cell(index,2,body.get(key,body['context'].get(key,default)))
    for name,(table,_,columns) in SHEETS.items():
        sheet=workbook[name]
        if sheet.max_row>1:sheet.delete_rows(2,sheet.max_row-1)
        for cell in sheet[1]:cell.value=None
        for col,key in enumerate(columns,1):sheet.cell(1,col,HEADERS.get(key,key))
        for row,record in enumerate(body.get(table,[]),2):
            for col,key in enumerate(columns,1):
                value=record.get(key)
                if key=='date' and value:value=datetime.combine(date.fromisoformat(value),datetime.min.time())
                elif key=='amount' and value:value=float(value)
                sheet.cell(row,col,value)
    workbook.save(path);workbook.close()


def write(folder):
    folder.mkdir(parents=True,exist_ok=True);values=cases()
    for name in ('current','history','invalid'):
        (folder/(name+'.json')).write_text(json.dumps(values[name],ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for name in ('current','history'):excel(values[name],folder/(name+'.xlsx'))
    (folder/'spec.json').write_text(json.dumps(values['spec'],ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return {'folder':str(folder.resolve()),'synthetic':True,'files':6}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path)
    print(json.dumps(write(parser.parse_args().folder),ensure_ascii=False))
