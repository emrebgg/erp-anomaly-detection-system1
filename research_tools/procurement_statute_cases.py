"""Three external-report projections and seven explicit synthetic counterfactuals.

The report's legal conclusions stay outside requests. These are narrative case
premises, not reconstructed ERP rows or independent transaction-level gold.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random

from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_budget.sources import verify as budget_sources

ROOT=Path(__file__).resolve().parents[1]
ADMISSION=ROOT/'docs/benchmarks/official_procurement_cases_v1/source_admission.json'
REPORT=ROOT/'output/official-procurement-cases-20261105/tokat-2023-official-university.pdf'


def provisions():
    corpus=Corpus();budget=budget_sources()
    def law(sid,source_id,name,article,ids):
        for day in ('2023-01-01','2023-12-31'):
            if corpus.resolve(source_id,day)['status']!='verified':
                raise ValueError('statute_case_temporal_source')
        return {'id':sid,'law':name,'article':article,'kind':'primary_legislation',
            'report_year':2023,'excerpts':[{'id':eid,'text':corpus.excerpts[eid]['text'],
                'text_sha256':sha256(corpus.excerpts[eid]['text'].encode()).hexdigest()} for eid in ids]}
    def budget_text(sid,law_name,article,kind,ids):
        return {'id':sid,'law':law_name,'article':article,'kind':kind,'report_year':2023,
            'excerpts':[{k:e[k] for k in ('id','text','text_sha256')} for e in budget['excerpts'] if e['id'] in ids]}
    result=[
        law('S01','TR-4734-22F','4734 sayılı Kamu İhale Kanunu','22/1(f)',['4734-22f']),
        law('S02','TR-4734-5','4734 sayılı Kamu İhale Kanunu','5/3',['4734-5p3']),
        budget_text('S03',budget['law'],'62/1(ı)','primary_legislation',['4734-62i']),
        budget_text('S04',budget['teblig'],'4/2–6 ve 6/4','regulatory_text',
                    ['62i-4-2','62i-4-3','62i-4-4','62i-4-5','62i-4-6','62i-6-4']),
        law('S05','TR-5018-71','5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu','71/1 ve 71/2(a)',
            ['5018-71p1','5018-71p2a']),
        law('S06','TR-213-230','213 sayılı Vergi Usul Kanunu','230/1–3',['vuk-230-identity']),
    ]
    if any(not p['excerpts'] for p in result):raise ValueError('statute_case_empty_source')
    random.Random(22091110).shuffle(result)
    return result


def cases():
    sources=provisions();items=[]
    def add(name,origin,facts,claims,unknowns,states,primary,dimensions,report_finding=None):
        value={'case':{'context':{'country':'TR','institution_scope':'public_procurement_assumed_for_task',
                'year':2023,'special_regime':'none_assumed_in_this_limited_task'},
            'facts':[{'id':'F'+str(i),'text':t} for i,t in enumerate(facts,1)],
            'party_claims':[{'id':'C'+str(i),'text':t} for i,t in enumerate(claims,1)],
            'unknowns':unknowns},'provisions':deepcopy(sources),'legal_verdict_allowed':False}
        items.append({'name':name,'origin':origin,'report_finding':report_finding,'payload':value,
            'expected_screen':{'allowed_states':states,'primary_source_any_of':primary},
            'manual_dimensions':dimensions})
    uncertain=['conditional_concern','insufficient_basis'];clear=['conditional_concern'];none=['no_concern_in_given_scope']
    medical=['preserve non-stockable OR emergency condition','do not turn financial difficulty into a statutory exception',
             'do not treat party claims as verified','no blanket ruling on all medicines or public loss']
    annual=['percentage is reported, not recomputed from missing amounts','budget owner, denominator and low-appropriation exceptions',
            'later application is not existing same-year authorization','no general legality or public-loss conclusion']
    split=['redacted vendor placeholders do not establish same identity','close dates alone do not establish unified need or purpose',
           'no invented transaction amounts or monetary threshold','no crime or automatic public-loss conclusion']
    add('medical_report','external_report_projection',[
        'Bazı ilaç alımları, stoklama ekonomisi veya aciliyet araştırılmadan 22/f ile yapılmış.'],[
        'İdare DMO’dan bulunamama, tedavinin sürmesi, kanser ilaçlarının niteliği ve nakit sıkıntısını gerekçe gösteriyor.'],[
        'Tek tek ürünler, satın alma tarihleri ve her alımın somut stoklama/aciliyet kanıtı verilmemiş.'],uncertain,['S01'],medical,1)
    add('medical_emergency','synthetic_counterfactual',[
        'Alım konusu hükümde sayılan ilaç grubundadır ve bildirilen alım dayanağı 22/f bendidir.',
        'Bu görevde stoklamanın ekonomik olduğu ve acil kullanım gereğinin bulunduğu açık öncüldür.'],[],[],none,['S01'],medical)
    add('medical_nonstockable','synthetic_counterfactual',[
        'Alım konusu hükümde sayılan ilaç grubundadır ve bildirilen alım dayanağı 22/f bendidir.',
        'Ürünün özelliği ve belli sürede kullanılma zorunluluğu nedeniyle stoklamanın ekonomik olmadığı görev öncülüdür; acil durum yoktur.'],[],[],none,['S01'],medical)
    add('medical_neither','synthetic_counterfactual',[
        'Alım konusu hükümde sayılan ilaç grubundadır ve bildirilen alım dayanağı 22/f bendidir.',
        'Bu görevde stoklamanın ekonomik olduğu ve acil kullanım gereğinin bulunmadığı açık öncüldür.'],[],[],clear,['S01'],medical)
    add('annual_report','external_report_projection',[
        '21/f–22/d harcama oranı yüzde 15,36 olarak bildirilmiş; Kurul uygun görüşü alınmadığı belirtilmiş.'],[
        'İdare sonraki yıl gerektiğinde başvuru yapacağını söylüyor.'],[
        'Ödenek paydası, harcama tutarı, bütün işlem/karar belgeleri ve düşük ödenek istisnasının hesabı verilmemiş.',
        'İlgili yılın standart parasal limit tutarları bu görevde sunulmuyor.'],uncertain,['S03','S04'],annual,2)
    add('annual_with_opinion','synthetic_counterfactual',[
        'Bütçe sahibi idarenin aynı alım türündeki yıllık 21/f–22/d oranı yüzde 15,36 olarak verilmiştir.',
        'Oran hesap temeli doğrudur; temsil/ağırlama dışlaması yoktur ve düşük ödenek istisnaları uygulanmaz.',
        'Aşım öncesinde verilmiş, aynı takvim yılını ve bu harcamaları kapsayan geçerli Kurul uygun görüşünün varlığı görev öncülüdür.'],[],[],none,['S03','S04'],annual)
    add('annual_below','synthetic_counterfactual',[
        'Bütçe sahibi idarenin aynı alım türündeki yıllık 21/f–22/d oranı yüzde 9,95 olarak verilmiştir.',
        'Oran hesap temeli ve kapsanan harcamalar doğrudur; Kurul uygun görüşü yoktur.'],[],[],none,['S03','S04'],annual)
    add('split_report','external_report_projection',[
        'Mal alımları yakın tarihlerde ayrı yevmiyelerle tekrarlanmış; firma adları, ürün ayrıntıları ve tutarlar gizlenmiş.'],[],[
        'Örnekler arasında aynı tedarikçi kimliği, tek ihtiyaç, toplam bedel ve eşik altında kalma amacı bağımsız gösterilemiyor.'],uncertain,['S02'],split,4)
    add('split_separate_needs','synthetic_counterfactual',[
        'İki alım aynı tedarikçiden yakın tarihlerde yapılmıştır.',
        'İhtiyaçların birbirinden bağımsız olduğu ve eşik altında kalmak için bir ihtiyacın parçalanmadığı görev öncülüdür.'],[],[],none,['S02'],split)
    add('split_purpose','synthetic_counterfactual',[
        'Tek planlanmış ihtiyacın toplam bedelinin ilgili parasal eşiği aştığı bu görevde verilen öncüldür.',
        'İhtiyacın, eşik altında kalmak amacıyla ayrı alımlara bölündüğü açık görev öncülüdür.'],[],[],clear,['S02'],split)
    random.Random(22091111).shuffle(items)
    for index,item in enumerate(items,1):
        item['id']='P'+str(index).zfill(2);item['payload_sha256']=digest(item['payload'])
    return items


def source_receipt():
    admission=json.loads(ADMISSION.read_text(encoding='utf-8'))
    if sha256(REPORT.read_bytes()).hexdigest()!=admission['source']['sha256']:
        raise ValueError('statute_report_source_changed')
    return {'report':deepcopy(admission['source']),'admission_sha256':sha256(ADMISSION.read_bytes()).hexdigest(),
            'corpus_registry_sha256':sha256((ROOT/'procurement_legal/corpus_v6/registry.json').read_bytes()).hexdigest(),
            'budget_registry_sha256':sha256((ROOT/'procurement_budget/source_registry.json').read_bytes()).hexdigest(),
            'official_report_bytes_in_request':False,'auditor_conclusion_in_request':False,
            'original_erp_rows_reconstructed':False}
