import type { Row } from './api/types'

export type ColType =
  | 'id'
  | 'ref'
  | 'reqref'
  | 'text'
  | 'date'
  | 'optdate'
  | 'money'
  | 'money0'
  | 'optmoney'
  | 'qty'
  | 'price'
  | 'int'
  | 'optint'
  | 'bool'
  | 'enum'
  | 'currency'

export interface Col {
  key: string
  label: string
  type: ColType
  options?: Record<string, string>
  explicit?: boolean
  refTable?: string
  max?: number
  min?: number
  width?: number
  hint?: string
  advanced?: boolean
  defaultValue?: unknown
}

export interface TableDef {
  key: string
  label: string
  singular: string
  max: number
  cols: Col[]
  parent?: { table: string; field: string }
  completeFlag?: { key: string; label: string }
}

const YN = { unknown: 'Bilinmiyor', yes: 'Evet', no: 'Hayır' }
const COND = { unknown: 'Bilinmiyor', met: 'Karşılandı', not_met: 'Karşılanmadığı bildirildi' }
const VAT = { unknown: 'Bilinmiyor', excluding_vat: 'KDV hariç', including_vat: 'KDV dahil' }
const SPECIAL = { unknown: 'Bilinmiyor', none_declared: 'Yok (beyan)', present: 'Var' }
const CATEGORY = { unknown: 'Bilinmiyor', goods: 'Mal', services: 'Hizmet', works: 'Yapım' }

const id = (label = 'Kayıt no'): Col => ({ key: 'id', label, type: 'id', width: 130 })
const cur: Col = { key: 'currency', label: 'Para birimi', type: 'currency', width: 90, defaultValue: 'TRY' }

export const ORDER_METHOD = {
  unknown: 'Bilinmiyor',
  open: 'Açık ihale',
  restricted: 'Belli istekliler arasında ihale',
  negotiated: 'Pazarlık usulü',
  direct_22d: 'Doğrudan temin · 22/d',
  direct_22f: 'Doğrudan temin · 22/f',
  other: 'Diğer',
}
export const MEDICAL_CATEGORY = {
  unknown: 'Bilinmiyor',
  medicine: 'İlaç',
  vaccine: 'Aşı',
  serum: 'Serum',
  antiserum: 'Antiserum',
  blood: 'Kan',
  blood_product: 'Kan ürünü',
  orthosis: 'Ortez',
  prosthesis: 'Protez',
  medical_consumable: 'Tıbbi sarf malzemesi',
  test_consumable: 'Test / tetkik sarfı',
  device: 'Tıbbi cihaz',
  non_medical: 'Tıbbi olmayan ürün',
  mixed: 'Karışık',
}
export const MEDICAL_REASON = {
  unknown: 'Bilinmiyor',
  non_stockable: 'Stoklanması ekonomik olmayan ürün',
  emergency: 'Acil durumda kullanılacak ürün',
  patient_specific: 'Uygulamada hastaya göre belirlenen ürün',
  test_consumable: 'Test / tetkik sarfı',
  other: 'Diğer',
}

