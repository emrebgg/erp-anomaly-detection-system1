import { Download, Info } from 'lucide-react'
import { useState } from 'react'

import { RiskBadge } from '@/components/badges'
import { ColumnChart, type Series } from '@/components/charts'
import { PageHeader } from '@/components/layout/app-shell'
import { ChartCard, Loadable, Meter, Section, StatTile } from '@/components/primitives'
import { EntriesTable } from '@/components/tables'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useApi } from '@/hooks/use-api'
import type { Counts, Evaluation, LabelledRow, Replication, TierKey } from '@/lib/api'
import { formatInteger, formatPercent, formatScore } from '@/lib/format'

const SERIES_COLORS = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)']

function CountCells({ counts }: { counts: Counts }) {
  return (
    <>
      <TableCell className="tabular text-right">{formatPercent(counts.precision)}</TableCell>
      <TableCell className="tabular text-right">{formatPercent(counts.recall)}</TableCell>
      <TableCell className="tabular text-right">{formatInteger(counts.true_positive)}</TableCell>
      <TableCell className="tabular text-right">{formatInteger(counts.false_positive)}</TableCell>
      <TableCell className="tabular text-right">{formatInteger(counts.false_negative)}</TableCell>
    </>
  )
}

function CountHeads() {
  return (
    <>
      <TableHead className="text-right">Precision</TableHead>
      <TableHead className="text-right">Recall</TableHead>
      <TableHead className="text-right">Doğru tespit</TableHead>
      <TableHead className="text-right">Yanlış alarm</TableHead>
      <TableHead className="text-right">Kaçırılan</TableHead>
    </>
  )
}

