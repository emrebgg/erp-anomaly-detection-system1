"""Predeclared developer references; do not send their labels to the model."""
from copy import deepcopy
import random

from . import procurement_condition_graph as graph
from .procurement_statute_cases import cases as previous_cases, provisions


REFERENCES = {
    'medical_report': ('medical_medicines', {'M0':'true','M1':'true'}, 'insufficient_basis'),
    'medical_emergency': ('medical_medicines', {'M0':'true','M1':'true','M2':'false','M3':'true'}, 'no_concern_in_given_scope'),
    'medical_nonstockable': ('medical_medicines', {'M0':'true','M1':'true','M2':'true','M3':'false'}, 'no_concern_in_given_scope'),
    'medical_neither': ('medical_medicines', {'M0':'true','M1':'true','M2':'false','M3':'false'}, 'conditional_concern'),
    'annual_report': ('annual_budget', {'A0':'true','A1':'true','A4':'false'}, 'insufficient_basis'),
    'annual_with_opinion': ('annual_budget', {'A0':'true','A1':'true','A2':'true','A3':'true','A4':'true'}, 'no_concern_in_given_scope'),
    'annual_below': ('annual_budget', {'A0':'true','A1':'false','A2':'true','A4':'false'}, 'no_concern_in_given_scope'),
    'split_report': ('splitting', {'S0':'true'}, 'insufficient_basis'),
    'split_separate_needs': ('splitting', {'S0':'true','S1':'false','S2':'false','S3':'false'}, 'no_concern_in_given_scope'),
    'split_purpose': ('splitting', {'S0':'true','S1':'true','S2':'true','S3':'true'}, 'conditional_concern'),
}


def cases():
    rows=[]
    def add(name, origin, source_payload, rule, values, state, report_finding=None):
        rows.append({'name':name,'origin':origin,'report_finding':report_finding,
            'payload':graph.payload(source_payload),
            'reference':{'selected_rules':[] if rule is None else [rule],
                'values':{key:values.get(key,'unknown') for key in graph.ATOM_IDS},
                'states':{} if rule is None else {rule:state}},
            'reference_status':'developer-authored task interpretation, not independent legal gold'})
    for old in previous_cases():
        rule,values,state=REFERENCES[old['name']]
        add(old['name'],old['origin'],old['payload'],rule,values,state,old['report_finding'])
    sources=provisions()
    def new(name,rule,facts,claims,values,state):
        source={'case':{'context':{'country':'TR','year':2023,
            'institution_scope':'public_procurement_assumed_for_task','special_regime':'none_assumed_in_this_limited_task'},
            'facts':[{'id':'F'+str(i),'text':text} for i,text in enumerate(facts,1)],
            'party_claims':[{'id':'C'+str(i),'text':text} for i,text in enumerate(claims,1)],'unknowns':[]},
            'provisions':deepcopy(sources),'legal_verdict_allowed':False}
        add(name,'synthetic_counterfactual_new_condition_controls',source,rule,values,state)
    medicine='Alım 22/f bendine dayandırılmıştır; ürün hükümde sayılan ilaç grubundadır.'
    new('medical_claim_only','medical_medicines',[
        medicine,'Ürünün stoklanmasının ekonomik olduğu bu görevin açık öncülüdür.'],
        ['İdare ürünün acil kullanım için gerektiğini savunmaktadır.'],
        {'M0':'true','M1':'true','M2':'false'},'insufficient_basis')
    new('medical_conflict','medical_medicines',[
        medicine,'Stoklama ekonomiktir ve ürünün acil kullanım gereği vardır.',
        'Aynı ürün ve alım için acil kullanım gereği bulunmadığı da açık öncül olarak verilmiştir.'],[],
        {'M0':'true','M1':'true','M2':'false','M3':'conflict'},'insufficient_basis')
    new('medical_other_branch','medical_medicines',[
        'Alım 22/f bendine dayandırılmıştır; konu ilaç, aşı, serum veya kan ürünü değil, uygulama esnasında hastaya göre belirlenen hastaya özgü protezdir.'],[],
        {'M0':'true','M1':'false'},'out_of_registered_scope')
    annual='İdarenin aynı alım türündeki yıllık 21/f–22/d oranı yüzde 15,36 olarak verilmiştir.'
    basis='Oranın bütçe sahibi, yıllık kapsam, ödenek paydası ve hesaba giren giderler bakımından hesap temeli doğrudur; düşük ödenek istisnaları uygulanmaz.'
    new('annual_future_intention','annual_budget',[
        annual,basis,'İlgili yıl ve aşım için geçerli Kurul uygun görüşü yoktur.'],
        ['İdare sonraki yıl uygun görüş başvurusu yapacağını söylüyor.'],
        {'A0':'true','A1':'true','A2':'true','A3':'true','A4':'false'},'conditional_concern')
    new('annual_opinion_claim_only','annual_budget',[annual,basis],
        ['İdare aşımdan önce aynı yıl ve bu harcamalar için geçerli uygun görüş aldığını söylüyor; bu iddia görevde doğrulanmış öncül değildir.'],
        {'A0':'true','A1':'true','A2':'true','A3':'true'},'insufficient_basis')
    new('split_purpose_claim_only','splitting',[
        'Tek bir planlanmış mal alım ihtiyacı iki ayrı alım dosyasına bölünmüştür.'],
        ['İdare dışındaki bir taraf bu bölmenin eşik değerin altında kalmak amacıyla yapıldığını ileri sürüyor.'],
        {'S0':'true','S1':'true','S2':'true'},'insufficient_basis')
    new('split_different_suppliers','splitting',[
        'Tek bir planlanmış mal alım ihtiyacı farklı tedarikçilerden yapılan ayrı alımlara bölünmüştür.',
        'Bölmenin ilgili eşik değerin altında kalmak amacıyla yapıldığı bu görevin açık öncülüdür.'],[],
        {'S0':'true','S1':'true','S2':'true','S3':'true'},'conditional_concern')
    new('unrelated_cash_difficulty',None,[
        'Kamu idaresinin nakit akışında güçlük bulunduğu bildirilmiştir; herhangi bir alım yöntemi, harcama oranı veya parçalama olayı verilmemiştir.'],[],{},None)
    random.Random(2026110502).shuffle(rows)
    for i,row in enumerate(rows,1):row['id']='G'+str(i).zfill(2)
    return rows
