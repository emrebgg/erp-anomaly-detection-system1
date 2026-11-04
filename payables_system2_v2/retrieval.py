"""Label-free relational retrieval with exact arithmetic and record-level provenance."""
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

import pandas as pd

from payables_model.evidence import assert_no_answers
from .knowledge import retrieve

TABLES = {
 'invoices': ['invoice_id','vendor_id','invoice_number','invoice_date','due_date','currency','invoice_total','payment_terms','status'],
 'payments': ['payment_id','vendor_id','payment_date','payment_currency','payment_amount','settlement_status','payment_status','reference_number','bank_account_id'],
 'payment_allocations': ['payment_id','invoice_id','allocated_amount','allocation_date'],
 'bank_transactions': ['bank_transaction_id','bank_account_id','transaction_date','posted_date','transaction_type','amount','currency','direction','payment_reference','counterparty_token','status'],
 'vendors': ['vendor_id','bank_account_token','updated_at'],
 'vendor_change_log': ['change_id','vendor_id','field_changed','old_value','new_value','changed_at'],
 'gl_entries': ['journal_id','journal_line_id','transaction_type','source_transaction_id','posting_date','accounting_period','gl_account','debit','credit','currency'],
}
KEYS = {'invoices':'invoice_id','payments':'payment_id','bank_transactions':'bank_transaction_id',
        'vendors':'vendor_id','vendor_change_log':'change_id','gl_entries':'journal_line_id'}
FAMILIES = ['invoice_repeat','payment_validity','payment_balance','account_matching']
SYN_FIELDS = ['transaction_id','buyer_id','supplier_id','timestamp','amount','payment_terms_days','supplier_bank_account']


def money(value):
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except (InvalidOperation, TypeError):
        return None


def total(values):
    values = [money(v) for v in values]
    return None if any(v is None for v in values) else sum(values, Decimal(0))


def mask_identifiers(fields):
    result = {}
    for key,value in fields.items():
        if value and (key.endswith('_id') or key.endswith('_token') or key in ['buyer_id','supplier_id','supplier_bank_account','reference_number','payment_reference','invoice_number','old_value','new_value','bank_account_id']):
            value = 'ID_'+hashlib.sha256(str(value).encode()).hexdigest()[:12]
        result[key] = value
    return result


class Evidence:
    def __init__(self, source, primary_type, primary_id):
        self.source, self.primary_type, self.primary_id = source, primary_type, str(primary_id)
        self.records, self.lookup, self.facts, self.coverage, self.signals = [], {}, [], {}, []

    def add(self, table, row, role, key=None):
        row = dict(row)
        identity = str(key if key is not None else row[KEYS[table]])
        address = (table,identity)
        if address not in self.lookup:
            alias = f'R{len(self.records)+1:03d}'
            self.lookup[address] = alias
            self.records.append({'evidence_alias':alias,'table':table,'record_id':identity,'role':role,'fields':row})
        return self.lookup[address]

    def fact(self, kind, value, unit, aliases, description):
        if value is None:
            return
        aliases = list(dict.fromkeys(aliases))
        if not aliases or not set(aliases) <= {r['evidence_alias'] for r in self.records}:
            raise ValueError('Facts require retrieved source records')
        self.facts.append({'id':f'F{len(self.facts)+1:03d}','kind':kind,'value':value,
                           'unit':unit,'evidence_aliases':aliases,'description':description})

    def finish(self, primary_aliases):
        if not primary_aliases or len(self.records)>100:
            raise ValueError('Missing primary record or excessive component size')
        llm_records = [{'evidence_alias':r['evidence_alias'],'table':r['table'],'role':r['role'],
                        'fields':mask_identifiers(r['fields'])} for r in self.records]
        supported = FAMILIES if self.source=='finrca' else ['invoice_repeat','account_matching']
        signal_families = {'near_amount_recent_transaction':'invoice_repeat','near_amount_recent_invoice':'invoice_repeat',
                          'historical_account_deviation':'account_matching','payment_account_conflict':'account_matching',
                          'bank_erp_amount_difference':'account_matching','paid_invoice_allocation_residual':'payment_balance',
                          'payment_without_snapshot_allocation':'payment_validity'}
        active = sorted({signal_families[s] for s in self.signals if s in signal_families}) or supported
        contract = {'supported_families':supported,'task':'Kaynakla desteklenen inceleme adayı; kesin hile veya hukuki ihlal değil.',
          'invoice_repeat':'Yakın zamanlı, yakın tutarlı işlem/fatura tekrar adayı; tutarların eşitliği şart değildir. Benzerlik tek başına kesin tekrar değildir.',
          'payment_balance':'Fatura ile ilgili ödeme tahsisleri arasında açıklanamayan bakiye.',
          'account_matching':'Satıcı hesap uyuşmazlığı, banka–ERP tutar farkı veya ödeme–banka eşleşmesi.',
          'payment_validity':'Geçerli faturaya bağlanamayan veya tekrar ödeme; meşru bölünmüş ödemeler ayrılmalıdır.',
          'structurally_unavailable':['invoice_number','payment_allocations','settlement'] if self.source=='synb2b' else [],
          'source_limit':'Sentetik işlem ağı; anomali adayıdır.' if self.source=='synb2b' else 'Başlangıç kaydı verilmiş sentetik, geriye dönük mutabakat vakası.'}
        payload={'source':self.source,'primary_record':{'entity_type':self.primary_type,'evidence_aliases':primary_aliases},
                 'source_task_contract':contract,'records':llm_records,'computed_facts':self.facts,
                 'search_coverage':self.coverage,
                 'policy_cards':retrieve(active, ' '.join(active)+' '+' '.join(self.signals)+' '+self.primary_type, 3)}
        assert_no_answers(payload)
        return {'payload':payload,'canonical_records':self.records,'candidate_signals':sorted(set(self.signals)),
                'safe_downgrade_families': ['payment_balance'] if self.coverage.get('primary_invoice_balanced') is True else []}


