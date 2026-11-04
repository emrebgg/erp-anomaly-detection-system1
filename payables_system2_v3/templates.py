"""Source-derived observations, explicitly separate from LLM and anomaly decisions."""
from decimal import Decimal,InvalidOperation
import json


def _show(value):
    if value is None:return 'bilinmiyor'
    if isinstance(value,bool):return 'evet' if value else 'hayır'
    return str(value)


def fact_statement(fact):
    v=fact.get('value')
    if not isinstance(v,dict):return fact.get('description','Gözlenen değer')+': '+_show(v)
    s=lambda key:_show(v.get(key))
    kind=fact['kind']
    if kind=='invoice_allocation_balance':
        return (f"Fatura toplamı {s('invoice_total')} {s('currency')}; tahsis toplamı {s('allocated_total')}; "
                f"kalan bakiye {s('residual')}. Fatura durumu: {s('invoice_status')}. "
                f"Yerel tahsisler tam: {s('all_allocations_returned')}; aynı para birimi: {s('same_currency')}. "
                "Açık veya kısmi ödeme bakiyesi tek başına yanlış işlem anlamına gelmez.")
    if kind=='payment_bank_comparison':
        return (f"ERP ödeme tutarı {s('payment_amount')}; banka tutarı {s('bank_amount')}; "
                f"verilen fark {s('difference')} {fact.get('unit') or ''}. "
                f"Aynı para birimi: {s('same_currency')}; banka durumu: {s('bank_status')}. Farkın nedeni ayrıca incelenmelidir.")
    if kind=='payment_account_at_date':
        return (f"{s('payment_date')} tarihindeki ödeme hesabının gözlenen tarihsel hesapla eşleşmesi: "
                f"{s('matches_observed_effective_account')}. Hesap değişikliği kaydı: {s('account_history_events')}. "
                "Bu gözlem yetkisiz değişiklik veya kesin banka ret nedeni kanıtı değildir.")
    if kind in ['transaction_comparison','invoice_candidate_comparison']:
        parties=(f"Aynı alıcı: {s('same_buyer')}; aynı satıcı: {s('same_supplier')}." if kind=='transaction_comparison'
                 else f"Aynı fatura numarası: {s('same_invoice_number')}; aynı para birimi: {s('same_currency')}.")
        return (f"Verilen tutar farkı %{s('relative_amount_difference_pct')}; zaman aralığı {s('elapsed_days')} gün. "
                +parties+" Benzerlik tek başına kesin mükerrerlik kanıtı değildir.")
    if kind=='payment_invoice_links':
        return (f"Tahsis satırı: {s('allocation_rows')}; bulunan bağlı fatura: {s('linked_invoices_found')}; "
                f"iptal edilmiş fatura: {s('cancelled_invoice_count')}. Ödeme durumu: {s('settlement_status')}.")
    if kind=='supplier_bank_history':
        return (f"Satıcının önceki kayıt sayısı: {s('prior_records')}; birincil hesap geçmişte görülmüş: "
                f"{s('primary_account_seen')}; farklı hesap gözlemi: {s('different_account_records')}. "
                "Kaynak, hesap değişikliğinin yetkilendirildiğini tek başına göstermez.")
    return fact.get('description','Kaynak gözlemi')+': '+json.dumps(v,ensure_ascii=False)


def observations(payload):
    return [{'statement':fact_statement(f),'fact_ids':[f['id']],
             'evidence_aliases':list(f['evidence_aliases']),'policy_ids':[]}
            for f in payload.get('computed_facts',[])]


def _nonzero(value):
    try:return value is not None and Decimal(str(value))!=0
    except (InvalidOperation,ValueError):return False


def fallback_verdict(payload,reason='LLM açıklaması doğrulanamadı.'):
    facts=payload.get('computed_facts',[]);primary=set(payload.get('primary_record',{}).get('evidence_aliases',[]))
    def priority(f):
        v=f.get('value');v=v if isinstance(v,dict) else {}
        positive=(v.get('matches_observed_effective_account') is False or v.get('primary_account_seen') is False
                  or _nonzero(v.get('difference')) or _nonzero(v.get('residual')))
        return (not positive,not bool(primary&set(f['evidence_aliases'])),f['id'])
    selected=sorted(facts,key=priority)[:3]
    claims=observations({'computed_facts':selected})
    if not claims:
        aliases=list(primary) or [r['evidence_alias'] for r in payload.get('records',[])[:1]]
        if not aliases:raise ValueError('A source record is required for any explanation')
        claims=[{'statement':'Birincil kaynak kayıt mevcut; karşılaştırma için hesaplanmış olgu bulunmuyor.',
                 'fact_ids':[],'evidence_aliases':sorted(aliases),'policy_ids':[]}]
    return {'classification':'insufficient_evidence',
        'summary':reason+' Aşağıdaki gözlemler kaynak alanlarından kodla üretilmiştir; anomali veya kesin neden kararı vermez.',
        'claims':claims,'counterevidence':[],
        'missing_information':['Bu görünüm için kontrolleri geçen bir LLM gerekçesi yok; açıklamanın anlam doğruluğu insan incelemesi gerektirir.'],
        'recommended_actions':['Kaynak kayıtlarını ve karşılaştırılan işlemlerin ilişkisini inceleyin.',
                               'Gözlenen farkın meşru işlem bağlamını ve eksik belge bağlantılarını doğrulayın.']}
