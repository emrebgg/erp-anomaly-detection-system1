"""Whitelisted operational predictors; IDs are reference keys, never columns."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math

import numpy as np

SUPPORTED = {'synb2b','sap_accounting','sap_changes','erpsim','eu_cartels','card_payments_real','ieee_cis_real'}
FORBIDDEN = ('fraud','label','expected','ground_truth','answer','cartel_id','is_cartel',
             'template','process_label','description')
IDENTIFIERS = {'row_id','transaction_id','invoice_id','buyer_id','supplier_id','bidder_id',
               'supplier_bank_account','OBJECTID','CHANGENR','BELNR','BUZEI','Prozess','_instance_id','instance_id'}


def number(value):
    try:
        n=float(value)
        return n if math.isfinite(n) else np.nan
    except (ValueError,TypeError): return np.nan


def ratio(a,b):
    a,b=number(a),number(b)
    return a/b if math.isfinite(a) and math.isfinite(b) and abs(b)>1e-9 else np.nan


def entity_key(value):
    if value is None or isinstance(value,bool) or isinstance(value,float) and not math.isfinite(value):return None
    key=str(value)
    return key if key.strip() else None


def source_values(case,record):
    values=record['values']
    return dict(zip(case['record_fields'],values,strict=True)) if isinstance(values,list) else values


def learning_values(case,entry):
    values=case.get('learning_values',{})
    schema=entry.get('learning',{})
    return dict(zip(schema.get('numeric',[])+schema.get('categorical',[]),values,strict=True)) if isinstance(values,list) else values


def ledger(case):
    rows=[source_values(case,r) for r in case['records']]
    amounts=np.array([number(r.get('Betrag Hauswaehr')) for r in rows])
    quantities=np.array([number(r.get('Menge')) for r in rows])
    sides=[str(r.get('Soll/Haben-Kennz_','')) for r in rows]
    total=float(np.nansum(abs(amounts)))
    debit=float(np.nansum([abs(a) for a,s in zip(amounts,sides) if s=='S']))
    credit=float(np.nansum([abs(a) for a,s in zip(amounts,sides) if s=='H']))
    return {'rows':len(rows),'absolute_amount':total,'absolute_quantity':float(np.nansum(abs(quantities))),
        'amount_max':float(np.nanmax(abs(amounts))) if np.isfinite(amounts).any() else np.nan,
        'amount_min':float(np.nanmin(abs(amounts))) if np.isfinite(amounts).any() else np.nan,
        'amount_std':float(np.nanstd(amounts)) if np.isfinite(amounts).any() else np.nan,
        'debit_count':sides.count('S'),'credit_count':sides.count('H'),
        'debit_amount':debit,'credit_amount':credit,'net_balance':debit-credit,
        'imbalance_ratio':ratio(abs(debit-credit),total),'unit_amount':ratio(total,np.nansum(abs(quantities))),
        'zero_quantity_count':int((quantities==0).sum()),'negative_quantity_count':int((quantities<0).sum()),
        'transaction_types':'|'.join(sorted({str(r.get('Transaktionsart','')) for r in rows}))}


def partition_key(case,entry):
    if case.get('partition_group_id'): return str(case['partition_group_id'])
    if entry.get('id')=='erpsim':
        # Bind identical model-visible document summaries across source runs.
        payload={k:(None if isinstance(v,float) and not math.isfinite(v) else v) for k,v in {**ledger(case),**learning_values(case,entry)}.items()}
        return 'ledger_pattern:'+sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return str(case['group_id'])


def _entity_value(values, field):
    if field == 'card1_addr1':
        c1 = entity_key(values.get('card1')) or '__missing__'
        a1 = entity_key(values.get('addr1')) or '__missing__'
        return f'{c1}_{a1}'
    return entity_key(values.get(field))


class OperationalFeatures:
    def __init__(self,entry): self.entry=entry

    def fit(self,cases):
        self.counts={};self.medians={};self.bank_suppliers=defaultdict(set);self.supplier_banks=defaultdict(Counter)
        self.pair_counts=Counter();self.bidder_buyers=defaultdict(set);self.buyer_bidders=defaultdict(set)
        self.bidder_single_counts=Counter();self.country_year_medians={}
        self.reference_count=len(cases)
        if self.entry['id']=='synb2b':
            fields=('supplier_id','buyer_id','invoice_id','supplier_bank_account')
        elif self.entry['id']=='eu_cartels': fields=('buyer_id','bidder_id')
        elif self.entry['id']=='ieee_cis_real': fields=('card1','P_emaildomain','R_emaildomain','addr1','card1_addr1')
        else: fields=()
        for field in fields:
            self.counts[field]=Counter(key for c in cases if (key:=_entity_value(c['values'],field)) is not None)
        for field in fields:
            values=defaultdict(list)
            for c in cases:
                key=_entity_value(c['values'],field)
                if key is None:continue
                n=number(c['values'].get('amount',c['values'].get('bid_price',c['values'].get('TransactionAmt'))))
                if math.isfinite(n):values[key].append(n)
            self.medians[field]={k:float(np.median(v)) for k,v in values.items()}
        if self.entry['id']=='synb2b':
            for c in cases:
                v=c['values'];bank=entity_key(v.get('supplier_bank_account'));supplier=entity_key(v.get('supplier_id'))
                if bank and supplier:self.bank_suppliers[bank].add(supplier);self.supplier_banks[supplier][bank]+=1
        if self.entry['id']=='eu_cartels':
            cy_values=defaultdict(list)
            for c in cases:
                v=c['values'];buyer=entity_key(v.get('buyer_id'));bidder=entity_key(v.get('bidder_id'))
                if buyer and bidder:
                    self.pair_counts[(buyer,bidder)]+=1
                    self.bidder_buyers[bidder].add(buyer)
                    self.buyer_bidders[buyer].add(bidder)
                if bidder and number(v.get('lot_bidscount'))==1:
                    self.bidder_single_counts[bidder]+=1
                bp=number(v.get('bid_price'))
                cy=f"{v.get('country') or '__missing__'}_{v.get('tender_year')}"
                if math.isfinite(bp):cy_values[cy].append(bp)
            self.country_year_medians={k:float(np.median(vals)) for k,vals in cy_values.items()}
        return self

    def row(self,case):
        entry=self.entry;v=case['values'];identity=entry['id'];out={}
        if identity.startswith('sap_'):
            schema=entry.get('learning',{})
            for field in schema.get('numeric',[])+schema.get('categorical',[]):
                if field in IDENTIFIERS or any(s in field.lower() for s in FORBIDDEN):
                    raise ValueError('Kimlik/etiket/senaryo model özelliği olamaz: '+field)
            values=learning_values(case,entry)
            out={f:number(values.get(f)) for f in schema.get('numeric',[])}
            out.update({f:str(values.get(f) or '__missing__') for f in schema.get('categorical',[])})
        elif identity=='erpsim':out={**ledger(case),**learning_values(case,entry)}
        else:
            for field in entry['numeric_fields']:
                if field in IDENTIFIERS or any(s in field.lower() for s in FORBIDDEN):raise ValueError('Etiket/kimlik özelliği reddedildi.')
                out[field]=number(v.get(field))
            for field in entry['categorical_fields']:
                if field in IDENTIFIERS or any(s in field.lower() for s in FORBIDDEN):raise ValueError('Etiket/kimlik özelliği reddedildi.')
                out[field]=str(v.get(field) or '__missing__')
        if identity=='synb2b':
            for field in entry.get('learning',{}).get('numeric',[]):
                if field in IDENTIFIERS or any(s in field.lower() for s in FORBIDDEN):raise ValueError('Kimlik/etiket yerel bağlam olamaz.')
                out[field]=number(learning_values(case,entry).get(field))
            out['amount_round_100']=float(math.isfinite(number(v.get('amount'))) and number(v.get('amount'))%100==0)
            bank=entity_key(v.get('supplier_bank_account'));supplier=entity_key(v.get('supplier_id'))
            counts=self.supplier_banks.get(supplier,{})
            modal=max(sorted(counts),key=lambda k:counts[k]) if counts else None
            out['supplier_bank_changed']=float(modal is not None and bank!=modal)
            out['supplier_bank_reference_known']=float(modal is not None)
            out['bank_distinct_suppliers']=len(self.bank_suppliers.get(bank,()))
        if identity=='eu_cartels':
            count=number(v.get('lot_bidscount'))
            out['lot_bidscount']=count if 0<count<=50 else np.nan
            out['single_bid']=float(count==1)
            bp=number(v.get('bid_price'))
            out['log_bid_price']=math.log1p(max(0.0,bp)) if math.isfinite(bp) else np.nan
            out['bid_to_estimate']=ratio(v.get('bid_price'),v.get('lot_estimatedprice'))
            out['final_to_estimate']=ratio(v.get('tender_finalprice'),v.get('tender_estimatedprice'))
            out['bid_to_tender_estimate']=ratio(v.get('bid_price'),v.get('tender_estimatedprice'))
            out['bid_to_tender_final']=ratio(v.get('bid_price'),v.get('tender_finalprice'))
            out['lot_to_tender_estimate']=ratio(v.get('lot_estimatedprice'),v.get('tender_estimatedprice'))
            out['tender_year']=number(v.get('tender_year'))
            buyer=entity_key(v.get('buyer_id'));bidder=entity_key(v.get('bidder_id'))
            pair_cnt=self.pair_counts.get((buyer,bidder),0) if (buyer and bidder) else 0
            buyer_cnt=self.counts.get('buyer_id',{}).get(buyer,0) if buyer else 0
            bidder_cnt=self.counts.get('bidder_id',{}).get(bidder,0) if bidder else 0
            out['pair_count']=float(pair_cnt)
            out['pair_share_buyer']=float(pair_cnt/buyer_cnt) if buyer_cnt>0 else 0.0
            out['pair_share_bidder']=float(pair_cnt/bidder_cnt) if bidder_cnt>0 else 0.0
            out['bidder_distinct_buyers']=float(len(self.bidder_buyers.get(bidder,()))) if bidder else 0.0
            out['buyer_distinct_bidders']=float(len(self.buyer_bidders.get(buyer,()))) if buyer else 0.0
            out['bidder_single_bid_rate']=float(self.bidder_single_counts.get(bidder,0)/bidder_cnt) if bidder_cnt>0 else 0.0
            cy=f"{v.get('country') or '__missing__'}_{v.get('tender_year')}"
            out['relative_bid_country_year']=ratio(v.get('bid_price'),self.country_year_medians.get(cy))
        if identity=='card_payments_real':
            amt=number(v.get('Amount'))
            out['amount_log1p']=math.log1p(max(0.0,amt)) if math.isfinite(amt) else np.nan
        if identity=='ieee_cis_real':
            amt=number(v.get('TransactionAmt'))
            out['amount_log1p']=math.log1p(max(0.0,amt)) if math.isfinite(amt) else np.nan
            out['amount_cents_frac']=(amt-math.floor(amt)) if math.isfinite(amt) else np.nan
            c1, c2, c13 = number(v.get('C1')), number(v.get('C2')), number(v.get('C13'))
            out['c1_over_c13'] = (c1 / (c13 + 1.0)) if (math.isfinite(c1) and math.isfinite(c13) and c13 >= 0) else np.nan
            out['c1_over_c2'] = (c1 / (c2 + 1.0)) if (math.isfinite(c1) and math.isfinite(c2) and c2 >= 0) else np.nan
            out['missing_field_count'] = float(sum(1 for f in entry['numeric_fields'] if not math.isfinite(number(v.get(f)))))
            # Card/address codes and e-mail domains as model inputs (not only as
            # training-reference keys). The chronological split keeps every
            # evaluation row later than training; codes can recur across that
            # boundary, so this partly learns known-entity risk, not only
            # transferable behaviour.
            for field in ('card1','addr1'):
                out['code:'+field]=number(v.get(field))
            for field in ('P_emaildomain','R_emaildomain'):
                out['domain:'+field]=str(v.get(field) or '__missing__')
        for field,counts in self.counts.items():
            key=_entity_value(v,field);out['reference_count:'+field]=counts.get(key,0)
            amount=v.get('amount',v.get('bid_price',v.get('TransactionAmt')))
            out['relative_amount:'+field]=ratio(amount,self.medians[field].get(key))
        return out

    def transform(self,cases):return [self.row(c) for c in cases]

    def fingerprint(self):
        # References may contain operational entity IDs, so expose only a hash.
        state={'counts':{k:dict(v) for k,v in self.counts.items()},'medians':self.medians,
               'banks':{k:sorted(v) for k,v in self.bank_suppliers.items()},
               'supplier_banks':{k:dict(v) for k,v in self.supplier_banks.items()}}
        if self.pair_counts:
            state['pair_counts']={f'{b}|{s}':n for (b,s),n in self.pair_counts.items()}
            state['bidder_buyers']={k:sorted(v) for k,v in self.bidder_buyers.items()}
            state['buyer_bidders']={k:sorted(v) for k,v in self.buyer_bidders.items()}
            state['bidder_single_counts']=dict(self.bidder_single_counts)
            state['country_year_medians']=self.country_year_medians
        return sha256(json.dumps(state,sort_keys=True,separators=(',',':')).encode()).hexdigest()