export const ORDERS: TableDef = {
  key: 'orders',
  label: 'Siparişler',
  singular: 'Sipariş',
  max: 200,
  cols: [
    id(),
    { key: 'buyer_id', label: 'Alıcı', type: 'id', width: 120 },
    { key: 'supplier_id', label: 'Tedarikçi', type: 'id', width: 120 },
    { key: 'date', label: 'Tarih', type: 'date' },
    { key: 'amount', label: 'Tutar', type: 'money' },
    cur,
    { key: 'method', label: 'Alım yöntemi', type: 'enum', options: ORDER_METHOD, defaultValue: 'unknown', width: 190 },
    { key: 'status', label: 'Durum', type: 'enum', options: { active: 'Aktif', cancelled: 'İptal' }, explicit: true },
    { key: 'need_id', label: 'İhtiyaç', type: 'ref', advanced: true },
    { key: 'vat_basis', label: 'KDV esası', type: 'enum', options: VAT, defaultValue: 'unknown', advanced: true },
    { key: 'approval_date', label: 'Onay tarihi', type: 'optdate', advanced: true },
    { key: 'approval_reference', label: 'Onay belgesi', type: 'text', max: 240, advanced: true },
    { key: 'market_research_date', label: 'Fiyat araştırması tarihi', type: 'optdate', advanced: true },
    { key: 'market_research_reference', label: 'Fiyat araştırması belgesi', type: 'text', max: 240, advanced: true },
    { key: 'procurement_documents_complete', label: 'Alım belgeleri tam', type: 'bool', advanced: true },
    {
      key: 'limit_location',
      label: 'İdarenin konumu',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', metropolitan: 'Büyükşehir sınırları içinde', other: 'Diğer idare' },
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'limit_location_reference', label: 'Konum belgesi', type: 'text', max: 500, advanced: true },
    {
      key: 'direct_22d_branch',
      label: '22/d dayanağı',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', monetary: 'Parasal limit kapsamı', representation: 'Temsil / ağırlama' },
      defaultValue: 'unknown',
      advanced: true,
    },
    {
      key: 'special_limit_review',
      label: 'Özel limit incelemesi',
      type: 'enum',
      options: { unknown: 'Henüz incelenmedi', standard: 'Standart limit', special: 'Özel / artırılmış limit' },
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'limit_basis_reference', label: 'Limit inceleme belgesi', type: 'text', max: 500, advanced: true },
    { key: 'medical_category', label: 'Tıbbi ürün grubu', type: 'enum', options: MEDICAL_CATEGORY, defaultValue: 'unknown', advanced: true },
    { key: 'medical_22f_reason', label: '22/f gerekçesi', type: 'enum', options: MEDICAL_REASON, defaultValue: 'unknown', advanced: true },
    { key: 'medical_reason_reference', label: 'Gerekçe belgesi', type: 'text', max: 240, advanced: true },
    {
      key: 'medical_conditions_recorded',
      label: 'Stoklama/aciliyet ayrı bildirildi',
      type: 'bool',
      advanced: true,
      hint: 'Koşulları ayrı bildirmek için etkinleştirin.',
    },
    { key: 'medical_stocking_condition', label: 'Stoklama koşulu', type: 'enum', options: YN, defaultValue: 'unknown', advanced: true },
    { key: 'medical_stocking_reference', label: 'Stoklama belgesi', type: 'text', max: 240, advanced: true },
    { key: 'medical_emergency_condition', label: 'Aciliyet koşulu', type: 'enum', options: YN, defaultValue: 'unknown', advanced: true },
    { key: 'medical_emergency_reference', label: 'Aciliyet belgesi', type: 'text', max: 240, advanced: true },
  ],
}

export const INVOICES: TableDef = {
  key: 'invoices',
  label: 'Faturalar',
  singular: 'Fatura',
  max: 200,
  cols: [
    id(),
    { key: 'buyer_id', label: 'Alıcı', type: 'id', width: 120 },
    { key: 'supplier_id', label: 'Tedarikçi', type: 'id', width: 120 },
    { key: 'invoice_no', label: 'Fatura no', type: 'ref' },
    { key: 'date', label: 'Tarih', type: 'date' },
    { key: 'amount', label: 'Tutar', type: 'money' },
    cur,
    { key: 'order_id', label: 'Sipariş', type: 'ref', refTable: 'orders' },
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { issued: 'Düzenlenmiş', cancelled: 'İptal', credit: 'Alacak notu' },
      explicit: true,
    },
  ],
}

export const PAYMENTS: TableDef = {
  key: 'payments',
  label: 'Ödemeler',
  singular: 'Ödeme',
  max: 200,
  completeFlag: { key: 'payments_complete', label: 'Ödeme kayıtları eksiksiz' },
  cols: [
    id(),
    { key: 'invoice_id', label: 'Fatura', type: 'reqref', refTable: 'invoices' },
    { key: 'date', label: 'Tarih', type: 'date' },
    { key: 'amount', label: 'Tutar', type: 'money' },
    cur,
    { key: 'bank_reference', label: 'Banka referansı', type: 'ref' },
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { completed: 'Tamamlanmış', pending: 'Bekliyor', reversed: 'Ters kayıt' },
      explicit: true,
    },
    {
      key: 'kind',
      label: 'Ödeme türü',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', settlement: 'Kesin ödeme', advance: 'Avans' },
      defaultValue: 'unknown',
    },
  ],
}

