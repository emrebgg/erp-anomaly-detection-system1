import { CircleAlert, CircleCheck, Download, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { EntryBrowser } from '@/components/entry-browser'
import { PageHeader } from '@/components/layout/app-shell'
import { Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApp } from '@/context/app-state'
import { ApiError, createUploadJob, getUploadJob, uploadLedger, type UploadJob, type UploadResult } from '@/lib/api'
import { formatDateTime, formatInteger } from '@/lib/format'

const TIERS = [
  { key: 'all', name: 'Tümü' },
  { key: 'alarm', name: 'Şüpheli' },
  { key: 'watch', name: 'İzleme' },
  { key: 'none', name: 'Eşik altı' },
]

const UPLOAD_JOB_STORAGE_KEY = 'ledger.upload-job.v1'

function savedUploadJob(): string {
  try {
    return localStorage.getItem(UPLOAD_JOB_STORAGE_KEY) ?? ''
  } catch {
    return ''
  }
}

function UploadPanel() {
  const { meta, setDataset, reloadMeta } = useApp()
  const navigate = useNavigate()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [historyFile, setHistoryFile] = useState<File | null>(null)
  const [asOf, setAsOf] = useState('')
  const [companyId, setCompanyId] = useState('external')
  const [historyScope, setHistoryScope] = useState<'isolated' | 'published'>('isolated')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [result, setResult] = useState<UploadResult>()
  const [jobId, setJobId] = useState(savedUploadJob)
  const [job, setJob] = useState<UploadJob>()

  useEffect(() => {
    if (!jobId) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    const poll = async () => {
      try {
        const current = await getUploadJob(jobId)
        if (cancelled) return
        setJob(current)
        if (current.status === 'queued' || current.status === 'running') timer = setTimeout(poll, 900)
      } catch (reason) {
        if (cancelled) return
        setError(reason instanceof Error ? reason.message : 'Yükleme durumu alınamadı.')
        if (reason instanceof ApiError && reason.status === 404) {
          setJobId('')
          try {
            localStorage.removeItem(UPLOAD_JOB_STORAGE_KEY)
          } catch {
            // Keep the visible error even when storage cannot be cleared.
          }
          return
        }
        timer = setTimeout(poll, 2500)
      }
    }
    void poll()
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [jobId])

  useEffect(() => {
    if (job?.status !== 'completed' || !job.result) return
    reloadMeta()
    setDataset(job.result.key)
  }, [job, reloadMeta, setDataset])

  const displayedResult = result ?? (job?.status === 'completed' ? job.result ?? undefined : undefined)

  async function analyze() {
    if (!file) return
    setBusy(true)
    setError(undefined)
    setResult(undefined)
    setJob(undefined)
    setJobId('')
    try {
      localStorage.removeItem(UPLOAD_JOB_STORAGE_KEY)
    } catch {
      // Storage can be unavailable; processing continues in this page.
    }
    try {
      // The cut-off is the end of the chosen day; empty means the latest entry time in the file.
      const cutoff = asOf ? `${asOf} 23:59:59` : ''
      try {
        const queued = await createUploadJob(file, cutoff, companyId.trim() || 'external', historyScope, historyFile)
        setJob(queued)
        setJobId(queued.id)
        try {
          localStorage.setItem(UPLOAD_JOB_STORAGE_KEY, queued.id)
        } catch {
          // The job remains pollable until this page is closed.
        }
        if (queued.status === 'failed') setError(queued.error || 'Yükleme işlenemedi.')
      } catch (reason) {
        if (!(reason instanceof ApiError) || reason.status !== 404) throw reason
        if ((companyId.trim() && companyId.trim() !== 'external') || historyScope !== 'isolated' || historyFile) {
          throw new Error('Şirket ve geçmiş kapsamı seçenekleri için güncel sunucunun yükleme işi API’si gerekir.')
        }
        // Compatibility with servers that have not deployed the job endpoint yet.
        const uploaded = await uploadLedger(file, cutoff)
        setResult(uploaded)
        reloadMeta()
        setDataset(uploaded.key)
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Dosya işlenemedi.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
      <Section title="Etiketsiz CSV analizi" description="Her fişin bütün borç ve alacak satırlarını içeren dosyayı yükleyin. Etiket gerekmez; model ve eşikler sabittir.">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-2">
            <Label htmlFor="ledger-file">Fiş satırları (CSV)</Label>
            <Input id="ledger-file" ref={input} type="file" accept=".csv,text/csv" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
            <p className="text-xs text-muted-foreground">
              Virgül veya noktalı virgül ayraçlı, UTF-8. En fazla 40 MiB ve {formatInteger(meta?.max_upload_rows)} satır. Büyük dosyalarda analiz birkaç dakika sürebilir.
            </p>
          </div>
          <div className="flex flex-col gap-2 sm:max-w-xs">
            <Label htmlFor="as-of">Bilgi kesim tarihi (isteğe bağlı)</Label>
            <Input id="as-of" type="date" value={asOf} onChange={(event) => setAsOf(event.target.value)} />
            <p className="text-xs text-muted-foreground">Boş bırakılırsa dosyadaki son giriş zamanı kullanılır. Bu tarihten sonra girilmiş fişler reddedilir.</p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-2">
              <Label htmlFor="company-id">Şirket kapsamı</Label>
              <Input id="company-id" value={companyId} maxLength={120} onChange={(event) => setCompanyId(event.target.value)} placeholder="external" />
              <p className="text-xs text-muted-foreground">Yüklemeleri bu şirket kimliği altında ayırır.</p>
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="history-scope">Referans geçmişi</Label>
              <Select value={historyScope} onValueChange={(value) => setHistoryScope(value as 'isolated' | 'published')}>
                <SelectTrigger id="history-scope" aria-label="Referans geçmişi"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="isolated">Yalnız yüklenen dosya</SelectItem>
                  <SelectItem value="published">Yayımlanmış şirket geçmişi</SelectItem>
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">Yayımlanmış geçmişi yalnız dosya aynı şirkete aitse seçin.</p>
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="ledger-history-file">Ek geçmiş CSV’si (isteğe bağlı)</Label>
            <Input
              id="ledger-history-file"
              type="file"
              accept=".csv,text/csv"
              onChange={(event) => {
                const selected = event.target.files?.[0] ?? null
                setHistoryFile(selected)
                if (selected) setHistoryScope('isolated')
              }}
            />
            <p className="text-xs text-muted-foreground">Aynı şirketin önceki fişlerini ekleyerek referans çözümlemeyi iyileştirir. Ek dosya ayrıca modele özellik veya etiket olarak verilmez. Bu dosya seçilince geçmiş kapsamı “sağlanan dosya” olur; yayımlanmış geçmişle birleştirilmez.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={analyze} disabled={!file || busy || job?.status === 'queued' || job?.status === 'running'}>
              <Upload /> {busy || job?.status === 'queued' || job?.status === 'running' ? 'Analiz ediliyor…' : 'Fişleri analiz et'}
            </Button>
            <Button variant="outline" asChild>
              <a href="/api/files/template.csv">
                <Download /> Boş şablon
              </a>
            </Button>
            <Button variant="outline" asChild>
              <a href="/api/files/example.csv">
                <Download /> Örnek dosya
              </a>
            </Button>
          </div>
          {(job?.status === 'queued' || job?.status === 'running') && (
            <div className="rounded-lg border p-3" aria-live="polite" aria-busy="true">
              <div className="flex justify-between gap-3 text-sm"><span>{job.phase || 'Yükleme sırada'}</span><span className="tabular">{Math.max(0, Math.min(100, job.progress))}%</span></div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full bg-primary transition-[width]" style={{ width: `${Math.max(0, Math.min(100, job.progress))}%` }} /></div>
              <p className="mt-2 text-xs text-muted-foreground">İşlem sunucuda sürüyor. Durum kimliği tarayıcıda saklanır ve sayfaya dönünce yeniden alınır.</p>
            </div>
          )}
          {job?.status === 'failed' && <p className="text-sm text-destructive">{job.error || 'Yükleme işlenemedi.'}</p>}
          {error && (
            <Alert variant="destructive">
              <CircleAlert />
              <AlertTitle>Dosya işlenemedi</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          {displayedResult && (
            <Alert>
              <CircleCheck />
              <AlertTitle>
                {formatInteger(displayedResult.entries)} fiş incelendi, {formatInteger(displayedResult.alarms)} şüpheli
              </AlertTitle>
              <AlertDescription>
                <p>
                  {displayedResult.name} · bilgi kesim zamanı {formatDateTime(displayedResult.audit_as_of)}. Üstteki veri kümesi seçici artık bu dosyayı gösteriyor.
                </p>
                {displayedResult.warnings.map((warning) => (
                  <p key={warning}>{warning}</p>
                ))}
                <Button size="sm" className="mt-2" onClick={() => navigate('/inceleme')}>
                  İnceleme kuyruğunu aç
                </Button>
              </AlertDescription>
            </Alert>
          )}
        </div>
      </Section>
      <Section title="Gerekli alanlar" description="Alan adları dosyanın ilk satırında bu yazımla bulunmalıdır.">
        <ul className="flex flex-col gap-1.5 text-sm">
          {meta?.required_fields.map((field) => (
            <li key={field}>
              <code className="rounded bg-muted px-1.5 py-0.5 text-xs">{field}</code>
            </li>
          ))}
          <li className="text-muted-foreground">
            <code className="rounded bg-muted px-1.5 py-0.5 text-xs">text</code> isteğe bağlı; yalnız bağlantılı fişlerin açıklamalarını karşılaştırmak için kullanılır.
          </li>
        </ul>
        <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
          <code>cd_flag</code> borç için D, alacak için C olmalıdır. Örnek dosya daha önce değerlendirilmiş dönemden seçilmiştir; yeni bir doğruluk testi değildir. Yüklenen dosya ve varsa ek geçmiş, analiz kimliği altında sunucunun yerel depolamasında kalıcı tutulur.
        </p>
      </Section>
    </div>
  )
}

export function TransactionsPage() {
  return (
    <>
      <PageHeader title="İşlemler" description="Seçili veri kümesindeki bütün fişler ve yeni bir dosyanın etiketsiz analizi." />
      <Tabs defaultValue="all">
        <TabsList>
          <TabsTrigger value="all">Tüm fişler</TabsTrigger>
          <TabsTrigger value="upload">CSV ile analiz</TabsTrigger>
        </TabsList>
        <TabsContent value="all" className="mt-3">
          <EntryBrowser title="Fişler" description="Risk seviyesi fişin skorundan gelir; eşik altındaki fişler alarm üretmez." tiers={TIERS} initialTier="all" />
        </TabsContent>
        <TabsContent value="upload" className="mt-3">
          <UploadPanel />
        </TabsContent>
      </Tabs>
    </>
  )
}
