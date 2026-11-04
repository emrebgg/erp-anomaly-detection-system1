"""Scope comes from the research question, never from test performance."""
import hashlib
import json

VERSION = 'payables_pilot_v1'
ORIGIN = 'joint_finance_v2'
METHODS = ('joint_catboost', 'joint_hgb')
SOURCES = ('synb2b', 'finrca')
COHORTS = {
    'synb2b': [f'synb2b_{s}' for s in (2026102131, 2026102132, 2026102133)],
    'finrca': [f'finrca_{s}' for s in (2026102121, 2026102122, 2026102123)],
}
FAMILIES = [
    {'id': 'invoice_repeat', 'name': 'Fatura tekrarı',
     'question': 'Aynı fatura veya yakın tutarlı bir tekrar var mı?',
     'labels': {'synb2b': ['T2_invoice_cycling'], 'finrca': ['F01_DUPLICATE_INVOICE']},
     'fields': {'synb2b': ['invoice_id', 'buyer_id', 'supplier_id', 'timestamp', 'amount'],
                'finrca': ['invoices.invoice_id', 'invoices.vendor_id', 'invoices.invoice_number', 'invoices.invoice_total', 'invoices.currency', 'invoices.invoice_date']},
     'exception': 'Dönemsel, farklı referanslı faturalar aynı tutarda olabilir.'},
    {'id': 'payment_validity', 'name': 'Ödeme geçerliliği ve tekrarı',
     'question': 'Ödeme geçerli bir faturaya bağlanıyor mu; aynı fatura iki kez ödenmiş mi?',
     'labels': {'synb2b': [], 'finrca': ['F05_PAYMENT_WITHOUT_VALID_INVOICE', 'F06_INVOICE_PAID_TWICE']},
     'fields': {'synb2b': [], 'finrca': ['payments.payment_id', 'payments.payment_amount', 'payment_allocations.payment_id', 'payment_allocations.invoice_id', 'payment_allocations.allocated_amount', 'invoices.status']},
     'exception': 'Planlı taksitler ve birden fazla faturanın tek ödemede kapatılması geçerli olabilir.'},
    {'id': 'payment_balance', 'name': 'Fatura–ödeme bakiyesi',
     'question': 'Kalan bakiye, ödeme dağıtımı ve fatura durumu birbiriyle tutarlı mı?',
     'labels': {'synb2b': [], 'finrca': ['F07_PARTIAL_PAYMENT_RESIDUAL_BALANCE']},
     'fields': {'synb2b': [], 'finrca': ['invoices.invoice_total', 'invoices.currency', 'invoices.status', 'payment_allocations.allocated_amount', 'payments.payment_currency', 'payments.settlement_status']},
     'exception': 'İzin verilen kısmi ödeme, iade ve kur/ücret kayıtları ayrıca incelenir.'},
    {'id': 'account_matching', 'name': 'Satıcı hesabı ve ödeme eşleşmesi',
     'question': 'Ödeme hesabı, tarihsel satıcı bilgisi ve banka eşleşmesi tutarlı mı?',
     'labels': {'synb2b': ['T5_wire_redirection'], 'finrca': ['F11_VENDOR_MASTER_CHANGE_CONFLICT', 'F14_BANK_ERP_AMOUNT_MISMATCH', 'F15_INCORRECT_PAYMENT_BANK_MATCH']},
     'fields': {'synb2b': ['supplier_id', 'supplier_bank_account', 'timestamp'],
                'finrca': ['vendors.bank_account_token', 'vendor_change_log.old_value', 'vendor_change_log.new_value', 'vendor_change_log.changed_at', 'payments.reference_number', 'bank_transactions.payment_reference', 'bank_transactions.counterparty_token', 'bank_transactions.amount']},
     'exception': 'Meşru hesap değişikliği, eşleşmiş banka ücreti ve toplu ödemeler hata olmayabilir.'},
]
OUTSIDE = {
    'synb2b': ['T1_vendor_injection', 'T3_payment_term_manipulation', 'T4_shell_supplier_ring'],
    'finrca': ['F02_PO_INVOICE_AMOUNT_MISMATCH', 'F03_QUANTITY_MISMATCH',
               'F04_INCORRECT_VENDOR_ASSOCIATION', 'F08_APPROVAL_WORKFLOW_FAILURE',
               'F09_GL_POSTING_MISMATCH', 'F10_WRONG_ACCOUNTING_PERIOD',
               'F12_ERP_PAYMENT_MISSING_FROM_BANK', 'F13_BANK_TRANSACTION_MISSING_FROM_ERP'],
}
LEGISLATION = [
    {'id': 'vuk', 'name': 'VUK', 'topic': 'Belge ve kayıt incelemesi',
     'status': 'not_evaluated',
     'needed': ['Türkiye için belge türü ve taraf bilgileri', 'İlgili olay ve kayıt tarihleri', 'İşlem tarihinde geçerli madde ve istisna eşlemesi', 'Uzman doğrulaması'],
     'source_url': 'https://gib.gov.tr/mevzuat/arama?tur=vergi-mevzuati'},
    {'id': 'kdv', 'name': 'KDV', 'topic': 'Vergi verisi ve hukuki dayanak',
     'status': 'not_evaluated',
     'needed': ['Matrah, vergi tutarı ve oran', 'Mal/hizmet türü ve işlem tarihi', 'İstisna, tevkifat ve taraf statüleri', 'Geçerli düzenleme ve uzman doğrulaması'],
     'source_url': 'https://gib.gov.tr/mevzuat/arama?tur=vergi-mevzuati'},
    {'id': 'masak', 'name': 'MASAK', 'topic': 'Yükümlü ve işlem bağlamı',
     'status': 'not_evaluated',
     'needed': ['İşletmenin yükümlü ve sektör statüsü', 'Taraf/işlem amacı ve risk bağlamı', 'İlgili güncel sektör rehberi', 'Yetkili uzman değerlendirmesi'],
     'source_url': 'https://masak.hmb.gov.tr/yukumlulukler'},
]


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def catalog():
    content = {'version': VERSION, 'department': 'Muhasebe / finans',
        'process': 'Satıcı faturası ve ödeme mutabakatı', 'families': FAMILIES,
        'outside_labels': OUTSIDE, 'sources': list(SOURCES), 'cohorts': COHORTS,
        'legislation': LEGISLATION, 'later': ['TTK', 'KGK', 'TMS/TFRS', 'KVKK'],
        'family_origin': 'publisher_evaluation_label_only', 'model_predicts_family': False,
        'scope': 'retrospective_diagnostic_on_previously_seen_frozen_tests',
        'operational_scope_discovery': False, 'legal_validation': False}
    return {**content, 'contract_sha256': digest(content)}


def classify(source, label, y):
    if source not in SOURCES or type(y) is not int or y not in (0, 1):
        raise ValueError('Unknown source or nonbinary evaluation label')
    if y == 0:
        if label != ('' if source == 'synb2b' else 'NO_FAILURE'):
            raise ValueError('Negative row has an unexpected publisher label')
        return 'normal', None
    for family in FAMILIES:
        if label in family['labels'][source]:
            return 'target', family['id']
    if label in OUTSIDE[source]:
        return 'outside', None
    raise ValueError('Unregistered publisher label; update scope explicitly')
