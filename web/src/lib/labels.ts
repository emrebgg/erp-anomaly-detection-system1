import type { CaseStatus, LegalState, ModelState } from './api/types'

export const caseStatus: Record<CaseStatus, string> = {
  open: 'Açık',
  in_review: 'İnceleniyor',
  awaiting_documents: 'Belge bekleniyor',
  closed: 'Kapatıldı',
}
export const caseStatusOrder: CaseStatus[] = ['open', 'in_review', 'awaiting_documents', 'closed']
export const caseStatusTone: Record<CaseStatus, Tone> = {
  open: 'info',
  in_review: 'brass',
  awaiting_documents: 'warning',
  closed: 'neutral',
}

export type Tone = 'neutral' | 'brass' | 'critical' | 'serious' | 'warning' | 'good' | 'info'

export const findingStatus: Record<string, { label: string; tone: Tone }> = {
  review_candidate: { label: 'İnceleme adayı', tone: 'serious' },
  insufficient_evidence: { label: 'Eksik kanıt', tone: 'warning' },
  no_signal: { label: 'İşaret yok', tone: 'good' },
  excluded: { label: 'Kapsam dışı', tone: 'neutral' },
  not_applicable: { label: 'Uygulanmaz', tone: 'neutral' },
}

export const legalState: Record<LegalState | string, { label: string; tone: Tone; hint: string }> = {
  conditional_concern: {
    label: 'Koşullu aykırılık şüphesi',
    tone: 'critical',
    hint: 'Koşullar doğrulanırsa ilgili hükümle çelişebilecek bir işaret. Kesin ihlal değildir.',
  },
  context_only: {
    label: 'Yalnız bağlam sağlayan hüküm',
    tone: 'info',
    hint: 'Hüküm bağlam verir; tek başına aykırılık dayanağı değildir.',
  },
  insufficient_basis: {
    label: 'Hukuki dayanak tamamlanmadı',
    tone: 'warning',
    hint: 'Kapsam, tarih veya belge eksik olduğu için hükümle bağlantı tamamlanamadı.',
  },
  no_legal_basis: {
    label: 'Mevzuat eşlemesi yapılmadı',
    tone: 'neutral',
    hint: 'Bu bulgu için belirli bir hükme yeterli bağlantı kurulmadı.',
  },
}

export const eligibility: Record<string, string> = {
  candidate: 'Uygulanabilir aday',
  out_of_scope: 'Kapsam dışı',
  unknown: 'Kapsam doğrulanmadı',
}
export const temporal: Record<string, { label: string; tone: Tone }> = {
  verified: { label: 'Tarih doğrulandı', tone: 'good' },
  partial: { label: 'Kısmen doğrulandı', tone: 'warning' },
  unverified: { label: 'Tarih doğrulanmadı', tone: 'warning' },
  integrity_failed: { label: 'Kaynak bütünlüğü bozuk', tone: 'critical' },
}

export const modelState: Record<ModelState, { label: string; tone: Tone; hint: string }> = {
  available: { label: 'Model hazır', tone: 'good', hint: 'Yerel model kurulu ve yanıt veriyor.' },
  model_missing: {
    label: 'Model kurulu değil',
    tone: 'warning',
    hint: 'Ollama çalışıyor ancak gerekli model indirilmemiş.',
  },
  service_unavailable: {
    label: 'Model kapalı',
    tone: 'neutral',
    hint: 'Ollama çalışmıyor. Kural tabanlı inceleme modelsiz çalışır.',
  },
  not_verified: { label: 'Doğrulanamadı', tone: 'warning', hint: 'Model durumu doğrulanamadı.' },
}

export const institutionType: Record<string, string> = {
  unknown: 'Bilinmiyor',
  public_hospital: 'Kamu hastanesi',
  public_entity: 'Kamu kurumu',
  private_hospital: 'Özel hastane',
  private_company: 'Özel işletme',
}
export const country: Record<string, string> = { TR: 'Türkiye', foreign: 'Yurt dışı', unknown: 'Bilinmiyor' }
export const scope: Record<string, string> = {
  unknown: 'Bilinmiyor',
  included: 'Dahil olduğu beyan edildi',
  exempt: 'Kapsam dışı',
}
export const dataOrigin: Record<string, string> = {
  user_supplied: 'Kullanıcı verisi',
  synthetic_demo: 'Sentetik örnek',
  synthetic_model_evidence: 'Sentetik model kanıtı',
}

export const tableLabel: Record<string, string> = {
  invoices: 'Faturalar',
  payments: 'Ödemeler',
  orders: 'Siparişler',
  receipts: 'Teslim / kabul',
  order_lines: 'Sipariş kalemleri',
  invoice_lines: 'Fatura kalemleri',
  receipt_lines: 'Kabul / iade kalemleri',
  bank_transactions: 'Banka hareketleri',
  allocations: 'Ödeme ve banka bağlantıları',
  tenders: 'İhaleler',
  notices: 'İsteklilere bildirimler',
  contracts: 'Sözleşmeler',
  increases: 'İş artışı kararları',
  transfers: 'Sözleşme devirleri',
  scopes: 'Yıllık bütçe grupları',
  appropriations: 'Ödenekler',
  spending: 'Harcamalar',
  opinions: 'Kurul görüşleri',
}

export const processActivity: Record<string, string> = {
  order: 'Sipariş',
  approval: 'Onay',
  market_research: 'Fiyat araştırması',
  invoice: 'Fatura',
  acceptance: 'Kabul',
  settlement: 'Kesin ödeme',
  advance: 'Avans',
  payment: 'Ödeme',
  return: 'İade',
  delivery: 'Teslim',
}

export const learningStatus: Record<string, string> = {
  not_requested: 'Geçmiş dosyası verilmedi',
  evaluated: 'Model değerlendirildi',
  model_library_unavailable: 'Model kütüphanesi kullanılamıyor',
  insufficient_history: 'Geçmiş yetersiz',
}

export const reviewModes: Record<string, string> = {
  template: 'Kural tabanlı',
  template_only: 'Kural tabanlı',
  llm_selection: 'Model seçimi',
  llm_partial: 'Kısmi model seçimi',
  llm_draft: 'Model taslağı',
  fallback: 'Kurala dönüldü',
  template_fallback: 'Kurala dönüldü',
  no_eligible_basis: 'Uygun dayanak yok',
  no_findings: 'Bulgu yok',
}

export const DISCLAIMER =
  'Sonuçlar inceleme adayıdır; kesin ihlal veya hukuki uygunluk kararı değildir. Model metni hukuk onayı yerine geçmez.'