class Retriever:
    def __init__(self):
        self.cache = {}

    def syn(self, folder, identity):
        key=str(folder)
        if key not in self.cache:
            self.cache[key]=pd.read_parquet(Path(folder)/'operational.parquet',columns=SYN_FIELDS)
        raw=self.cache[key]
        current=raw.loc[raw.transaction_id.eq(identity)]
        if len(current)!=1:raise ValueError('Primary transaction must be unique')
        row=current.iloc[0]
        past=raw.loc[raw.timestamp.lt(row.timestamp)]
        edge=past.loc[past.buyer_id.eq(row.buyer_id)&past.supplier_id.eq(row.supplier_id)].copy()
        edge['amount_gap']=(edge.amount-row.amount).abs()/max(abs(float(row.amount)),1.)
        edge['age_days']=(float(row.timestamp)-edge.timestamp)/86400
        recent=edge.sort_values(['timestamp','transaction_id'],ascending=[False,True]).head(5)
        close=edge.loc[edge.age_days.le(90)].sort_values(['amount_gap','age_days','transaction_id']).head(5)
        supplier=past.loc[past.supplier_id.eq(row.supplier_id)].sort_values(['timestamp','transaction_id'],ascending=[False,True]).head(5)
        chosen=pd.concat([close,recent,supplier]).drop_duplicates('transaction_id')
        e=Evidence('synb2b','invoice',identity)
        primary=e.add('transactions',row[SYN_FIELDS].to_dict(),'primary',identity)
        for _,r in chosen.iterrows():
            alias=e.add('transactions',r[SYN_FIELDS].to_dict(),'historical_candidate',r.transaction_id)
            gap=abs(Decimal(str(row.amount))-Decimal(str(r.amount)))/max(abs(Decimal(str(row.amount))),Decimal(1))
            days=(float(row.timestamp)-float(r.timestamp))/86400
            value={'relative_amount_difference_pct':round(float(gap)*100,6),'elapsed_days':round(days,6),
                   'same_buyer':bool(r.buyer_id==row.buyer_id),'same_supplier':bool(r.supplier_id==row.supplier_id),
                   'same_terms':bool(r.payment_terms_days==row.payment_terms_days),
                   'same_bank_account':bool(r.supplier_bank_account==row.supplier_bank_account)}
            e.fact('transaction_comparison',value,'percent_and_days',[primary,alias],'Birincil kayıt ile kesin geçmiş kayıt arasındaki gözlenen farklar; hata etiketi değildir.')
            if value['same_buyer'] and value['same_supplier'] and gap<=Decimal('.03') and days<=14:
                e.signals.append('near_amount_recent_transaction')
        banks=Counter(supplier.supplier_bank_account.astype(str))
        if len(supplier):
            changed=str(row.supplier_bank_account) not in banks
            aliases=[primary]+[e.lookup[('transactions',str(v))] for v in supplier.transaction_id]
            e.fact('supplier_bank_history',{'prior_records':len(supplier),'primary_account_seen':not changed,
                   'different_account_records':sum(v for k,v in banks.items() if k!=str(row.supplier_bank_account))},'records',aliases,
                   'Satıcının en son gözlenen geçmiş hesap örüntüsü; yetkili hesap değişikliği bilgisi kaynakta yoktur.')
            if changed:e.signals.append('historical_account_deviation')
        e.coverage={'time_policy':'strictly_prior_event_time; same-timestamp records excluded',
                    'edge_history_available':len(edge),'edge_history_returned':int(chosen.transaction_id.isin(edge.transaction_id).sum()),
                    'supplier_history_returned':len(supplier),'history_window_days_for_amount_candidates':90,
                    'unsupported_payment_tables':True,'complete_required_evidence_verified':False,
                    'scope_note':'Eksiksiz gerçek dünya kanıtı iddiası değildir; yapısal olarak olmayan ödeme alanları desteklenen incelemeleri otomatik engellemez.'}
        return e.finish([primary])

    def financial(self, folder, route):
        key=str(folder)
        if key not in self.cache:
            self.cache[key]={name:pd.read_csv(Path(folder)/'full'/(name+'.csv'),usecols=fields,dtype=str,keep_default_na=False)
                             for name,fields in TABLES.items()}
        t=self.cache[key];kind=route['primary_entity_type'].lower();identity=str(route['primary_entity_id'])
        ids={name:set() for name in ['invoices','payments','bank_transactions','gl_entries']}
        table,idkey={'invoice':('invoices','invoice_id'),'payment':('payments','payment_id'),
                     'bank_transaction':('bank_transactions','bank_transaction_id'),'gl_journal':('gl_entries','journal_id')}[kind]
        ids[table].add(identity)
        if kind=='gl_journal':
            refs=set(t['gl_entries'].loc[t['gl_entries'].journal_id.eq(identity),'source_transaction_id'])
            ids['invoices']|=refs&set(t['invoices'].invoice_id);ids['payments']|=refs&set(t['payments'].payment_id)
        if kind=='bank_transaction':
            refs=set(t['bank_transactions'].loc[t['bank_transactions'].bank_transaction_id.eq(identity),'payment_reference'])-{''}
            ids['payments']|=set(t['payments'].loc[t['payments'].reference_number.isin(refs)|t['payments'].payment_id.isin(refs),'payment_id'])
        allocations=t['payment_allocations']
        passes=0
        for _ in range(12):
            old=(set(ids['invoices']),set(ids['payments']))
            a=allocations.loc[allocations.invoice_id.isin(ids['invoices'])|allocations.payment_id.isin(ids['payments'])]
            ids['invoices']|=set(a.invoice_id);ids['payments']|=set(a.payment_id)
            passes+=1
            if old==(ids['invoices'],ids['payments']):break
        else:raise ValueError('Allocation component did not close within the bounded search')
        inv=t['invoices'].loc[t['invoices'].invoice_id.isin(ids['invoices'])]
        pay=t['payments'].loc[t['payments'].payment_id.isin(ids['payments'])]
        refs=(set(pay.reference_number)|ids['payments'])-{''}
        ids['bank_transactions']|=set(t['bank_transactions'].loc[t['bank_transactions'].payment_reference.isin(refs),'bank_transaction_id'])
        vendors=set(inv.vendor_id)|set(pay.vendor_id)
        e=Evidence('finrca',kind,identity)
        root=t[table].loc[t[table][idkey].eq(identity)]
        if root.empty:raise ValueError('Missing primary financial record')
        primary=[e.add(table,r,'primary') for r in root.to_dict('records')]
        for name,keycol in [('invoices','invoice_id'),('payments','payment_id'),('bank_transactions','bank_transaction_id')]:
            for r in t[name].loc[t[name][keycol].isin(ids[name])].sort_values(keycol).to_dict('records'):e.add(name,r,'explicit_operational_link')
        for r in a.sort_values(['payment_id','invoice_id']).to_dict('records'):
            e.add('payment_allocations',r,'explicit_allocation',r['payment_id']+'|'+r['invoice_id'])
        for name in ['vendors','vendor_change_log']:
            for r in t[name].loc[t[name].vendor_id.isin(vendors)].sort_values(KEYS[name]).to_dict('records'):e.add(name,r,'vendor_context')
        # GL joins use linked source transactions, not the entire vendor hub.
        gl=t['gl_entries'].loc[t['gl_entries'].source_transaction_id.isin(ids['invoices']|ids['payments'])|t['gl_entries'].journal_id.isin(ids['gl_entries'])]
        gl_returned=gl.sort_values(['journal_id','journal_line_id']).head(20)
        for r in gl_returned.to_dict('records'):e.add('gl_entries',r,'source_transaction_link')
        # Candidate duplicate invoices stay separate from authoritative allocation links.
        for _,r in inv.iterrows():
            candidates=t['invoices'].loc[t['invoices'].vendor_id.eq(r.vendor_id)&t['invoices'].currency.eq(r.currency)&~t['invoices'].invoice_id.isin(ids['invoices'])].copy()
            candidates['gap']=(pd.to_numeric(candidates.invoice_total)-float(r.invoice_total)).abs()
            for c in candidates.sort_values(['gap','invoice_id']).head(2).drop(columns='gap').to_dict('records'):e.add('invoices',c,'similarity_candidate_not_confirmed_link')
        for _,r in inv.iterrows():
            ia=e.lookup[('invoices',str(r.invoice_id))]
            aa=allocations.loc[allocations.invoice_id.eq(r.invoice_id)]
            returned=set(aa.payment_id)<=ids['payments']
            relevant=t['payments'].loc[t['payments'].payment_id.isin(set(aa.payment_id))]
            same_currency=bool(relevant.payment_currency.eq(r.currency).all())
            summed=total(aa.allocated_amount)
            residual=money(r.invoice_total)-summed if summed is not None and same_currency else None
            aliases=[ia]+[e.lookup[('payment_allocations',str(x.payment_id)+'|'+str(x.invoice_id))] for x in aa.itertuples()]
            e.fact('invoice_allocation_balance',{'invoice_total':r.invoice_total,'allocated_total':str(summed) if summed is not None else None,
                'residual':str(residual) if residual is not None else None,'currency':r.currency,'allocation_rows':len(aa),
                'all_allocations_returned':bool(returned),'same_currency':same_currency,'invoice_status':r.status},r.currency,aliases,
                'Yerel snapshot içindeki fatura ve tüm tahsislerin kesin toplamı; kısmi ödeme tek başına hata değildir.')
            if str(r.invoice_id)==identity and kind=='invoice':e.coverage['primary_invoice_balanced']=bool(returned and same_currency and residual==0 and len(aa))
            if residual is not None and residual!=0 and str(r.status).lower()=='paid':e.signals.append('paid_invoice_allocation_residual')
        for _,r in pay.iterrows():
            pa=e.lookup[('payments',str(r.payment_id))]
            aa=allocations.loc[allocations.payment_id.eq(r.payment_id)]
            related=t['invoices'].loc[t['invoices'].invoice_id.isin(set(aa.invoice_id))]
            e.fact('payment_invoice_links',{'allocation_rows':len(aa),'linked_invoices_found':len(related),
                'cancelled_invoice_count':int(related.status.str.lower().isin(['cancelled','canceled','void']).sum()),
                'settlement_status':r.settlement_status},'records',[pa]+[e.lookup[('invoices',str(v))] for v in related.invoice_id],
                'İlgili faturalar ve tahsis bağlantıları; eksik bağlantı, kapalı snapshot kapsamıyla sınırlıdır.')
            if not len(aa):e.signals.append('payment_without_snapshot_allocation')
            bank=t['bank_transactions'].loc[t['bank_transactions'].payment_reference.isin({r.reference_number,r.payment_id}-{''})]
            for _,b in bank.iterrows():
                ba=e.lookup[('bank_transactions',str(b.bank_transaction_id))]
                gap=money(r.payment_amount)-money(b.amount) if r.payment_currency==b.currency and money(b.amount) is not None and money(r.payment_amount) is not None else None
                e.fact('payment_bank_comparison',{'payment_amount':r.payment_amount,'bank_amount':b.amount,'difference':str(gap) if gap is not None else None,
                    'same_currency':r.payment_currency==b.currency,'bank_direction':b.direction,'bank_status':b.status,'bank_transaction_type':b.transaction_type},r.payment_currency,[pa,ba],
                    'Açık ödeme referansıyla bağlı banka–ERP tutar karşılaştırması; fark varsa bu görevde account_matching ailesindedir.')
                if gap is not None and gap!=0:e.signals.append('bank_erp_amount_difference')
            v=t['vendors'].loc[t['vendors'].vendor_id.eq(r.vendor_id)]
            history=t['vendor_change_log'].loc[t['vendor_change_log'].vendor_id.eq(r.vendor_id)&t['vendor_change_log'].field_changed.str.lower().isin(['bank_account_token','bank_account_id','bank_account'])].copy()
            before=history.loc[history.changed_at.le(r.payment_date+'T23:59:59')].sort_values('changed_at')
            after=history.loc[history.changed_at.gt(r.payment_date+'T23:59:59')].sort_values('changed_at')
            expected=str(before.iloc[-1].new_value) if len(before) else str(after.iloc[0].old_value) if len(after) else str(v.iloc[0].bank_account_token) if len(v) else None
            refs_alias=[pa]+[e.lookup[('vendor_change_log',str(c))] for c in history.change_id]
            if len(v):refs_alias.append(e.lookup[('vendors',str(v.iloc[0].vendor_id))])
            e.fact('payment_account_at_date',{'matches_observed_effective_account':r.bank_account_id==expected if expected is not None else None,
                   'account_history_events':len(history),'payment_date':r.payment_date,'expected_account_basis':'latest_pre_payment_change_or_earliest_future_old_value_or_snapshot_master'},'boolean_and_date',refs_alias,
                   'Tarihsel değişiklik kayıtlarından türetilen ödeme tarihinde gözlenen hesap eşleşmesi; kesin banka ret nedeni değildir.')
            if expected is not None and r.bank_account_id!=expected:e.signals.append('payment_account_conflict')
        # Cross-invoice comparison facts remain similarity evidence, never injected labels.
        for record in [x for x in e.records if x['table']=='invoices' and x['role']=='similarity_candidate_not_confirmed_link']:
            c=record['fields']
            for _,r in inv.loc[inv.vendor_id.eq(c['vendor_id'])&inv.currency.eq(c['currency'])].iterrows():
                gap=abs(money(r.invoice_total)-money(c['invoice_total']))/max(abs(money(r.invoice_total)),Decimal(1))
                days=abs((pd.Timestamp(r.invoice_date)-pd.Timestamp(c['invoice_date'])).total_seconds()/86400)
                e.fact('invoice_candidate_comparison',{'relative_amount_difference_pct':round(float(gap)*100,6),'elapsed_days':round(days,6),
                    'same_invoice_number':r.invoice_number==c['invoice_number'],'same_currency':True},'percent_and_days',
                    [e.lookup[('invoices',str(r.invoice_id))],record['evidence_alias']],'Aynı satıcının ayrı belge adayıyla karşılaştırması; kesin tekrar bağı değildir.')
                if gap<=Decimal('.03') and days<=14:e.signals.append('near_amount_recent_invoice')
        e.coverage.update({'retrospective_snapshot':True,'explicit_allocation_passes':passes,'linked_invoice_count':len(inv),
            'linked_payment_count':len(pay),'gl_rows_available':len(gl),'gl_rows_returned':len(gl_returned),
            'all_local_allocations_in_component_returned':True,'free_text_reason_and_duplicate_flags_excluded':True,
            'complete_required_evidence_verified':False,'scope_note':'Açık bağlantılara dayalı yerel arama; tüm gerçek dünya kanıtı iddiası değildir.'})
        return e.finish(primary)
