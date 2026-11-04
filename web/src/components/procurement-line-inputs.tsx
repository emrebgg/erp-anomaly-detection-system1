import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import type { CaseInput } from '@/lib/procurement-legal'

const TABLES = { order_lines: 'Sipariş kalemleri', invoice_lines: 'Fatura kalemleri', receipt_lines: 'Kabul / iade kalemleri' }
const FLAGS = { order_lines_complete: 'Sipariş kalemleri tam', invoice_lines_complete: 'Fatura ve düzeltme kalemleri tam', receipt_lines_complete: 'Kabul ve iade kalemleri tam' }
const LABELS: Record<string, string> = { quantity: 'Miktar', unit_price: 'Birim fiyat', unit: 'Birim', currency: 'Para birimi', product_id: 'Ürün kodu', agreement_reference: 'Sözleşme / değişiklik referansı' }
const selectClass = 'w-full rounded-md border bg-background px-3 py-2 text-sm'

export function ProcurementLineInputs({ input, onChange }: { input: CaseInput; onChange: (v: CaseInput) => void }) {
  const count = Object.keys(TABLES).reduce((n, key) => n + (input[key as keyof typeof TABLES]?.length ?? 0), 0)
  if (!count) return <p className="mt-3 text-xs text-muted-foreground">Kalem eşleştirmesini görmek için kalemli çalışma örneğini seçin veya kalem bağlantıları içeren aktarım yükleyin.</p>
  function change(table: keyof typeof TABLES, index: number, key: string, value: string | null) {
    onChange({ ...input, [table]: input[table]?.map((r, i) => i === index ? { ...r, [key]: value } : r) })
  }
  return <details className="mt-4 rounded-lg border p-4"><summary className="cursor-pointer text-sm font-semibold">Sipariş, fatura ve kabul kalemleri · {count}</summary>
    <p className="my-3 text-xs leading-relaxed text-muted-foreground">Ürün ve birim kodları aynı olmalı. Kısmi ödeme miktara çevrilmez. Bağlı miktar düzeltmesi net fatura miktarına uygulanır; mal veya nakit iadesi sayılmaz. Kabul iadeleri yalnız ödeme öncesindeki tarih için düşülür.</p>
    <div className="mb-4 flex flex-wrap gap-4 text-sm">{Object.entries(FLAGS).map(([key, label]) => <label key={key} className="flex items-center gap-2"><input type="checkbox" checked={input[key as keyof typeof FLAGS] ?? false} onChange={e => onChange({ ...input, [key]: e.target.checked })} />{label}</label>)}</div>
    <div className="space-y-5">{Object.entries(TABLES).map(([key, title]) => {
      const table = key as keyof typeof TABLES
      return <div key={table}><h3 className="mb-2 text-sm font-semibold">{title}</h3><div className="space-y-3">{input[table]?.map((row, i) => <div key={String(row.id)} className="rounded-md border bg-muted/20 p-3">
        <p className="mb-3 break-all text-xs text-muted-foreground">{String(row.id)} · belge: {String(row.order_id ?? row.invoice_id ?? row.receipt_id)}{row.order_line_id ? ` · sipariş kalemi: ${String(row.order_line_id)}` : ''}</p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(LABELS).filter(([field]) => field in row).map(([field, label]) => {
          const id = `${table}-${i}-${field}`
          return <div key={field} className="space-y-1"><Label htmlFor={id}>{label}</Label><Input id={id} inputMode={['quantity', 'unit_price'].includes(field) ? 'decimal' : 'text'} maxLength={field === 'agreement_reference' ? 240 : 120} value={String(row[field] ?? '')} onChange={e => change(table, i, field, e.target.value)} /></div>
        })}
        {'price_basis' in row && <div className="space-y-1"><Label htmlFor={`${table}-${i}-vat`}>Fiyatın KDV esası</Label><select id={`${table}-${i}-vat`} className={selectClass} value={String(row.price_basis)} onChange={e => change(table, i, 'price_basis', e.target.value)}><option value="unknown">Bilinmiyor</option><option value="excluding_vat">KDV hariç</option><option value="including_vat">KDV dahil</option></select></div>}
        {table === 'invoice_lines' && row.kind === 'credit' && <><div className="space-y-1"><Label htmlFor={`${table}-${i}-original`}>Asıl fatura kalem no</Label><Input id={`${table}-${i}-original`} maxLength={120} value={String(row.credit_for_line_id ?? '')} onChange={e => change(table, i, 'credit_for_line_id', e.target.value || null)} /></div><div className="space-y-1"><Label htmlFor={`${table}-${i}-effect`}>Alacak düzeltme türü</Label><select id={`${table}-${i}-effect`} className={selectClass} value={String(row.credit_effect ?? 'unknown')} onChange={e => change(table, i, 'credit_effect', e.target.value)}><option value="unknown">Bilinmiyor</option><option value="quantity_correction">Miktar düzeltmesi</option><option value="price_adjustment">Fiyat düzeltmesi</option></select></div></>}
        {table === 'receipt_lines' && <div className="space-y-1"><Label htmlFor={`${table}-${i}-event`}>Kabul / iade</Label><select id={`${table}-${i}-event`} className={selectClass} value={String(row.event ?? 'delivery')} onChange={e => change(table, i, 'event', e.target.value)}><option value="delivery">Teslim ve kabul</option><option value="return">İade</option></select></div>}
        </div></div>)}</div></div>
    })}</div>
  </details>
}
