"""Evidence-gated changes to ML, with no reliance on model confidence claims."""
from decimal import Decimal, InvalidOperation
from payables_system2.protocol import TARGETS


def nonzero(value):
    try:return value is not None and Decimal(str(value))!=0
    except (InvalidOperation,TypeError):return False


def supported_target(verdict,bundle):
    facts={f['id']:f for f in bundle['payload']['computed_facts']}
    cited={key for claim in verdict['claims'] for key in claim['fact_ids']}
    family=verdict['classification']
    for key in cited:
        f=facts[key];v=f['value'];kind=f['kind']
        if family=='invoice_repeat' and kind in ['transaction_comparison','invoice_candidate_comparison']:
            # Candidate-generation scope, fixed before evaluation; not a gold label.
            parties_match=(v.get('same_buyer') is True and v.get('same_supplier') is True) if kind=='transaction_comparison' else v.get('same_currency') is True
            if parties_match and v.get('relative_amount_difference_pct',100)<=3 and 0<=v.get('elapsed_days',1000)<=14:return True
        if family=='account_matching':
            if kind=='supplier_bank_history' and v.get('primary_account_seen') is False:return True
            if kind=='payment_account_at_date' and v.get('matches_observed_effective_account') is False:return True
            if kind=='payment_bank_comparison' and (nonzero(v.get('difference')) or v.get('same_currency') is False):return True
        if family=='payment_balance' and kind=='invoice_allocation_balance' and v.get('all_allocations_returned') and v.get('same_currency') and nonzero(v.get('residual')):return True
        if family=='payment_validity' and kind=='payment_invoice_links' and (v.get('allocation_rows')==0 or v.get('cancelled_invoice_count',0)>0):return True
    return False


def combine(row,response,bundle,rescue_only=False):
    baseline=row['baseline_class']
    result={'classification':baseline,'changed':False,'reason':'ML kararı korundu.'}
    if response.get('status')!='ok':
        result['reason']='LLM yanıtı doğrulanamadı; ML kararı korundu.'
        return result
    verdict=response['verdict'];predicted=verdict['classification']
    if predicted=='insufficient_evidence':
        result['reason']='LLM çekimser kaldı; ML kararı korundu.'
        return result
    if row['baseline_alarm']:
        if predicted in TARGETS and supported_target(verdict,bundle):
            result['classification']=predicted;result['reason']='Hedef alarmı korundu; türü kaynakla desteklenen LLM görüşüne göre değerlendirildi.'
        elif not rescue_only and predicted=='normal' and baseline in bundle['safe_downgrade_families']:
            facts={f['id']:f for f in bundle['payload']['computed_facts']}
            ids={i for c in verdict['counterevidence'] for i in c['fact_ids']}
            verified=any(facts[i]['kind']=='invoice_allocation_balance' and facts[i]['value'].get('all_allocations_returned')
                and facts[i]['value'].get('same_currency') and facts[i]['value'].get('residual') is not None
                and Decimal(str(facts[i]['value']['residual']))==0 for i in ids)
            if verified:
                result['classification']='normal';result['reason']='İlgili fatura tahsislerinin tam ve aynı para biriminde dengeli olduğu hesapla doğrulandı.'
        else:result['reason']='LLM görüşü, hedef alarmını kapatmak için gereken doğrulanmış karşı kanıtı sağlamadı.'
    else:
        routed=bool(bundle['candidate_signals'] or not row['available'] or row['score']>=.5*row['threshold'])
        if routed and predicted in TARGETS and supported_target(verdict,bundle):
            result['classification']=predicted;result['reason']='Etiketten bağımsız aday havuzunda hesaplanmış kaynak olgularıyla ek inceleme adayı bulundu.'
    result['changed']=result['classification']!=baseline
    return result