export const RECEIPTS: TableDef = {
  key: 'receipts',
  label: 'Teslim / kabul',
  singular: 'Kabul',
  max: 200,
  completeFlag: { key: 'receipts_complete', label: 'Kabul kayıtları eksiksiz' },
  cols: [
    id(),
    { key: 'order_id', label: 'Sipariş', type: 'reqref', refTable: 'orders' },
    { key: 'date', label: 'Tarih', type: 'date' },
    { key: 'accepted', label: 'Kabul onayı', type: 'bool', defaultValue: true },
    { key: 'committee_recorded', label: 'Komisyon kaydı var', type: 'bool', advanced: true },
    { key: 'committee_appointed_count', label: 'Görevli aktif üye', type: 'optint', min: 0, max: 199, advanced: true },
    { key: 'committee_chair', label: 'Başkan atandı mı?', type: 'enum', options: YN, defaultValue: 'unknown', advanced: true },
    { key: 'committee_specialist', label: 'Uzman üye atandı mı?', type: 'enum', options: YN, defaultValue: 'unknown', advanced: true },
    { key: 'committee_reserves', label: 'Yedek üye var mı?', type: 'enum', options: YN, defaultValue: 'unknown', advanced: true },
    {
      key: 'committee_only_interim_inspectors',
      label: 'Yalnız ara denetim personeli mi?',
      type: 'enum',
      options: YN,
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'committee_appointment_reference', label: 'Görevlendirme belgesi', type: 'text', max: 240, advanced: true },
    { key: 'committee_appointment_date', label: 'Görevlendirme tarihi', type: 'optdate', advanced: true },
    { key: 'committee_inspection_date', label: 'Muayene tarihi', type: 'optdate', advanced: true },
    { key: 'committee_attending_count', label: 'Katılan yetkili üye', type: 'optint', min: 0, max: 199, advanced: true },
    { key: 'committee_attendance_reference', label: 'Katılım belgesi', type: 'text', max: 240, advanced: true },
    { key: 'committee_notice_date', label: 'Bildirim tarihi', type: 'optdate', advanced: true },
    { key: 'committee_notice_reference', label: 'Bildirim belgesi', type: 'text', max: 240, advanced: true },
  ],
}

const lineBase = (parentKey: string, parentLabel: string, refTable: string): Col[] => [
  id('Kalem no'),
  { key: parentKey, label: parentLabel, type: 'reqref', refTable },
  { key: 'product_id', label: 'Ürün kodu', type: 'id' },
  { key: 'unit', label: 'Birim', type: 'id', width: 80 },
  { key: 'quantity', label: 'Miktar', type: 'qty' },
]

export const ORDER_LINES: TableDef = {
  key: 'order_lines',
  label: 'Sipariş kalemleri',
  singular: 'Sipariş kalemi',
  max: 400,
  completeFlag: { key: 'order_lines_complete', label: 'Sipariş kalemleri eksiksiz' },
  cols: [
    ...lineBase('order_id', 'Sipariş', 'orders'),
    { key: 'unit_price', label: 'Birim fiyat', type: 'price' },
    cur,
    { key: 'price_basis', label: 'KDV esası', type: 'enum', options: VAT, defaultValue: 'unknown' },
    { key: 'agreement_reference', label: 'Sözleşme referansı', type: 'text', max: 240, advanced: true },
  ],
}

export const INVOICE_LINES: TableDef = {
  key: 'invoice_lines',
  label: 'Fatura kalemleri',
  singular: 'Fatura kalemi',
  max: 400,
  completeFlag: { key: 'invoice_lines_complete', label: 'Fatura kalemleri eksiksiz' },
  cols: [
    ...lineBase('invoice_id', 'Fatura', 'invoices'),
    { key: 'order_line_id', label: 'Sipariş kalemi', type: 'ref', refTable: 'order_lines' },
    { key: 'unit_price', label: 'Birim fiyat', type: 'price' },
    cur,
    { key: 'price_basis', label: 'KDV esası', type: 'enum', options: VAT, defaultValue: 'unknown' },
    { key: 'kind', label: 'Kalem türü', type: 'enum', options: { charge: 'Borç kalemi', credit: 'Alacak kalemi' }, explicit: true },
    { key: 'credit_for_line_id', label: 'Asıl fatura kalemi', type: 'ref', refTable: 'invoice_lines', advanced: true },
    {
      key: 'credit_effect',
      label: 'Alacak düzeltme türü',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', quantity_correction: 'Miktar düzeltmesi', price_adjustment: 'Fiyat düzeltmesi' },
      defaultValue: 'unknown',
      advanced: true,
    },
  ],
}