/** Versions side by side per seed, from a zero baseline: counts of errors, not rates near 100%. */
function ReplicationCharts({ replications }: { replications: Replication[] }) {
  const names = [...new Set(replications.map((item) => item.name))]
  const seeds = [...new Set(replications.map((item) => item.seed))]
  const series: Series[] = names.map((name, index) => ({ key: name, name, color: SERIES_COLORS[index] }))
  const rows = (measure: 'false_positive' | 'false_negative') =>
    seeds.map((seed) => ({ seed: String(seed), ...Object.fromEntries(replications.filter((item) => item.seed === seed).map((item) => [item.name, item[measure]])) }))
  const table = (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Seed</TableHead>
          <TableHead>Sürüm</TableHead>
          <CountHeads />
        </TableRow>
      </TableHeader>
      <TableBody>
        {replications.map((item) => (
          <TableRow key={`${item.seed}-${item.name}`} className={item.released ? 'font-medium' : undefined}>
            <TableCell className="tabular">{item.seed}</TableCell>
            <TableCell>{item.name}</TableCell>
            <CountCells counts={item} />
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
  if (seeds.length === 0) return <p className="text-sm text-muted-foreground">Yeni koşu değerlendirmesi henüz üretilmedi (run_demo.ps1 -WithReplication).</p>
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <ChartCard
        title="Yanlış alarm sayısı"
        description="Her koşuda 850 üretilmiş anomali, yaklaşık 102 bin fiş. Dengeli mod."
        chart={<ColumnChart data={rows('false_positive')} category="seed" series={series} height={220} labelFormat={(value) => `Seed ${value}`} ariaLabel="Koşu ve sürüme göre yanlış alarm sayısı" />}
        table={table}
      />
      <ChartCard
        title="Kaçırılan anomali sayısı"
        description="Kaçırılanların çoğu, hiçbir alanı değişmediği için ayırt edilemeyen kayıtlardır."
        chart={<ColumnChart data={rows('false_negative')} category="seed" series={series} height={220} labelFormat={(value) => `Seed ${value}`} ariaLabel="Koşu ve sürüme göre kaçırılan anomali sayısı" />}
        table={table}
      />
    </div>
  )
}

function ErrorTable({ rows }: { rows: LabelledRow[] }) {
  return (
    <EntriesTable
      rows={rows}
      compact
      extra={[
        { header: 'Yayıncı türü', cell: (row) => (row.marking ? `M${row.marking} · ${row.marking_name ?? ''}` : 'Normal') },
        { header: 'Bağlı fişle ilişkisi', cell: (row) => row.structure ?? '–' },
      ]}
    />
  )
}

export function ReportsPage() {
  const [tier, setTier] = useState<Exclude<TierKey, 'none'>>('medium')
  const state = useApi<Evaluation>(`/api/evaluation?tier=${tier}`)
  return (
    <>
      <PageHeader title="Raporlar" description="Yayınlanan sürümün etiketli değerlendirmesi. Yayıncı etiketleri yalnız bu sayfada kullanılır; inceleme ekranlarında gösterilmez.">
        <Button variant="outline" size="sm" asChild>
          <a href="/api/files/handoff.md">
            <Download /> Sunum raporu
          </a>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <a href="/api/files/report.md">
            <Download /> Deney raporu
          </a>
        </Button>
      </PageHeader>
      <Loadable state={state} rows={10}>
        {(report) => {
          const mode = report.modes.find((item) => item.tier === tier) ?? report.modes[0]
          const unavoidable = report.missed.filter((row) => row.indistinguishable).length
          return (
            <div className="flex flex-col gap-5">
              <Alert>
                <Info />
                <AlertTitle>
                  {formatInteger(report.entries)} fiş, {formatInteger(report.positives)} üretilmiş anomali · {report.period}
                </AlertTitle>
                <AlertDescription>{report.holdout_note} Veri sentetiktir ve tek kurgusal şirkete aittir; sonuçlar gerçek şirket hilesi veya mevzuat ihlali başarısı değildir.</AlertDescription>
              </Alert>
              <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Çalışma noktası">
                <span className="text-sm text-muted-foreground">Çalışma noktası</span>
                {report.modes.map((item) => (
                  <Button key={item.tier} size="sm" variant={tier === item.tier ? 'default' : 'outline'} aria-pressed={tier === item.tier} onClick={() => setTier(item.tier)}>
                    {item.name}
                  </Button>
                ))}
                <span className="text-sm text-muted-foreground">skor ≥ {formatScore(mode.threshold)}</span>
              </div>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
                <StatTile label="Precision" value={formatPercent(mode.test.precision)} hint={`%95 aralık ${formatPercent(mode.confidence_95.precision[0])}–${formatPercent(mode.confidence_95.precision[1])}`} />
                <StatTile label="Recall" value={formatPercent(mode.test.recall)} hint={`%95 aralık ${formatPercent(mode.confidence_95.recall[0])}–${formatPercent(mode.confidence_95.recall[1])}`} />
                <StatTile label="Doğru tespit" value={formatInteger(mode.test.true_positive)} hint={`${formatInteger(report.positives)} anomaliden`} />
                <StatTile label="Yanlış alarm" value={formatInteger(mode.test.false_positive)} />
                <StatTile label="Kaçırılan" value={formatInteger(mode.test.false_negative)} hint={`${unavoidable} tanesi ayırt edilemeyen kayıt`} />
              </div>

              <Section
                title="Ulaşılabilir üst sınır"
                description="Yayıncı bazı anomalileri, normal bir fişin kullanıcısını değiştirerek üretir. Fiş zaten o kullanıcıya aitse hiçbir alanı değişmez ve normal kayıttan ayırt edilemez."
              >
                <div className="grid gap-6 md:grid-cols-[1fr_1.4fr]">
                  <dl className="flex flex-col gap-3 text-sm">
                    <div className="flex items-baseline justify-between gap-3">
                      <dt>Ayırt edilemeyen anomali</dt>
                      <dd className="tabular font-semibold">{formatInteger(report.ceiling.indistinguishable)}</dd>
                    </div>
                    <div className="flex items-baseline justify-between gap-3">
                      <dt>Yakalanabilecek en çok anomali</dt>
                      <dd className="tabular font-semibold">
                        {formatInteger(report.ceiling.best_possible_true_positive)} / {formatInteger(report.ceiling.positives)}
                      </dd>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <div className="flex items-baseline justify-between gap-3">
                        <dt>Bu çalışma noktasında yakalanan</dt>
                        <dd className="tabular font-semibold">{formatInteger(mode.test.true_positive)}</dd>
                      </div>
                      <Meter value={mode.test.true_positive} max={report.ceiling.best_possible_true_positive} label="Üst sınıra göre yakalanan anomali" />
                    </div>
                  </dl>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Anomalinin bağlı fişle ilişkisi</TableHead>
                        <TableHead className="text-right">Anomali</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {Object.entries(report.ceiling.structure).map(([name, count]) => (
                        <TableRow key={name}>
                          <TableCell>{name}</TableCell>
                          <TableCell className="tabular text-right">{formatInteger(count)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </Section>

              <div className="grid gap-5 2xl:grid-cols-2">
                <Section title="Çalışma noktaları" description="Eşikler doğrulama döneminde (2024 ilk yarı) donduruldu; değerlendirme sonucuna göre değiştirilmedi.">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Mod</TableHead>
                        <TableHead>Arayüzdeki karşılığı</TableHead>
                        <CountHeads />
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {report.modes.map((item) => (
                        <TableRow key={item.tier}>
                          <TableCell className="font-medium">{item.name}</TableCell>
                          <TableCell>
                            <RiskBadge tier={item.tier} /> <span className="text-muted-foreground">ve üstü</span>
                          </TableCell>
                          <CountCells counts={item.test} />
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Section>
                <Section title="Sürümlerin aynı dönemdeki sonucu" description="Dengeli mod. Önceki sürümler karşılaştırma için korunur.">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Sürüm</TableHead>
                        <CountHeads />
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {report.history.map((item) => (
                        <TableRow key={item.name} className={item.released ? 'font-medium' : undefined}>
                          <TableCell>{item.name}</TableCell>
                          <CountCells counts={item} />
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Section>
              </div>

              <Section title="Yayıncı türüne göre yakalama" description={`${mode.name} mod. Tür etiketleri yayıncının senaryolarıdır; hile kanıtı değildir.`}>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Tür</TableHead>
                      <TableHead className="w-1/3">Yakalanan pay</TableHead>
                      <TableHead className="text-right">Yakalanan</TableHead>
                      <TableHead className="text-right">Destek</TableHead>
                      <TableHead className="text-right">Recall</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {mode.per_type.map((item) => (
                      <TableRow key={item.marking}>
                        <TableCell>
                          <span className="font-medium">M{item.marking}</span> <span className="text-muted-foreground">{item.name}</span>
                        </TableCell>
                        <TableCell>
                          <Meter value={item.detected} max={item.support} label={`M${item.marking} yakalanan pay`} />
                        </TableCell>
                        <TableCell className="tabular text-right">{formatInteger(item.detected)}</TableCell>
                        <TableCell className="tabular text-right">{formatInteger(item.support)}</TableCell>
                        <TableCell className="tabular text-right">{formatPercent(item.recall)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Section>

              <div className="flex flex-col gap-2">
                <h2 className="text-lg font-semibold tracking-tight">Yeni rastgele koşular</h2>
                <p className="max-w-3xl text-sm text-muted-foreground">
                  Aynı yayıncı üreticisinin farklı tohumlarla üretilmiş iki yıllık defterleri. Model, normlar ve eşikler sabittir; hiçbiri seçimde kullanılmadı. Yeni şirket testi değildir.
                </p>
              </div>
              <ReplicationCharts replications={report.replications} />

              <Section title="Hata analizi" description={`${mode.name} modda kaçırılan anomaliler ve yanlış alarmlar.`}>
                <Tabs defaultValue="missed">
                  <TabsList>
                    <TabsTrigger value="missed">Kaçırılan ({report.missed.length})</TabsTrigger>
                    <TabsTrigger value="false">Yanlış alarm ({report.false_alarms.length})</TabsTrigger>
                  </TabsList>
                  <TabsContent value="missed" className="mt-3">
                    <ErrorTable rows={report.missed.slice(0, 100)} />
                    {report.missed.length > 100 && <p className="pt-2 text-sm text-muted-foreground">En yüksek skorlu 100 kayıt gösteriliyor.</p>}
                  </TabsContent>
                  <TabsContent value="false" className="mt-3">
                    <ErrorTable rows={report.false_alarms.slice(0, 100)} />
                    {report.false_alarms.length > 100 && <p className="pt-2 text-sm text-muted-foreground">En yüksek skorlu 100 kayıt gösteriliyor.</p>}
                  </TabsContent>
                </Tabs>
              </Section>

              <div className="grid gap-5 xl:grid-cols-2">
                <Section title="Sabit inceleme bütçesi" description="En yüksek skorlu N fiş incelenseydi.">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="text-right">İncelenen</TableHead>
                        <TableHead className="text-right">Doğru tespit</TableHead>
                        <TableHead className="text-right">Precision</TableHead>
                        <TableHead className="text-right">Recall</TableHead>
                        <TableHead className="text-right">Görülen tür</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {report.review_budgets.map((item) => (
                        <TableRow key={item.requested_budget}>
                          <TableCell className="tabular text-right">{formatInteger(item.reviewed)}</TableCell>
                          <TableCell className="tabular text-right">{formatInteger(item.true_positive)}</TableCell>
                          <TableCell className="tabular text-right">{formatPercent(item.precision)}</TableCell>
                          <TableCell className="tabular text-right">{formatPercent(item.recall)}</TableCell>
                          <TableCell className="tabular text-right">
                            {item.type_coverage} / {item.types_present}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Section>
                <Section title="Açık kontrollerin desteği" description="Kontroller tutarsızlık adayıdır; doğrulanmış hile veya mevzuat hükmü değildir.">
                  <ul className="flex flex-col gap-2 text-sm">
                    {report.controls.reference && (
                      <li>
                        Referans tutarlılık kontrolü: doğrulama döneminde {report.controls.reference.flags} alarm, {report.controls.reference.true} doğru. Destek çok küçüktür.
                      </li>
                    )}
                    {report.controls.hours && (
                      <li>
                        Mesai örüntüsü kontrolü: eğitimde {report.controls.hours.train.flags} alarm / {report.controls.hours.train.true} doğru, doğrulamada {report.controls.hours.h1.flags} /{' '}
                        {report.controls.hours.h1.true}. Eğitimdeki kullanıcı kadrosuna bağlıdır.
                      </li>
                    )}
                  </ul>
                </Section>
              </div>

              <Section title="Deney kaydındaki sınırlar" description="Değerlendirme dosyasında kayıtlı, yayınlanan sürümle birlikte taşınan notlar (özgün İngilizce metin).">
                <ul className="flex list-disc flex-col gap-1.5 pl-5 text-sm text-muted-foreground">
                  {report.limitations.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </Section>
            </div>
          )
        }}
      </Loadable>
    </>
  )
}
