"""Prepare attributed, label-separated inputs from pinned local source files.

No predictions are stored. Original labels are written to a separate hash-bound
file and are never fields in the live detector's input. Reuses research loaders.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
import gzip
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

import pandas as pd
import numpy as np

from procurement_desktop.dataset_library.registry import digest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/dataset_library'
INDEX = ROOT / 'procurement_desktop/datasets/library/catalog.json'
ENTRIES = []
ERPSIM_BENIGN=frozenset({'NonFraud','Mass_Discount','Individual_Discount','Scrap'})


def erpsim_label(value):
    if not isinstance(value,str) or not value.strip():raise ValueError('Eksik ERPsim yayıncı etiketi.')
    return value.strip() not in ERPSIM_BENIGN


def sha(path):
    with path.open('rb') as stream: return file_digest(stream, 'sha256').hexdigest()


def clean(value):
    if isinstance(value, dict): return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, list): return [clean(v) for v in value]
    if pd.isna(value): return None
    if hasattr(value, 'item'): value = value.item()
    return int(value) if isinstance(value, float) and value.is_integer() else value


def record(table, identity, values):
    return {'id': f'{table}:{identity}', 'table': table, 'values': clean(values)}


def event(identity, activity, timestamp, record_id):
    return {'id': identity, 'activity': activity, 'timestamp': str(timestamp), 'record_id': record_id}


def case(identity, group, values, records, events=None):
    return {'id': str(identity), 'group_id': str(group), 'values': clean(values), 'records': records, 'events': events or []}


def write(identity, name, family, kind, url, license_name, cases, files, numeric=(), categories=(),
          labels=None, module=None, scope='unknown', note='', checks=(), redistributable=True, learning=None, split_mode=None):
    if not cases or len({c['id'] for c in cases}) != len(cases): raise ValueError('Empty/duplicate cases: ' + identity)
    OUT.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(clean({'cases': cases}), ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    if len(raw) > 160 * 1024 * 1024: raise ValueError('Input exceeds runtime bound: ' + identity)
    compressed = gzip.compress(raw, compresslevel=6, mtime=0)
    filename = identity + '.json.gz'
    (OUT / filename).write_bytes(compressed)
    entry = {'id': identity, 'name': name, 'family_id': family, 'kind': kind, 'source_url': url,
             'license': license_name, 'input_file': filename, 'input_sha256': sha256(compressed).hexdigest(),
             'cases': len(cases), 'source_records': sum(len(c.get('records', [])) or sum(len(v) for v in c.get('input',{}).values() if isinstance(v,list)) for c in cases),
             'events': sum(len(c.get('events', [])) for c in cases),
             'numeric_fields': list(numeric), 'categorical_fields': list(categories), 'checks': list(checks),
             'module': module, 'legal_scope': scope, 'selection': note or 'Belirtilen kaynak dosyalarındaki bütün kayıtlar.',
             'source_files': [{'path': str(p.relative_to(ROOT)).replace('\\', '/'), 'sha256': sha(p)} for p in files],
             'transformations': 'Alanlar aşağıdaki giriş şemasına eşlenir; özgün kimlikler ve seçili alan değerleri kayıt kanıtında korunur. Sonuç/prediksiyon saklanmaz. Etiketler ayrı dosyadadır.',
             'labels_available': labels is not None, 'independent_holdout': False}
    entry['redistributable'] = redistributable
    if split_mode: entry['split_mode'] = split_mode
    if learning: entry['learning'] = learning
    if labels is not None:
        entry['label_counts']={'positive':sum(v is True for v in labels.values()),'negative':sum(v is False for v in labels.values()),'unknown':sum(v is None for v in labels.values())}
        label_file = identity + '.labels.json.gz'
        label_bytes = gzip.compress(json.dumps(clean(labels), separators=(',', ':')).encode(), mtime=0)
        (OUT / label_file).write_bytes(label_bytes)
        entry.update(labels_file=label_file, labels_sha256=sha256(label_bytes).hexdigest())
    ENTRIES.append(entry)
    (OUT / (identity + '.spec.json')).write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'id': identity, 'cases': len(cases), 'records': entry['source_records'], 'bytes': len(compressed)}), flush=True)


def synb2b():
    from invoice_benchmark.source import obtain, SOURCE_PAGE
    path = obtain(ROOT)
    # obtain returns the pinned path; publishing labels never enter these fields.
    if not isinstance(path, Path): path = ROOT / 'data/synb2b/raw/synb2b_fraud.parquet'
    df = pd.read_parquet(path)
    fields = ['transaction_id', 'invoice_id', 'datetime_utc', 'buyer_id', 'supplier_id', 'amount',
              'payment_terms_days', 'supplier_bank_account', 'supplier_category', 'buyer_country', 'supplier_age_days']
    # Complete buyer-group context is local to one partition. It never fits a
    # reference across development/evaluation groups and never reads labels.
    local=pd.DataFrame(index=df.index)
    local['buyer_invoice_repetitions']=df.groupby(['buyer_id','invoice_id'])['transaction_id'].transform('size')
    local['buyer_amount_repetitions']=df.groupby(['buyer_id','amount'])['transaction_id'].transform('size')
    local['buyer_bank_supplier_count']=df.groupby(['buyer_id','supplier_bank_account'])['supplier_id'].transform('nunique')
    local['buyer_supplier_bank_count']=df.groupby(['buyer_id','supplier_id'])['supplier_bank_account'].transform('nunique')
    local['buyer_supplier_transaction_count']=df.groupby(['buyer_id','supplier_id'])['transaction_id'].transform('size')
    local['buyer_supplier_amount_ratio']=df['amount']/df.groupby(['buyer_id','supplier_id'])['amount'].transform('median').replace(0,np.nan)
    local['buyer_supplier_terms_delta']=df['payment_terms_days']-df.groupby(['buyer_id','supplier_id'])['payment_terms_days'].transform('median')
    local_rows=local.to_dict('records')
    cases, labels = [], {}
    for i,row in enumerate(df.to_dict('records')):
        identity = row['transaction_id']
        rec = record('transactions', identity, {k: row[k] for k in fields})
        cases.append(case(identity, row['buyer_id'], {k: row[k] for k in fields}, [rec],
                          [event(identity + ':transaction', 'İşlem', row['datetime_utc'], rec['id'])]))
        cases[-1]['learning_values']=clean(local_rows[i])
        cases[-1]['learning_context_group_id']=str(row['buyer_id'])
        labels[identity] = bool(row['fraud_injected'])
    write('synb2b', 'SynB2B · B2B işlem ağı', 'synb2b', 'synthetic_publisher', SOURCE_PAGE, 'CC BY 4.0', cases, [path],
          ['amount', 'payment_terms_days', 'supplier_age_days'], ['supplier_category', 'buyer_country'], labels,
          learning={'enabled':True,'split':'buyer_group_hash_60_20_20','numeric':list(local.columns),'categorical':[],
                    'context_scope':'complete_buyer_group_retrospective'})


def finrca():
    directory = next((ROOT / 'data/finrca/raw').glob('*/data/benchmark/full'))
    tables = {p.stem: pd.read_csv(p, keep_default_na=False).to_dict('records') for p in directory.glob('*.csv')}
    pos = {r['po_id']: r for r in tables['purchase_orders']}
    payments = {r['payment_id']: r for r in tables['payments']}
    allocated, lines, approvals = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in tables['payment_allocations']: allocated[row['invoice_id']].append(row)
    for row in tables['invoice_lines']: lines[row['invoice_id']].append(row)
    for row in tables['approval_events']: approvals[row['invoice_id']].append(row)
    cases = []
    for row in tables['invoices']:
        identity = row['invoice_id']; rec = record('invoices', identity, row)
        records = [rec]; events = [event(identity + ':invoice', 'Fatura', row['invoice_date'], rec['id'])]
        order = pos.get(row['po_id'])
        if order:
            records.append(record('purchase_orders', order['po_id'], order))
            events.append(event(identity + ':order', 'Sipariş', order['po_date'], records[-1]['id']))
        for line in lines[identity]: records.append(record('invoice_lines', line['invoice_line_id'], line))
        for i, allocation in enumerate(allocated[identity]):
            records.append(record('payment_allocations', f'{identity}:{i}', allocation))
            pay = payments.get(allocation['payment_id'])
            if pay:
                records.append(record('payments', pay['payment_id'], pay))
                events.append(event(identity + ':payment:' + str(i), 'Ödeme', pay['payment_date'], records[-1]['id']))
        for a in approvals[identity]:
            records.append(record('approval_events', a['approval_event_id'], a))
            events.append(event(a['approval_event_id'], 'Onay:' + a['action'], a['event_timestamp'], records[-1]['id']))
        values = {k: row[k] for k in ('invoice_total', 'subtotal', 'tax', 'shipping', 'currency', 'status')}
        cases.append(case(identity, row['po_id'] or identity, values, records, events))
    write('finrca', 'FinRCA · sipariş–fatura–onay–ödeme', 'finrca', 'synthetic_publisher',
          'https://github.com/PratikGhawate/FinRCA-AI-Bench', 'MIT', cases, list(directory.glob('*.csv')),
          ['invoice_total', 'subtotal', 'tax', 'shipping'], ['currency'],
          note='14 operasyon tablosundan bütün 8.147 fatura ve açık kimliklerle bağlı sipariş, kalem, onay, tahsis ve ödemeler. Yayıncının 2.250 soru/yanıt vakası farklı değerlendirme birimidir; cevaplar okunmaz.', checks=['invoice_arithmetic'])


def sap():
    from labeled_erp.ingest import load_table, REPOSITORY, LICENSE_NAME, TABLES, _strict_binary, EXPECTED_COUNTS
    from labeled_erp.features_v2 import feature_frame, feature_schema
    frames={name:load_table(ROOT,name) for name in ('accounting','changes')}
    parent={int(t):int(t) for df in frames.values() for t in df['_template_id'].unique()}
    def find(t):
        while parent[t]!=t: parent[t]=parent[parent[t]];t=parent[t]
        return t
    # Both template clones and business objects must stay together, across the
    # two tables of the same publisher family. No label participates.
    for table,df in frames.items():
        keys=['BUKRS','GJAHR','BELNR'] if table=='accounting' else ['OBJECTCLAS','OBJECTID']
        for templates in df.groupby(keys,dropna=False)['_template_id'].unique():
            for t in templates[1:]:
                a,b=find(int(templates[0])),find(int(t));parent[max(a,b)]=min(a,b)
    for table, numeric, categories, key_fields in (
        ('accounting', ['DMBTR', 'WRBTR'], ['WAERS', 'BLART', 'KOART'], ['BUKRS', 'GJAHR', 'BELNR', 'BUZEI', 'DMBTR', 'WRBTR', 'WAERS', 'BLART', 'KOART', 'BUDAT', 'TCODE']),
        ('changes', [], ['TCODE', 'TABNAME', 'FNAME', 'CHNGIND'], ['OBJECTID', 'CHANGENR', 'UDATE', 'UTIME', 'TCODE', 'TABNAME', 'FNAME', 'CHNGIND', 'VALUE_NEW', 'VALUE_OLD'])):
        data = frames[table]
        df = data[0] if isinstance(data, tuple) else data
        schema=feature_schema(table)
        # Retrospective complete-process context is computed from operational
        # records only. Template/instance values remain grouping metadata.
        nums=schema['numeric']
        cats=schema['categorical']
        learned=feature_frame(df,table)[nums+cats].to_dict('records')
        context_keys=['_template_id','_instance_id'] if table=='accounting' else ['_template_id','MANDANT','OBJECTCLAS','OBJECTID','CHANGENR']
        context_keys=[k for k in context_keys if k in df]
        context_ids={i:[f'{table}:{table}:{j}' for j in indices] for indices in df.groupby(context_keys,dropna=False).groups.values() for i in indices}
        truth=_strict_binary(df['Fraud (2. Label)'],'Fraud (2. Label)').tolist()
        if sum(truth)!=EXPECTED_COUNTS[table]['local_positives']: raise ValueError('Publisher SAP label count mismatch')
        cases, labels = [], {}
        for i, row in enumerate(df.to_dict('records')):
            identity = f'{table}:{i}'
            source_fields=set(key_fields)|set(cats)|{'PSWBT','USNAM','ZZBUSPARTN','MANDANT','USERNAME'}
            values = {k: row.get(k) for k in sorted(source_fields)}
            group = ':'.join(str(row.get(k, '')) for k in (['BUKRS', 'GJAHR', 'BELNR'] if table == 'accounting' else ['OBJECTCLAS', 'OBJECTID']))
            rec = record(table, identity, values)
            timestamp = row.get('BUDAT' if table == 'accounting' else 'UDATE')
            ev = [event(identity + ':event', str(row.get('TCODE', 'Kayıt')), timestamp, rec['id'])] if timestamp and not pd.isna(timestamp) else []
            cases.append(case(identity, group, values, [rec], ev))
            cases[-1]['partition_group_id']='sap_template_component:'+str(find(int(row['_template_id'])))
            cases[-1]['template_id']=int(row['_template_id'])
            cases[-1]['learning_values']=clean([learned[i][k] for k in nums+cats])
            cases[-1]['learning_context_record_ids']=context_ids[i]
            labels[identity] = bool(truth[i])
        path = ROOT / 'data/sap_ides/raw' / TABLES[table]['archive']
        write('sap_' + table, 'SAP IDES · ' + ('muhasebe' if table == 'accounting' else 'değişiklik günlüğü'), 'sap_ides',
              'synthetic_publisher', REPOSITORY, LICENSE_NAME, cases, [path], numeric, categories, labels,
              note='Yayıncı tablosunun bütünü. Bütün senaryo klonları ve ortak belge/nesneler aynı bölümde; iki tablo aynı ailedir. Şablon/kimlik yalnız bölümleme içindir. İkinci yayıncı etiketi öğrenmede hedef ve ayrı doğrulama/değerlendirmede kullanılır.',
              learning={'enabled':True,'numeric':nums,'categorical':cats,'split':'whole_template_and_business_components',
                        'transform_code':{p:sha(ROOT/p) for p in ['labeled_erp/features.py','labeled_erp/features_v2.py','labeled_erp/account_features_v2.py','labeled_erp/change_features_v2.py']}})


def erpsim():
    from erp_benchmark.ingest import ARCHIVE_SHA256, PUBLISHER
    folder = ROOT / 'data/erpsim/raw'
    if sha(folder / 'erp_fraud_data.zip') != ARCHIVE_SHA256: raise ValueError('ERPsim source hash')
    cases, labels, files = [], {}, []
    learning_numeric=[];learning_categories=[]
    for name in ('normal_1', 'normal_2', 'fraud_1', 'fraud_2', 'fraud_3'):
        path = folder / (name + '.csv'); files.append(path)
        numeric=['Betrag Hauswaehr','Betrag','Betrag_5','Gesamtbestand','Gesamtwert','Kreditkontr_betrag','Menge in BPME','Menge in ErfassME','Menge','Skontobasis']
        categories=['Bestandskonto','Bewertungsklasse','Soll/Haben-Kennz_','Sperrgrund Menge','Steuerkennzeichen',
                    'Zahlungsbedingung','Zahlungssperre','Basismengeneinheit','Buchungsschluessel','Hauptbuchkonto','Kontoart','Preissteuerung','Sachkonto','Vorgang','Vorgangsart GL']
        columns = list(dict.fromkeys(['Belegnummer', 'Position', 'Transaktionsart', 'Erfassungsuhrzeit', 'Label',*numeric,*categories]))
        frame = pd.read_csv(path, keep_default_na=False, usecols=columns)
        normalized=frame[['Belegnummer',*numeric]].copy()
        for field in numeric:normalized[field]=pd.to_numeric(normalized[field],errors='coerce')
        summary=normalized.groupby('Belegnummer')[numeric].agg(['min','max','mean','std'])
        summary.columns=['source:'+field+':'+stat for field,stat in summary.columns]
        summary=summary.to_dict('index')
        groups = defaultdict(list)
        for row in frame.to_dict('records'): groups[str(row['Belegnummer'])].append(row)
        for identity, group in groups.items():
            records = [record('ledger', f'{name}:{identity}:{i}', {k: row[k] for k in columns if k != 'Label'})
                       for i, row in enumerate(group)]
            key = f'{name}:{identity}'
            values = {'document_rows': len(group), 'absolute_amount': sum(abs(float(row['Betrag Hauswaehr'])) for row in group),
                      'absolute_quantity': sum(abs(float(row['Menge'])) for row in group)}
            cases.append(case(key, key, values, records))
            learned=dict(summary[identity if identity in summary else int(identity)])
            for field in categories:
                learned['source_category:'+field]='|'.join(sorted({re.sub(r'\.0+$','',str(r[field]).strip()) or '__missing__' for r in group}))
            prices=[]
            for row in group:
                try:
                    unit=abs(float(row['Betrag Hauswaehr'])/float(row['Menge']))
                    stock=float(row['Gesamtwert'])/float(row['Gesamtbestand'])
                    if stock>0 and unit>0 and np.isfinite(unit/stock):prices.append(float(np.log(unit/stock)))
                except (ValueError,ZeroDivisionError):pass
            learned['price_stock_log_gap_max']=max((abs(p) for p in prices),default=None)
            learning_numeric=[f'source:{field}:{stat}' for field in numeric for stat in ('min','max','mean','std')]+['price_stock_log_gap_max']
            learning_categories=['source_category:'+field for field in categories]
            cases[-1]['learning_values']=clean([learned[k] for k in learning_numeric+learning_categories])
            fields=[k for k in columns if k!='Label']
            cases[-1]['record_fields']=fields
            for rec in cases[-1]['records']:rec['values']=[rec['values'][k] for k in fields]
            labels[key] = any(erpsim_label(row['Label']) for row in group)
    write('erpsim', 'ERPsim · beş üretim/tedarik koşusu', 'erpsim', 'simulation', PUBLISHER, 'Yayıncı lisansı doğrulanmadı; mevcut yerel kaynak',
          cases, files, ['document_rows', 'absolute_amount', 'absolute_quantity'], labels=labels,
          note='Beş kaynak CSV birlikte; aynı kimliksiz operasyon özeti aynı bölümde tutulur. NonFraud, Mass_Discount, Individual_Discount ve Scrap negatif sınıftır. Yeni koşuya genelleme ölçülmez. Tarih yoktur; saat takvim tarihi yapılmaz. Görülmüş simülasyondur.', redistributable=False,
          learning={'enabled':True,'split':'identity_free_operational_pattern_hash_60_20_20','numeric':learning_numeric,'categorical':learning_categories})


def contracts_finder():
    folder = ROOT / 'data/hospital_procurement/nhs_2025_01'
    meta = json.loads((folder / 'snapshot.json').read_text(encoding='utf-8'))
    cases, seen, files = [], set(), []
    for filename, checksum in meta['pages_sha256'].items():
        path = folder / filename
        if sha(path) != checksum: raise ValueError('OCDS snapshot changed')
        files.append(path)
        for release in json.loads(path.read_text(encoding='utf-8'))['releases']:
            for award in release.get('awards', []):
                identity = release['ocid'] + ':' + str(award['id'])
                if identity in seen or award.get('status') != 'active': continue
                seen.add(identity)
                rec = record('awards', identity, {'ocid': release['ocid'], 'award': award, 'buyer': release.get('buyer'), 'published': release['date']})
                values = {'amount': award.get('value', {}).get('amount'), 'currency': award.get('value', {}).get('currency'),
                          'supplier_count': len(award.get('suppliers', []))}
                events = [event(identity + ':publication', 'Yayın', release['date'], rec['id'])]
                if award.get('date'): events.append(event(identity + ':award', 'İhale sonucu', award['date'], rec['id']))
                cases.append(case(identity, release['ocid'], values, [rec], events))
    write('contracts_finder', 'Contracts Finder · Ocak 2025 ihale sonuçları', 'contracts_finder', 'real_public', meta['initial_url'],
          'Open Government Licence 3.0', cases, files, ['amount', 'supplier_count'], ['currency'], scope='foreign',
          note='Sabitlenmiş Ocak 2025 award sorgusunun 38 sayfasındaki tekil aktif sonuçlar; bütün Birleşik Krallık veya ERP ödeme kaydı değildir.')


def r_calendar_day(value):
    """Only integral, bounded R Date offsets; missing values never get a date.

    Pinned source cache preserves R Date class warnings. R base documentation:
    https://www.stat.ethz.ch/R-manual/R-devel/library/base/html/Dates.html
    This is a source-format conversion, not independent document verification.
    """
    if value is None or pd.isna(value) or isinstance(value,(bool,np.bool_)):return None
    if not isinstance(value,(int,float,np.integer,np.floating)) or not np.isfinite(value) or not float(value).is_integer():return None
    if not (date(1990,1,1)-date(1970,1,1)).days<=value<=(date(2026,11,10)-date(1970,1,1)).days:return None
    return (date(1970,1,1)+timedelta(days=int(value))).isoformat()


def cartels():
    from cartel_benchmark.data import source
    from cartel_benchmark.core import SOURCE, DATA_REL
    path, _, _ = source(ROOT)
    frame = pd.read_parquet(path, filters=[('is_cartel', 'in', [True, False])])
    # Keep connected buyer/cartel entities in one partition. Group labels are
    # split metadata only, never detector features.
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for row in frame[['buyer_id', 'cartel_id']].to_dict('records'):
        buyer = 'buyer:' + str(row['buyer_id'])
        if not pd.isna(row['cartel_id']):
            a, b = find(buyer), find('cartel:' + str(row['cartel_id']))
            parent[max(a,b)] = min(a,b)
    fields = ['row_id', 'country', 'tender_year', 'buyer_id', 'bidder_id', 'lot_bidscount', 'bid_price',
              'lot_estimatedprice', 'tender_estimatedprice', 'tender_finalprice']
    cases, labels = [], {}
    for row in frame.to_dict('records'):
        identity = str(row['row_id'])
        evidence={k:row[k] for k in fields};events=[]
        for field,activity in (('tender_publications_firstcallfortenderdate','İhale çağrısı yayını'),
                               ('tender_publications_firstdcontractawarddate','İhale sonuç ilanı')):
            evidence[field]=row[field]
            on=r_calendar_day(row[field])
            if on:
                evidence[field+'_iso']=on
                events.append(event(identity+':'+field,activity,on,'bids:'+identity))
        rec=record('bids',identity,evidence)
        # A connected buyer or cartel must not straddle development/test groups.
        group = find('buyer:' + str(row['buyer_id']))
        cases.append(case(identity, group, {k: row[k] for k in fields}, [rec],events))
        labels[identity] = None if pd.isna(row['is_cartel']) else bool(row['is_cartel'])
    write('eu_cartels', 'Avrupa kamu ihale kartelleri · kaynak kayıtları', 'eu_cartels', 'real_public', SOURCE, 'CC BY-NC 3.0',
          cases, [ROOT / DATA_REL], ['lot_bidscount', 'bid_price', 'lot_estimatedprice', 'tender_estimatedprice', 'tender_finalprice'], ['country'], labels,
          scope='foreign', note='Sabitlenmiş kaynağın etiketi bilinen bütün kayıtları; 3.842.670 etiketsiz satır negatif sayılmaz. Alıcı/kartel grupları ayrıdır; yeni tedarikçiye genelleme ölçülmez. Sonuç tutarı içerdiğinden ihale sonrası keşif analizidir; teklif öncesi tahmin değildir.',
          learning={'enabled':True,'split':'connected_buyer_cartel_hash_60_20_20','baseline_event_features':False},checks=['publication_chronology'])
    ENTRIES[-1]['process_strata']=['country']
    ENTRIES[-1]['event_provenance']='R Date: 1970-01-01 sonrası tam gün; ham ofset ve ISO tarih birlikte korunur. İlan tarihleri, gerçek sözleşme imza/ödeme tarihleri değildir. Aynı gün sıralanmaz. Kaynakta ihale kimliği olmadığından gözlemler bağımsız ihaleler olarak sayılmaz.'
    (OUT/'eu_cartels.spec.json').write_text(json.dumps(ENTRIES[-1],ensure_ascii=False,indent=2),encoding='utf-8')


def invoices():
    from invoice_benchmark.controls_source import load, source_paths, SOURCE_PAGE
    inputs, _, _, gold = load(ROOT)
    cases, labels = [], {}
    for item in inputs:
        inv = item['invoice']; identity = item['record_id']; rec = record('invoices', identity, inv)
        values = {k: inv[k] for k in ('subtotal', 'discount', 'tax', 'total', 'currency')}
        cases.append(case(identity, inv.get('po_number') or identity, values, [rec],
                          [event(identity + ':invoice', 'Fatura', inv['invoice_date'], rec['id'])]))
    for item in gold: labels[item['record_id']] = item['expected_decision'] != 'auto_approve'
    write('invoice_agent', 'Invoice Agent · 50 yapılandırılmış fatura', 'invoice_agent', 'synthetic_publisher', SOURCE_PAGE,
          'Veri yeniden dağıtım lisansı doğrulanmadı; mevcut yerel kaynak', cases, [ROOT / p for p in source_paths(ROOT)], ['subtotal', 'discount', 'tax', 'total'], ['currency'], labels,
          note='50 yayıncı örneğinin fatura alanları; expected/description/reason_codes girdiye alınmaz. Etiket, yayıncının işleme kararıdır; bağımsız hile etiketi değildir.', checks=['invoice_arithmetic'], redistributable=False)


def native():
    path = ROOT / 'docs/benchmarks/procurement_data_v2/inputs.json'
    corpus = json.loads(path.read_text(encoding='utf-8'))
    cases = [{'id': x['id'], 'group_id': x.get('component_id', x['id']), 'module': 'procurement', 'input': x['input']} for x in corpus['items']]
    write('tr_procurement', 'Türkiye · 1.016 satın alma kontrol girdisi', 'developer_controls', 'developer_synthetic',
          'local:docs/PROCUREMENT_DATA_V2.md', 'Proje içi sentetik kontrol verisi', cases, [path], module='procurement', scope='declared',
          note='Tekilleştirilmiş geliştirici korpusu; görülmüş, uzman doğrulaması ve kör model testi değildir.')
    from procurement_process.examples import demo
    process = demo()
    write('tr_process', 'Türkiye · süreç ve ayrı geçmiş', 'developer_controls', 'developer_synthetic',
          'local:procurement_process/examples.py', 'Proje içi sentetik kontrol verisi',
          [{'id': 'process-history', 'group_id': 'process-history', 'module': 'procurement', 'input': process['target'], 'process_options': process['options']}],
          [ROOT / 'procurement_process/examples.py'], module='procurement', scope='declared',
          note='İki hedef süreç; ayrıca 30 öğrenme / 20 kalibrasyon geçmişi. Ayrı tarihler ve kimliklerle gerçek yerel Isolation Forest çalıştırılır.')
    for module in ('tender', 'contract', 'payment', 'budget'):
        from importlib import import_module
        examples = import_module('procurement_' + module + '.examples')
        variants = []
        if module == 'payment':
            variants = [examples.example(kind) for kind in ('overallocated', 'balanced', 'unresolved', 'wrong_payee')]
        else:
            for n in range(12):
                data = examples.example()
                if module == 'tender':
                    data['tenders'][0]['contract_date'] = str(date(2026, 10, 3) + timedelta(days=n))
                elif module == 'contract':
                    data['contracts'][0]['increases'][0]['amount'] = str(20000 * (n + 1)) + '.00'
                else:
                    for spending in data['scopes'][0]['spending']: spending['amount'] = str(500000 * (n + 1)) + '.00'
                variants.append(data)
        items = [{'id': module + ':' + str(i), 'group_id': module + ':fixture', 'module': module, 'input': v} for i, v in enumerate(variants)]
        write('tr_' + module, {'tender': 'Türkiye · ihale bildirimi', 'contract': 'Türkiye · sözleşme uygulaması',
              'payment': 'Türkiye · banka/ERP dağıtımı', 'budget': 'Türkiye · yıllık alım sınırı'}[module],
              'developer_controls', 'developer_synthetic', 'local:procurement_' + module + '/examples.py', 'Proje içi sentetik kontrol verisi',
              items, [ROOT / ('procurement_' + module) / 'examples.py'], module=module, scope='declared',
              note='Mevcut örneğin açıkça belirtilen kontrol varyasyonlarıdır. Yeni gerçek kurum veya bağımsız veri ailesi sayılmaz.')


def additional():
    from research_tools.acquire_additional_datasets import obtain
    folder=obtain()
    with ZipFile(folder/'ocel_p2p.zip') as archive:
        data=json.loads(archive.read('p2p.jsonocel'))
    objects={o['id']:o for o in data['objects']}
    orders={o['id'] for o in data['objects'] if o['type']=='EBELN'}
    object_orders={identity:{identity} for identity in orders}
    lines=defaultdict(list); invoice_orders=defaultdict(set); material_orders=defaultdict(set)
    for obj in data['objects']:
        attrs={a['name']:a['value'] for a in obj.get('attributes',[])}
        po=str(attrs.get('ebeln',''))
        if po not in orders: continue
        object_orders[obj['id']]={po}
        if obj['type']=='EBELN_EBELP': lines[po].append(obj)
        if attrs.get('belnr'): invoice_orders[str(attrs['belnr'])].add(po)
        if attrs.get('mblnr'): material_orders[str(attrs['mblnr'])].add(po)
    for key,values in invoice_orders.items():
        if key in objects and objects[key]['type']=='BELNR': object_orders[key]=values
    for key,values in material_orders.items():
        if key in objects and objects[key]['type']=='MBLNR': object_orders[key]=values
    histories=defaultdict(list); parent={o:o for o in orders}; unlinked=0
    def find(x):
        while parent[x]!=x: parent[x]=parent[parent[x]];x=parent[x]
        return x
    for ev in data['events']:
        related=set().union(*(object_orders.get(r['objectId'],set()) for r in ev.get('relationships',[])))
        if not related: unlinked+=1;continue
        anchor=min(related)
        for po in related:
            parent[find(po)]=find(anchor); histories[po].append(ev)
    cases=[]
    for po in sorted(orders):
        records=[record('objects',po,objects[po])]+[record('objects',o['id'],o) for o in lines[po]]
        events=[]
        for ev in histories[po]:
            rec=record('events',ev['id'],ev);records.append(rec)
            events.append(event(ev['id'],ev['type'],ev['time'],rec['id']))
        cases.append(case(po,find(po),{'order_line_count':len(lines[po])},records,events))
    write('ocel_p2p','OCEL · yeni SAP satın alma süreç kaynağı','ocel_p2p','simulation',
          'https://zenodo.org/records/8433706','CC BY 4.0',cases,[folder/'ocel_p2p.zip'],['order_line_count'],
          note=f'Yeni indirilen tam OCEL: 24.854 olay / 74.489 nesne. 16.245 EBELN sipariş nesnesi; yalnız açık ebeln/belnr/mblnr bağlarıyla olay eşlenir. {unlinked} olay siparişe bağlanamadı. Paylaşılan olayın siparişleri aynı grupta tutulur; 1970 öznitelik zamanları süreç olayı sayılmaz.')
    cases=[]; excluded=0
    for filename in ('nao_jan.csv','nao_mar.csv'):
        path=folder/filename
        try: frame=pd.read_csv(path,encoding='utf-8-sig',keep_default_na=False)
        except UnicodeDecodeError: frame=pd.read_csv(path,encoding='cp1252',keep_default_na=False)
        frame.columns=[str(c).strip() for c in frame.columns]
        for i,row in enumerate(frame.to_dict('records')):
            try:
                on=pd.to_datetime(row['Payment date'],dayfirst=True,errors='raise')
                amount=float(str(row['Net']).replace(',','').strip())
                if not row['Supplier name'] or pd.isna(on): raise ValueError()
            except (ValueError,KeyError): excluded+=1;continue
            values={k:row[k] for k in ('ACC Description','CC Description','Period','Payment date','Supplier name','Net','Invoice ID')}
            identity=f'{filename}:{i+2}';rec=record('payments',identity,values)
            cases.append(case(identity,str(row['Supplier name'])+':'+str(row['Invoice ID']),
                {'net_amount':amount,'account':row['ACC Description'],'cost_centre':row['CC Description']},[rec],
                [event(identity,'Ödeme',on.date().isoformat(),rec['id'])]))
    write('nao_payments','NAO · yeni gerçek tedarikçi ödemeleri','nao_payments','real_public',
          'https://www.nao.org.uk/about-us/governance/transparency/payments-to-suppliers/',
          'NAO: non-commercial research reuse; acknowledgement required',cases,[folder/'nao_jan.csv',folder/'nao_mar.csv'],
          ['net_amount'],['account','cost_centre'],scope='foreign',
          note=f'Reproduced from Payments to suppliers, January/March 2026, National Audit Office. İki yayımlanmış ayın bütün ödeme satırları; {excluded} boş/toplam/geçersiz tarih satırı dışarıda. 500 GBP açıklama eşiği vardır; bütün kurum harcaması değildir. Negatif kredi/iadeler korunur.')


def real_payments():
    from scipy.io import arff
    arff_path = ROOT / 'data/card_payments/raw/creditcard.arff'
    raw_arff, _ = arff.loadarff(arff_path)
    df = pd.DataFrame(raw_arff)
    df['_cls'] = df['Class'].apply(lambda x: x.decode() if isinstance(x, bytes) else str(x))
    df = df.sort_values('Time', kind='stable').iloc[:100000].reset_index(drop=True)
    pca_cols = [f'V{k}' for k in range(1, 29)]
    card_num = ['Amount', *pca_cols]
    cases = []
    labels = {}
    for idx, row in enumerate(df.to_dict('records')):
        vals = {col: round(float(row[col]), 6) for col in card_num}
        sig = '|'.join(f'{vals[col]:.6f}' for col in card_num)
        pkey = sha256(sig.encode()).hexdigest()[:16]
        cid = f'CARD-{idx:06d}'
        rec_vals = [vals[col] for col in card_num]
        cases.append({
            'id': cid,
            'group_id': f'card_tx_{idx}',
            'partition_group_id': f'card_dup:{pkey}',
            'record_fields': card_num,
            'values': vals,
            'records': [{'id': f'card_transactions:{cid}', 'table': 'card_transactions', 'values': rec_vals}],
            'events': [],
        })
        labels[cid] = (row['_cls'] == '1')
    write(
        'card_payments_real',
        'Gerçek Avrupa kart işlemleri · ULB/Worldline',
        'card_payments_real',
        'real_public',
        'https://www.openml.org/d/1597',
        'Public (OpenML 1597 · ULB/Worldline)',
        cases,
        [arff_path],
        numeric=card_num,
        labels=labels,
        scope='foreign',
        redistributable=False,
        split_mode='chronological',
        learning={'enabled': True, 'baseline_event_features': False},
        note='OpenML 1597 (284.807 gerçek Avrupa kart işlemi) kaynağının kronolojik ilk 100.000 işlemi (223 gerçek sahtecilik). Time özelliği modele verilmez; yalnız kronolojik eğitim/doğrulama/test ayrımı için kullanılır. Özdeş girdiler bölümler arasında ayrılır.',
    )

    pq_path = ROOT / 'data/ieee_cis/raw/dataset_46858.pq'
    df2 = pd.read_parquet(pq_path).sort_values('TransactionDT', kind='stable').iloc[:50000].reset_index(drop=True)
    v_blocks = ['V12','V13','V19','V20','V35','V36','V44','V45','V53','V54','V69','V70','V75','V76',
                'V82','V83','V86','V87','V90','V91','V95','V96','V126','V127','V128','V130','V131',
                'V282','V283','V285','V291','V294','V307','V308','V310','V312','V313','V314','V315','V317']
    num_candidates = ['TransactionAmt', 'dist1', 'dist2', 'card2', 'card3', 'card5', 'addr2',
                      *[f'C{k}' for k in range(1, 15)], *[f'D{k}' for k in range(1, 16)], *v_blocks]
    ieee_num = [c for c in num_candidates if c in df2.columns]
    cat_candidates = ['ProductCD', 'card4', 'card6', *[f'M{k}' for k in range(1, 10)]]
    ieee_cat = [c for c in cat_candidates if c in df2.columns]
    entity_candidates = ['card1', 'addr1', 'P_emaildomain', 'R_emaildomain']
    ieee_entities = [c for c in entity_candidates if c in df2.columns]
    all_fields = ieee_num + ieee_cat + ieee_entities
    y2 = (pd.to_numeric(df2['isFraud'].astype(str), errors='raise') == 1).to_numpy()
    cases2 = []
    labels2 = {}
    for idx, row in enumerate(df2[all_fields].to_dict('records')):
        vals = {}
        for col in ieee_num:
            raw_v = row[col]
            if raw_v is None or pd.isna(raw_v):
                vals[col] = None
            else:
                fval = float(raw_v)
                vals[col] = round(fval, 4) if np.isfinite(fval) else None
        for col in ieee_cat + ieee_entities:
            raw_v = row[col]
            if raw_v is None or pd.isna(raw_v) or str(raw_v).strip() == '':
                vals[col] = '__missing__'
            else:
                sval = str(raw_v).strip()
                vals[col] = sval[:-2] if sval.endswith('.0') and sval[:-2].isdigit() else sval
        sig = '|'.join(str(vals.get(c)) for c in ('TransactionAmt', 'ProductCD', 'card1', 'card4', 'card6', 'addr1', 'P_emaildomain', 'C1', 'D1'))
        pkey = sha256(sig.encode()).hexdigest()[:16]
        cid = f'IEEE-{idx:06d}'
        rec_vals = [vals[col] for col in all_fields]
        cases2.append({
            'id': cid,
            'group_id': f'ieee_tx_{idx}',
            'partition_group_id': f'ieee_dup:{pkey}',
            'record_fields': all_fields,
            'values': vals,
            'records': [{'id': f'ieee_transactions:{cid}', 'table': 'ieee_transactions', 'values': rec_vals}],
            'events': [],
        })
        labels2[cid] = bool(y2[idx])
    write(
        'ieee_cis_real',
        'Gerçek e-ticaret ödeme işlemleri · IEEE-CIS',
        'ieee_cis_real',
        'real_public',
        'https://www.openml.org/d/46858',
        'Research / Kaggle IEEE-CIS',
        cases2,
        [pq_path],
        numeric=ieee_num,
        categories=ieee_cat,
        labels=labels2,
        scope='foreign',
        redistributable=False,
        split_mode='chronological',
        learning={'enabled': True, 'baseline_event_features': False},
        note='IEEE-CIS gerçek e-ticaret ödeme işlemlerinin (590.540 işlem) kronolojik ilk 50.000 işlemi (1.357 gerçek sahtecilik). TransactionDT modele girmez; kronolojik eğitim/doğrulama/test ayrımı ve yalnızca eğitim kümesinde kurulan varlık referansları kullanılır.',
    )


def prepare(resume=False, refresh=()):
    outputs = {'synb2b':['synb2b'], 'finrca':['finrca'], 'sap':['sap_accounting','sap_changes'], 'erpsim':['erpsim'],
               'contracts_finder':['contracts_finder'], 'cartels':['eu_cartels'], 'invoices':['invoice_agent'],
               'native':['tr_procurement','tr_process','tr_tender','tr_contract','tr_payment','tr_budget'],
               'additional':['ocel_p2p','nao_payments'],
               'real_payments':['card_payments_real','ieee_cis_real']}
    for function in (synb2b, finrca, sap, erpsim, contracts_finder, cartels, invoices, native, additional, real_payments):
        paths = [OUT / (k+'.spec.json') for k in outputs[function.__name__]]
        if resume and function.__name__ not in refresh and all(p.is_file() for p in paths):
            entries = [json.loads(p.read_text(encoding='utf-8')) for p in paths]
            for entry in entries:
                assert sha(OUT / entry['input_file']) == entry['input_sha256']
                if entry.get('labels_file'): assert sha(OUT/entry['labels_file'])==entry['labels_sha256']
                assert all(sha(ROOT/p['path']) == p['sha256'] for p in entry['source_files'])
            ENTRIES.extend(entries)
        else: function()
    ENTRIES.append({'id': 'bpi2019', 'name': 'BPI 2019 · tam özgün satın alma kaynağı', 'family_id': 'bpi2019',
                    'kind': 'real_public', 'source_url': 'https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1',
                    'license': 'CC BY 4.0', 'cases': 251734, 'source_records': 1595923, 'events': 1595923,
                    'route': '/tam-veri-analizi', 'legal_scope': 'foreign', 'module': None,
                    'selection': 'Bütün kaynak, ayrı doğrulanmış akış okuyucusunda analiz edilir.', 'labels_available': False})
    index = {'schema_version': 1, 'datasets': ENTRIES, 'family_count': len({e['family_id'] for e in ENTRIES}),
             'independent_legal_gold_available': False, 'adapter_sha256': sha(Path(__file__))}
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(index, ensure_ascii=False, indent=2) + '\n').encode()
    INDEX.write_bytes(raw)
    print('INDEX_SHA256=' + sha256(raw).hexdigest(), flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument('--resume',action='store_true'); parser.add_argument('--refresh',nargs='*',default=[])
    parser.add_argument('--output-dir',type=Path); parser.add_argument('--index-file',type=Path)
    args = parser.parse_args()
    if args.output_dir: OUT=args.output_dir.resolve()
    if args.index_file: INDEX=args.index_file.resolve()
    prepare(args.resume,args.refresh)