export const RECEIPT_LINES: TableDef = {
  key: 'receipt_lines',
  label: 'Kabul / iade kalemleri',
  singular: 'Kabul kalemi',
  max: 400,
  completeFlag: { key: 'receipt_lines_complete', label: 'Kabul kalemleri eksiksiz' },
  cols: [
    ...lineBase('receipt_id', 'Kabul belgesi', 'receipts'),
    { key: 'order_line_id', label: 'Sipariş kalemi', type: 'ref', refTable: 'order_lines' },
    { key: 'event', label: 'Teslim / iade', type: 'enum', options: { delivery: 'Teslim', return: 'İade' }, explicit: true },
  ],
}

export const PROCUREMENT_TABLES = [ORDERS, INVOICES, PAYMENTS, RECEIPTS, ORDER_LINES, INVOICE_LINES, RECEIPT_LINES]

export const BANK_TRANSACTIONS: TableDef = {
  key: 'bank_transactions',
  label: 'Banka hareketleri',
  singular: 'Banka hareketi',
  max: 200,
  completeFlag: { key: 'bank_extract_complete', label: 'Banka dökümü eksiksiz' },
  cols: [
    id('Hareket no'),
    { key: 'date', label: 'Tarih', type: 'date' },
    { key: 'amount', label: 'Tutar', type: 'money' },
    cur,
    {
      key: 'direction',
      label: 'Yön',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', debit: 'Borç (çıkış)', credit: 'Alacak (giriş)' },
      defaultValue: 'unknown',
    },
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { posted: 'Kesinleşmiş', pending: 'Bekliyor', reversed: 'Ters kayıt' },
      explicit: true,
    },
    { key: 'buyer_id', label: 'Alıcı', type: 'text', max: 120 },
    { key: 'supplier_id', label: 'Tedarikçi', type: 'text', max: 120 },
    { key: 'bank_reference', label: 'Banka referansı', type: 'text', max: 120 },
    {
      key: 'transaction_type',
      label: 'İşlem türü',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', transfer: 'Havale/EFT', batch: 'Toplu ödeme' },
      defaultValue: 'unknown',
      advanced: true,
    },
    {
      key: 'purpose',
      label: 'Amaç',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', procurement: 'Satın alma', other: 'Diğer' },
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'account_id', label: 'Hesap', type: 'text', max: 120, advanced: true },
    { key: 'transaction_key', label: 'İşlem anahtarı', type: 'text', max: 120, advanced: true },
    { key: 'source_reference', label: 'Kaynak belge', type: 'text', max: 240, advanced: true },
    { key: 'party_mapping_reference', label: 'Taraf eşleme belgesi', type: 'text', max: 240, advanced: true },
    { key: 'reversal_of_id', label: 'Ters kaydı olduğu hareket', type: 'ref', refTable: 'bank_transactions', advanced: true },
  ],
}

export const ALLOCATIONS: TableDef = {
  key: 'allocations',
  label: 'Ödeme ve banka bağlantıları',
  singular: 'Bağlantı',
  max: 400,
  completeFlag: { key: 'allocations_complete', label: 'Bağlantılar eksiksiz' },
  cols: [
    id('Bağlantı no'),
    { key: 'payment_id', label: 'ERP ödemesi', type: 'reqref', refTable: 'payments' },
    { key: 'bank_transaction_id', label: 'Banka hareketi', type: 'reqref', refTable: 'bank_transactions' },
    { key: 'reference', label: 'Referans', type: 'text', max: 240 },
  ],
}

export const PAYMENT_TABLES = [INVOICES, PAYMENTS, BANK_TRANSACTIONS, ALLOCATIONS]

