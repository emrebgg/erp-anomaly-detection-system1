import { Badge, Card, Notice } from '@/components/ui/primitives'

export interface ScopeCheck {
  id: string
  label: string
  state: string
  reason: string
  missing_fields: string[]
}

const stateLabel: Record<string, string> = {
  scope_abstention: 'Kapsam doğrulanamadı',
  not_applicable: 'Veri desteklemiyor',
  completed: 'Hesaplandı',
}

const stateTone: Record<string, 'good' | 'warning' | 'neutral'> = {
  scope_abstention: 'warning',
  not_applicable: 'neutral',
  completed: 'good',
}
const fields: Record<string, string> = {
  purchase_order: 'Sipariş belgesi',
  invoice_document: 'Özgün fatura',
  goods_receipt: 'Mal/hizmet kabul kaydı',
  acceptance_date: 'Kabul tarihi',
  public_institution_scope: 'Kamu kurumu kapsamı',
  procurement_method: 'Alım yöntemi',
  notice_date: 'İlan tarihi',
  award_date: 'İhale karar tarihi',
  contract_document: 'Sözleşme belgesi',
  contract_amount: 'Sözleşme bedeli',
  amendments: 'Sözleşme değişiklikleri',
  bank_transactions: 'Banka hareketleri',
  payment_allocations: 'Ödeme dağıtımları',
  invoice_balances: 'Fatura bakiyeleri',
  budget_year: 'Bütçe yılı',
  annual_allocation: 'Yıllık ödenek',
  procedure_totals: 'Yöntem bazında toplamlar',
  jurisdiction: 'Yetkili hukuk',
  transaction_legal_context: 'İşlemin hukuki bağlamı',
}

export default function ScopeMatrix({ checks }: { checks: ScopeCheck[] }) {
  return (
    <section aria-label="Kapsam kontrol matrisi" className="flex flex-col gap-4">
      <Notice tone="warning" title="Hukuki karar değildir">
        Veri kapsamı doğrulanamayan kontroller çalıştırılmaz. Bu tablo inceleme için gereken bilgiyi gösterir;
        hukuki uygunluk, ihlal veya hile hükmü üretmez.
      </Notice>

      {checks.length === 0 ? (
        <Card className="p-5 text-sm text-muted">Kapsam kontrolü bulunmuyor.</Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {checks.map((check) => {
            const label = stateLabel[check.state] ?? check.state
            const tone = stateTone[check.state] ?? 'neutral'
            const headingId = `scope-${check.id}`
            return (
              <Card key={check.id} className="flex flex-col p-5" aria-labelledby={headingId}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h3 id={headingId} className="min-w-0 text-sm font-bold text-ink">
                    {check.label}
                  </h3>
                  <Badge tone={tone} dot>
                    {label}
                  </Badge>
                </div>

                <p className="mt-2 text-sm leading-relaxed text-ink-2">{check.reason}</p>

                <div className="mt-3">
                  <p className="eyebrow mb-1.5">Eksik alanlar</p>
                  {check.missing_fields.length > 0 ? (
                    <ul className="flex flex-wrap gap-1.5" aria-label={`${check.label} için eksik alanlar`}>
                      {check.missing_fields.map((field) => (
                        <li key={field}>
                          <Badge tone="warning" className="max-w-full whitespace-normal">
                            {fields[field] ?? field}
                          </Badge>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-muted">Eksik alan yok.</p>
                  )}
                </div>
              </Card>
            )
          })}
        </div>
      )}
    </section>
  )
}
