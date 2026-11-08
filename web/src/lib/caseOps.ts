import { toast } from 'sonner'
import type { CaseFull, CaseMeta, CaseStatus } from './api/types'
import { endpoints } from './api/endpoints'
import { ApiError, errorMessage } from './api/client'
import { actorName, usePrefs } from '@/stores/prefs'
import { invalidateCases, queryClient, qk } from './queries'
import { announceCasesChanged } from './sync'
import { caseStatus } from './labels'
import { moduleOfResult } from './modules'
import type { ExportFormat, TemplateId } from '@/features/export/model'
import type { ExportTarget } from '@/stores/actions'

export async function updateCase(meta: Pick<CaseMeta, 'id' | 'title' | 'status' | 'notes' | 'revision'>, patch: Partial<Pick<CaseMeta, 'title' | 'status' | 'notes'>>) {
  try {
    const r = await endpoints.cases.update(meta.id, {
      title: patch.title ?? meta.title,
      status: (patch.status ?? meta.status) as CaseStatus,
      notes: patch.notes ?? meta.notes,
      actor: actorName(),
      expected_revision: meta.revision,
    })
    queryClient.setQueryData(qk.case(meta.id), (old: CaseFull | undefined) => (old ? { ...old, ...r } : r))
    invalidateCases()
    announceCasesChanged(meta.id)
    return r
  } catch (e) {
    if (e instanceof ApiError && e.kind === 'conflict') {
      toast.error('Kayıt başka bir pencerede değişti', { description: 'Güncel hâli yüklendi; değişikliğinizi yeniden uygulayın.' })
      queryClient.invalidateQueries({ queryKey: qk.case(meta.id) })
      invalidateCases()
    } else toast.error('Kayıt güncellenemedi', { description: errorMessage(e) })
    throw e
  }
}

export async function setStatus(meta: CaseMeta, status: CaseStatus) {
  await updateCase(meta, { status })
  toast.success(`Durum: ${caseStatus[status]}`, { description: meta.title })
}

const pendingDeletes = new Map<string, number>()
export const hiddenCases = new Set<string>()

export function deleteWithUndo(items: CaseMeta[], onHide?: () => void) {
  const ids = items.map((i) => i.id)
  ids.forEach((id) => hiddenCases.add(id))
  onHide?.()
  queryClient.invalidateQueries({ queryKey: ['cases'] })
  const timer = window.setTimeout(async () => {
    let ok = 0
    for (const c of items) {
      try {
        await endpoints.cases.remove(c.id, c.revision)
        usePrefs.getState().forget(c.id)
        ok++
      } catch (e) {
        toast.error(`“${c.title}” silinemedi`, { description: errorMessage(e) })
      } finally {
        hiddenCases.delete(c.id)
        pendingDeletes.delete(c.id)
      }
    }
    invalidateCases()
    announceCasesChanged()
    if (ok) toast(`${ok} kayıt kalıcı olarak silindi`)
  }, 6000)
  ids.forEach((id) => pendingDeletes.set(id, timer))
  toast(`${items.length === 1 ? `“${items[0].title}”` : `${items.length} kayıt`} silinecek`, {
    description: '6 saniye içinde geri alabilirsiniz.',
    duration: 6000,
    action: {
      label: 'Geri al',
      onClick: () => {
        window.clearTimeout(timer)
        ids.forEach((id) => {
          hiddenCases.delete(id)
          pendingDeletes.delete(id)
        })
        queryClient.invalidateQueries({ queryKey: ['cases'] })
        onHide?.()
        toast.success('Silme geri alındı')
      },
    },
  })
}

export function caseTarget(c: CaseFull): ExportTarget {
  return {
    kind: 'case',
    title: c.title,
    status: c.status,
    notes: c.notes,
    history: c.history.map((h) => ({ at: h.at, actor: h.actor, kind: h.kind === 'saved' ? 'Kaydedildi' : h.kind === 'updated' ? 'Güncellendi' : 'Yedekten eklendi' })),
    caseId: c.id,
    result: c.snapshot.result,
    input: c.snapshot.input,
  }
}

export async function exportCase(id: string, format: ExportFormat, template: TemplateId = 'full') {
  const { quickExport } = await import('@/features/export/engine')
  try {
    const c = await queryClient.fetchQuery({ queryKey: qk.case(id), queryFn: () => endpoints.cases.get(id) })
    await quickExport(caseTarget(c), moduleOfResult(c.snapshot.result), format, template)
  } catch (e) {
    toast.error('Kayıt açılamadı', { description: errorMessage(e) })
  }
}