export const TENDERS: TableDef = {
  key: 'tenders',
  label: 'İhaleler',
  singular: 'İhale',
  max: 40,
  cols: [
    id('İhale kimliği'),
    {
      key: 'procedure',
      label: 'Usul',
      type: 'enum',
      options: {
        unknown: 'Bilinmiyor',
        open: 'Açık ihale',
        restricted: 'Belli istekliler',
        negotiated_21b: 'Pazarlık · 21/b',
        negotiated_21c: 'Pazarlık · 21/c',
        negotiated_other: 'Pazarlık · diğer',
        direct_22d: 'Doğrudan temin · 22/d',
        direct_22f: 'Doğrudan temin · 22/f',
      },
      defaultValue: 'unknown',
      width: 170,
    },
    { key: 'approval_date', label: 'İhale kararı onayı', type: 'optdate' },
    { key: 'approval_reference', label: 'Onay belgesi', type: 'text', max: 240 },
    { key: 'contract_date', label: 'Sözleşme imza tarihi', type: 'optdate' },
    { key: 'contract_reference', label: 'Sözleşme belgesi', type: 'text', max: 240 },
    { key: 'participant_count', label: 'İstekli sayısı', type: 'int', min: 1, max: 200, defaultValue: 1 },
    { key: 'notifications_complete', label: 'Bildirimler eksiksiz', type: 'bool' },
    { key: 'special_regime', label: 'Özel rejim', type: 'enum', options: SPECIAL, defaultValue: 'unknown' },
    {
      key: 'complaint_status',
      label: 'Şikâyet',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', none_declared: 'Yok (beyan)', pending: 'Bekleyen başvuru' },
      defaultValue: 'unknown',
    },
  ],
}
export const NOTICES: TableDef = {
  key: 'notices',
  label: 'İsteklilere bildirimler',
  singular: 'Bildirim',
  max: 400,
  parent: { table: 'tenders', field: 'notices' },
  cols: [
    { key: '__parent', label: 'İhale', type: 'reqref', refTable: 'tenders' },
    { key: 'recipient_id', label: 'Muhatap istekli', type: 'id' },
    { key: 'notice_date', label: 'Tebliğ tarihi', type: 'optdate' },
    { key: 'reference', label: 'Tebliğ belgesi', type: 'text', max: 240 },
  ],
}
export const TENDER_TABLES = [TENDERS, NOTICES]

export const CONTRACTS: TableDef = {
  key: 'contracts',
  label: 'Sözleşmeler',
  singular: 'Sözleşme',
  max: 40,
  cols: [
    id('Sözleşme no'),
    { key: 'contract_date', label: 'Sözleşme tarihi', type: 'date' },
    { key: 'amount', label: 'Sözleşme bedeli', type: 'money' },
    cur,
    {
      key: 'contract_scope',
      label: '4735 kapsamı',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', included: 'Dahil', exempt: 'Kapsam dışı' },
      defaultValue: 'unknown',
    },
    {
      key: 'subject',
      label: 'Konu',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', goods: 'Mal', services: 'Hizmet', construction: 'Yapım' },
      defaultValue: 'unknown',
    },
    {
      key: 'pricing',
      label: 'Bedel türü',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', unit_price: 'Birim fiyat', lump_sum: 'Götürü bedel', mixed: 'Karma' },
      defaultValue: 'unknown',
    },
    {
      key: 'procurement_method',
      label: 'Alım yöntemi',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', tender: 'İhale', direct: 'Doğrudan temin' },
      defaultValue: 'unknown',
    },
    {
      key: 'amount_basis',
      label: 'Bedel esası',
      type: 'enum',
      options: {
        unknown: 'Bilinmiyor',
        original_contract_prices_excluding_vat: 'İlk sözleşme fiyatları, KDV hariç',
        other: 'Diğer',
      },
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'special_regime', label: 'Özel rejim', type: 'enum', options: SPECIAL, defaultValue: 'unknown', advanced: true },
    { key: 'increases_complete', label: 'İş artışları eksiksiz', type: 'bool' },
    { key: 'transfer_documents_complete', label: 'Devir belgeleri eksiksiz', type: 'bool' },
    { key: 'reference', label: 'Sözleşme belgesi', type: 'text', max: 240, advanced: true },
    { key: 'scope_reference', label: 'Kapsam belgesi', type: 'text', max: 240, advanced: true },
  ],
}
export const INCREASES: TableDef = {
  key: 'increases',
  label: 'İş artışı kararları',
  singular: 'İş artışı',
  max: 400,
  parent: { table: 'contracts', field: 'increases' },
  cols: [
    { key: '__parent', label: 'Sözleşme', type: 'reqref', refTable: 'contracts' },
    id('Karar no'),
    { key: 'decision_date', label: 'Karar tarihi', type: 'date' },
    { key: 'amount', label: 'Artış tutarı', type: 'money' },
    cur,
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { approved: 'Onaylandı', proposed: 'Öneri', cancelled: 'İptal' },
      explicit: true,
    },
    { key: 'unforeseen_necessity', label: 'Öngörülemeyen zorunluluk', type: 'enum', options: COND, defaultValue: 'unknown', advanced: true },
    { key: 'within_original_project', label: 'Asıl proje içinde', type: 'enum', options: COND, defaultValue: 'unknown', advanced: true },
    { key: 'inseparable', label: 'Ayrılamaz nitelikte', type: 'enum', options: COND, defaultValue: 'unknown', advanced: true },
    { key: 'same_contractor', label: 'Aynı yüklenici', type: 'enum', options: COND, defaultValue: 'unknown', advanced: true },
    { key: 'reference', label: 'Karar belgesi', type: 'text', max: 240, advanced: true },
    { key: 'conditions_reference', label: 'Koşul belgesi', type: 'text', max: 240, advanced: true },
  ],
}
export const TRANSFERS: TableDef = {
  key: 'transfers',
  label: 'Sözleşme devirleri',
  singular: 'Devir',
  max: 400,
  parent: { table: 'contracts', field: 'transfers' },
  cols: [
    { key: '__parent', label: 'Sözleşme', type: 'reqref', refTable: 'contracts' },
    id('Devir no'),
    { key: 'transfer_date', label: 'Devir tarihi', type: 'date' },
    { key: 'written_permission', label: 'Yazılı izin', type: 'enum', options: COND, defaultValue: 'unknown' },
    { key: 'permission_date', label: 'İzin tarihi', type: 'optdate' },
    { key: 'compulsory_reason', label: 'Zorunlu neden', type: 'enum', options: COND, defaultValue: 'unknown' },
    {
      key: 'initial_tender_qualifications',
      label: 'İlk ihaledeki yeterlik',
      type: 'enum',
      options: COND,
      defaultValue: 'unknown',
    },
    { key: 'reference', label: 'Devir belgesi', type: 'text', max: 240, advanced: true },
    { key: 'permission_reference', label: 'İzin belgesi', type: 'text', max: 240, advanced: true },
    { key: 'conditions_reference', label: 'Koşul belgesi', type: 'text', max: 240, advanced: true },
  ],
}
export const CONTRACT_TABLES = [CONTRACTS, INCREASES, TRANSFERS]

