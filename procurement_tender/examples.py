from copy import deepcopy


def example():
    return {'format':'procurement_tender_v1','context':{'country':'TR','institution_type':'public_hospital',
        'procurement_scope':'included','scope_reference':'Örnek kapsam belgesi','audit_date':'2026-11-01','data_origin':'synthetic_demo'},
        'provider':'template','tenders':[{'id':'IHALE-ORNEK-1','procedure':'open','approval_date':'2026-10-01',
        'approval_reference':'ONAY-ORNEK-1','contract_date':'2026-10-04','contract_reference':'SOZLESME-ORNEK-1',
        'participant_count':2,'notifications_complete':True,'special_regime':'none_declared','complaint_status':'unknown',
        'notices':[{'recipient_id':'ISTEKLI-A','notice_date':'2026-10-02','reference':'TEBLIG-A'},
                   {'recipient_id':'ISTEKLI-B','notice_date':'2026-10-03','reference':'TEBLIG-B'}]}]}
