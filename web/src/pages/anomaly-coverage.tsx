import { AlertCircle, BadgeCheck, CircleHelp, CircleX } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { useApi } from '@/hooks/use-api'

type CapabilityStatus = 'supported' | 'review_only' | 'unavailable'

interface Capability {
  id: string
  name: string
  status: CapabilityStatus
  method: string
  required_fields: string[]
  limitation: string
}

interface DomainCoverage {
  id: 'procurement' | 'sales'
  name: string
  source: string
  rows: Capability[]
}

interface CoverageResponse {
  scope: string
  all_anomalies_guaranteed: false
  domains: DomainCoverage[]
  measurement: {
    real_precision: number | null
    real_recall: number | null
    required: string
    labels_scope: string
  }
}

const STATUS: Record<CapabilityStatus, { label: string; variant: 'default' | 'secondary' | 'outline'; icon: typeof BadgeCheck }> = {
  supported: { label: 'Destekleniyor', variant: 'default', icon: BadgeCheck },
  review_only: { label: 'İnceleme sinyali', variant: 'secondary', icon: CircleHelp },
  unavailable: { label: 'Veri yok', variant: 'outline', icon: CircleX },
}

function CapabilityTable({ rows }: { rows: Capability[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full min-w-[58rem] border-collapse text-left text-sm">
        <thead className="bg-muted/50 text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-4 py-3 font-medium">Anomali türü</th>
            <th scope="col" className="px-4 py-3 font-medium">Kapsam</th>
            <th scope="col" className="px-4 py-3 font-medium">Yöntem</th>
            <th scope="col" className="px-4 py-3 font-medium">Gerekli alanlar</th>
            <th scope="col" className="px-4 py-3 font-medium">Sınır</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((row) => {
            const status = STATUS[row.status]
            const Icon = status.icon
            return (
              <tr key={row.id} className="align-top">
                <th scope="row" className="px-4 py-4 font-medium">{row.name}</th>
                <td className="px-4 py-4">
                  <Badge variant={status.variant} className="gap-1.5">
                    <Icon aria-hidden />{status.label}
                  </Badge>
                </td>
                <td className="max-w-xs px-4 py-4 leading-relaxed text-muted-foreground">{row.method}</td>
                <td className="px-4 py-4">
                  {row.required_fields.length
                    ? <ul className="flex max-w-sm flex-wrap gap-1.5">{row.required_fields.map((field) => <li key={field}><code className="rounded bg-muted px-1.5 py-0.5 text-xs">{field}</code></li>)}</ul>
                    : <span className="text-muted-foreground">Ek alan yok</span>}
                </td>
                <td className="max-w-sm px-4 py-4 leading-relaxed text-muted-foreground">{row.limitation}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function AnomalyCoveragePage() {
  const state = useApi<CoverageResponse>('/api/anomaly-coverage')
  return (
    <>
      <PageHeader
        title="Anomali kapsamı"
        description="System 1’in hangi kayıt ve süreç sorunlarını hangi kanıtla değerlendirebildiğini; hangi durumların yalnız inceleme sinyali kaldığını ve hangi soruların mevcut kaynaklarda yanıtlanamadığını görün."
      />
      <Loadable state={state} rows={5}>
        {(coverage) => (
          <>
            <Alert>
              <AlertCircle aria-hidden />
              <AlertTitle>Tüm anomali türlerini bulma garantisi yoktur</AlertTitle>
              <AlertDescription>
                {coverage.scope} Bulgular kayıt veya süreç tutarsızlığına işaret eder; tek başına hile ya da mevzuat ihlali sonucu vermez.
              </AlertDescription>
            </Alert>
            <div className="grid gap-5">
              {coverage.domains.map((domain) => (
                <Section key={domain.id} title={domain.name} description={domain.source}>
                  <CapabilityTable rows={domain.rows} />
                </Section>
              ))}
            </div>
            <Section title="Ölçüm ve doğrulama" description="Model sıralaması, gerçek vakalardaki başarı oranı değildir.">
              <div className="grid gap-4 md:grid-cols-3">
                <div className="rounded-lg border p-4">
                  <p className="text-sm text-muted-foreground">Gerçek precision</p>
                  <p className="mt-1 text-xl font-semibold">{coverage.measurement.real_precision === null ? 'Ölçülmedi' : `${(coverage.measurement.real_precision * 100).toFixed(1)}%`}</p>
                </div>
                <div className="rounded-lg border p-4">
                  <p className="text-sm text-muted-foreground">Gerçek recall</p>
                  <p className="mt-1 text-xl font-semibold">{coverage.measurement.real_recall === null ? 'Ölçülmedi' : `${(coverage.measurement.real_recall * 100).toFixed(1)}%`}</p>
                </div>
                <div className="rounded-lg border p-4">
                  <p className="text-sm text-muted-foreground">Etiket kapsamı</p>
                  <p className="mt-1 text-sm leading-relaxed">{coverage.measurement.labels_scope}</p>
                </div>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-muted-foreground">{coverage.measurement.required}</p>
            </Section>
          </>
        )}
      </Loadable>
    </>
  )
}