export const SCOPES: TableDef = {
  key: 'scopes',
  label: 'Yıllık bütçe grupları',
  singular: 'Bütçe grubu',
  max: 40,
  cols: [
    id('Grup no'),
    { key: 'budget_owner_id', label: 'Bütçe sahibi idare', type: 'id' },
    { key: 'year', label: 'Yıl', type: 'int', min: 2000, max: 2100, width: 80 },
    {
      key: 'category',
      label: 'Alım türü',
      type: 'enum',
      options: { goods: 'Mal', services: 'Hizmet', works: 'Yapım' },
      explicit: true,
    },
    {
      key: 'budget_kind',
      label: 'Bütçe türü',
      type: 'enum',
      options: {
        unknown: 'Bilinmiyor',
        public_budget: 'Kamu bütçesi',
        separate_revolving_fund: 'Ayrı döner sermaye',
        other: 'Diğer',
      },
      defaultValue: 'unknown',
    },
    { key: 'budget_holder_confirmed', label: 'Bütçe sahibi doğrulandı', type: 'enum', options: YN, defaultValue: 'unknown' },
    { key: 'standard_regime', label: 'Standart rejim', type: 'enum', options: YN, defaultValue: 'unknown' },
    {
      key: 'limit_location',
      label: 'İdarenin konumu',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', metropolitan: 'Büyükşehir', other: 'Diğer' },
      defaultValue: 'unknown',
    },
    { key: 'appropriations_complete', label: 'Ödenekler eksiksiz', type: 'bool' },
    { key: 'spending_complete', label: 'Harcamalar eksiksiz', type: 'bool' },
    { key: 'opinions_complete', label: 'Görüşler eksiksiz', type: 'bool' },
    { key: 'scope_reference', label: 'Kapsam belgesi', type: 'text', max: 500, advanced: true },
    { key: 'location_reference', label: 'Konum belgesi', type: 'text', max: 500, advanced: true },
    { key: 'calculation_basis_reference', label: 'Hesap dayanağı', type: 'text', max: 500, advanced: true },
  ],
}
export const APPROPRIATIONS: TableDef = {
  key: 'appropriations',
  label: 'Ödenekler',
  singular: 'Ödenek',
  max: 4000,
  parent: { table: 'scopes', field: 'appropriations' },
  cols: [
    { key: '__parent', label: 'Bütçe grubu', type: 'reqref', refTable: 'scopes' },
    id('Ödenek no'),
    { key: 'effective_date', label: 'Geçerlilik tarihi', type: 'date' },
    { key: 'amount', label: 'Toplam ödenek', type: 'money0' },
    { key: 'start_of_day_confirmed', label: 'Gün başında geçerli', type: 'bool' },
    { key: 'reference', label: 'Belge', type: 'text', max: 500 },
  ],
}
export const SPENDING: TableDef = {
  key: 'spending',
  label: 'Harcamalar',
  singular: 'Harcama',
  max: 40000,
  parent: { table: 'scopes', field: 'spending' },
  cols: [
    { key: '__parent', label: 'Bütçe grubu', type: 'reqref', refTable: 'scopes' },
    id('Harcama no'),
    { key: 'budget_owner_id', label: 'Bütçe sahibi', type: 'id' },
    { key: 'spending_date', label: 'Harcama tarihi', type: 'date' },
    { key: 'amount', label: 'Tutar', type: 'money0' },
    cur,
    {
      key: 'procedure',
      label: 'Usul',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', negotiated_21f: 'Pazarlık · 21/f', direct_22d: 'Doğrudan temin · 22/d', other: 'Diğer' },
      defaultValue: 'unknown',
    },
    { key: 'category', label: 'Alım türü', type: 'enum', options: CATEGORY, defaultValue: 'unknown' },
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { completed: 'Tamamlandı', pending: 'Bekliyor', cancelled: 'İptal', reversal: 'Ters kayıt', unknown: 'Bilinmiyor' },
      explicit: true,
    },
    { key: 'vat_basis', label: 'KDV esası', type: 'enum', options: VAT, defaultValue: 'unknown' },
    {
      key: 'purpose',
      label: 'Amaç',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', ordinary: 'Olağan', representation: 'Temsil / ağırlama' },
      defaultValue: 'unknown',
      advanced: true,
    },
    {
      key: 'representation_kind',
      label: 'Temsil türü',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', accommodation: 'Konaklama', travel: 'Seyahat', subsistence: 'İaşe', other: 'Diğer' },
      defaultValue: 'unknown',
      advanced: true,
    },
    { key: 'spending_unit_id', label: 'Harcama birimi', type: 'ref', advanced: true },
    { key: 'transaction_key', label: 'İşlem anahtarı', type: 'ref', advanced: true },
    { key: 'representation_reference', label: 'Temsil belgesi', type: 'text', max: 500, advanced: true },
    { key: 'reference', label: 'Belge', type: 'text', max: 500, advanced: true },
  ],
}
export const OPINIONS: TableDef = {
  key: 'opinions',
  label: 'Kurul görüşleri',
  singular: 'Görüş',
  max: 4000,
  parent: { table: 'scopes', field: 'opinions' },
  cols: [
    { key: '__parent', label: 'Bütçe grubu', type: 'reqref', refTable: 'scopes' },
    id('Görüş no'),
    { key: 'budget_owner_id', label: 'Bütçe sahibi', type: 'id' },
    { key: 'year', label: 'Yıl', type: 'int', min: 2000, max: 2100, width: 80 },
    { key: 'category', label: 'Alım türü', type: 'enum', options: CATEGORY, defaultValue: 'unknown' },
    { key: 'decision_date', label: 'Karar tarihi', type: 'date' },
    {
      key: 'status',
      label: 'Durum',
      type: 'enum',
      options: { granted: 'Uygun görüldü', denied: 'Reddedildi', pending: 'Bekliyor', unknown: 'Bilinmiyor' },
      explicit: true,
    },
    {
      key: 'authority',
      label: 'Merci',
      type: 'enum',
      options: { unknown: 'Bilinmiyor', public_procurement_board: 'Kamu İhale Kurulu', other: 'Diğer' },
      defaultValue: 'unknown',
    },
    { key: 'scope_matches', label: 'Kapsam eşleşiyor', type: 'enum', options: YN, defaultValue: 'unknown' },
    { key: 'approved_annual_total', label: 'Onaylı yıllık toplam', type: 'optmoney' },
    { key: 'before_same_day_spending_confirmed', label: 'Aynı gün harcamadan önce', type: 'bool', advanced: true },
    { key: 'reference', label: 'Görüş belgesi', type: 'text', max: 500, advanced: true },
    { key: 'scope_reference', label: 'Kapsam belgesi', type: 'text', max: 500, advanced: true },
    { key: 'timing_reference', label: 'Zamanlama belgesi', type: 'text', max: 500, advanced: true },
  ],
}
export const BUDGET_TABLES = [SCOPES, APPROPRIATIONS, SPENDING, OPINIONS]

export function blankRow(def: TableDef, index: number, parentId?: string): Row {
  const row: Row = {}
  for (const c of def.cols) {
    if (c.key === '__parent') row[c.key] = parentId ?? ''
    else if (c.key === 'id') row.id = `${def.singular.toLocaleUpperCase('tr-TR').replace(/[^A-ZÇĞİÖŞÜ0-9]+/g, '-').slice(0, 10)}-${index + 1}`
    else if (c.explicit) row[c.key] = ''
    else if (c.defaultValue !== undefined) row[c.key] = c.defaultValue
    else if (c.type === 'bool') row[c.key] = false
    else row[c.key] = emptyFor(c.type)
  }
  return row
}

export function emptyFor(t: ColType): unknown {
  if (t === 'ref' || t === 'optdate' || t === 'optint' || t === 'optmoney') return null
  if (t === 'bool') return false
  return ''
}

export function coerce(c: Col, raw: unknown): unknown {
  if (c.type === 'bool') {
    if (typeof raw === 'boolean') return raw
    const s = String(raw ?? '').trim().toLocaleLowerCase('tr-TR')
    return ['1', 'true', 'evet', 'e', 'var', 'yes', 'x', '✓'].includes(s)
  }
  if (raw === null || raw === undefined || String(raw).trim() === '')
    return c.type === 'enum' && !c.explicit && c.defaultValue !== undefined ? c.defaultValue : emptyFor(c.type)
  let s = String(raw).trim()
  if (c.type === 'int' || c.type === 'optint') {
    const n = Number(s.replace(/\s/g, ''))
    return Number.isFinite(n) ? Math.trunc(n) : s
  }
  if (c.type === 'money' || c.type === 'money0' || c.type === 'optmoney' || c.type === 'qty' || c.type === 'price') {
    s = s.replace(/\s|₺|TL/gi, '')
    if (/^-?\d{1,3}(\.\d{3})+(,\d+)?$/.test(s)) s = s.replace(/\./g, '').replace(',', '.')
    else if (/^-?\d+,\d+$/.test(s)) s = s.replace(',', '.')
    return s
  }
  if (c.type === 'date' || c.type === 'optdate') {
    const m = /^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/.exec(s)
    if (m) return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`
    return s.slice(0, 10)
  }
  if (c.type === 'currency') return s.toUpperCase()
  if (c.type === 'enum' && c.options) {
    if (s in c.options) return s
    const hit = Object.entries(c.options).find(([, v]) => v.toLocaleLowerCase('tr-TR') === s.toLocaleLowerCase('tr-TR'))
    return hit ? hit[0] : s
  }
  return s
}

export function serialiseRow(def: TableDef, row: Row): Row {
  const out: Row = {}
  for (const [k, v] of Object.entries(row)) if (!k.startsWith('__')) out[k] = v
  for (const c of def.cols) {
    if (c.key === '__parent') continue
    if (!(c.key in row) && !c.explicit) continue
    out[c.key] = coerce(c, row[c.key])
  }
  return out
}

export function nest(parent: TableDef, children: TableDef[], tables: Record<string, Row[]>): Row[] {
  return (tables[parent.key] ?? []).map((p) => {
    const out = serialiseRow(parent, p)
    for (const ch of children) {
      const field = ch.parent!.field
      out[field] = (tables[ch.key] ?? []).filter((r) => r.__parent === p.id).map((r) => serialiseRow(ch, r))
    }
    return out
  })
}

export function flatten(parent: TableDef, children: TableDef[], rows: Row[]): Record<string, Row[]> {
  const out: Record<string, Row[]> = { [parent.key]: [] }
  for (const ch of children) out[ch.key] = []
  for (const p of rows) {
    const copy: Row = { ...p }
    for (const ch of children) {
      const list = (p[ch.parent!.field] as Row[] | undefined) ?? []
      delete copy[ch.parent!.field]
      out[ch.key].push(...list.map((r) => ({ __parent: p.id, ...r })))
    }
    out[parent.key].push(copy)
  }
  return out
}
