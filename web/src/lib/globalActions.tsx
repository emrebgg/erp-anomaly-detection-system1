import { useMemo } from 'react'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useQueryClient } from '@tanstack/react-query'
import {
  Archive,
  Download,
  FolderOpen,
  BookOpen,
  Sparkles,
  Plus,
  Printer,
  FileDown,
  Moon,
  Keyboard,
  SlidersHorizontal,
  RefreshCw,
  Power,
  FileSpreadsheet,
  Command,
  Upload,
} from 'lucide-react'
import { endpoints } from './api/endpoints'
import { errorMessage } from './api/client'
import { saveBlob, downloadUrl } from './download'
import { usePrefs } from '@/stores/prefs'
import { useActions } from '@/stores/actions'
import { MODULE_LIST } from './modules'
import { MODULE_ICON } from './nav'
import { qk } from './queries'
import { fmt } from './format'
import type { QuickActionId } from '@/stores/prefs'

export interface GlobalAction {
  id: string
  label: string
  group: string
  icon: React.ReactNode
  shortcut?: string
  keywords?: string
  run: () => void
}

export async function downloadBackup() {
  const t = toast.loading('Yedek hazırlanıyor…')
  try {
    const { blob, filename } = await endpoints.backup.download()
    saveBlob(blob, filename ?? `satinalma-yedek-${fmt.today()}.json.gz`)
    usePrefs.getState().set({ lastBackupAt: new Date().toISOString() })
    toast.success('Yedek indirildi', { id: t, description: 'Satın alma dosyaları, notları ve geçmişi dahil. Dosya şifrelenmemiştir.' })
  } catch (e) {
    toast.error('Yedek indirilemedi', { id: t, description: errorMessage(e) })
  }
}

export function cycleTheme() {
  const p = usePrefs.getState()
  const next = p.theme === 'light' ? 'dark' : p.theme === 'dark' ? 'system' : 'light'
  p.set({ theme: next })
  toast(`Tema: ${next === 'light' ? 'Açık' : next === 'dark' ? 'Koyu' : 'Sistem'}`)
}

export function useGlobalActions(): GlobalAction[] {
  const nav = useNavigate()
  const qc = useQueryClient()
  const { setShortcuts, setExportOpen } = useActions()
  return useMemo(() => {
    const list: GlobalAction[] = [
      ...MODULE_LIST.map((m) => {
        const Icon = MODULE_ICON[m.key]
        return {
          id: `new-${m.key}`,
          label: `Yeni ${m.title.toLocaleLowerCase('tr-TR')}`,
          group: 'Yeni',
          icon: <Icon />,
          keywords: `yeni başlat ${m.short}`,
          run: () => nav(`${m.route}?new=1`),
        }
      }),
      {
        id: 'try-example',
        label: 'Örnekle dene',
        group: 'Yeni',
        icon: <Sparkles />,
        keywords: 'örnek demo sentetik',
        run: () => nav('/satin-alma-inceleme?example=line_signals'),
      },
      {
        id: 'upload',
        label: 'Dosyamı incele',
        group: 'Yeni',
        icon: <Upload />,
        keywords: 'yükle excel json dosya',
        run: () => nav('/satin-alma-inceleme?upload=1'),
      },
      {
        id: 'template',
        label: 'Boş Excel şablonunu indir',
        group: 'Dosyalar',
        icon: <FileSpreadsheet />,
        keywords: 'şablon template',
        run: () => downloadUrl(endpoints.templateUrl('blank')),
      },
      {
        id: 'template-example',
        label: 'Doldurulmuş Excel örneğini indir',
        group: 'Dosyalar',
        icon: <FileSpreadsheet />,
        run: () => downloadUrl(endpoints.templateUrl('example')),
      },
      { id: 'backup', label: 'Yedek indir', group: 'Dosyalar', icon: <Archive />, keywords: 'yedekle backup', run: downloadBackup },
      { id: 'cases', label: 'Kayıtlı dosyalar', group: 'Git', icon: <FolderOpen />, shortcut: 'g d', run: () => nav('/dosyalar') },
      {
        id: 'board',
        label: 'Kayıt panosu (durum sütunları)',
        group: 'Git',
        icon: <FolderOpen />,
        keywords: 'kanban pano',
        run: () => {
          usePrefs.getState().set({ casesView: 'board' })
          nav('/dosyalar')
        },
      },
      { id: 'legislation', label: 'Mevzuatta ara', group: 'Git', icon: <BookOpen />, shortcut: 'g m', run: () => nav('/mevzuat') },
      {
        id: 'export',
        label: 'Dışa aktar · PDF, Word, Excel',
        group: 'Bu ekran',
        icon: <FileDown />,
        shortcut: 'mod+e',
        keywords: 'pdf word excel rapor indir',
        run: () => {
          if (useActions.getState().exportTarget) setExportOpen(true)
          else toast('Dışa aktarılacak bir inceleme yok', { description: 'Önce bir inceleme çalıştırın veya kayıtlı bir dosya açın.' })
        },
      },
      {
        id: 'print',
        label: 'Yazdır',
        group: 'Bu ekran',
        icon: <Printer />,
        shortcut: 'mod+shift+p',
        run: () => window.print(),
      },
      { id: 'theme', label: 'Temayı değiştir', group: 'Tercihler', icon: <Moon />, shortcut: 'mod+shift+l', run: cycleTheme },
      { id: 'prefs', label: 'Tercihler', group: 'Tercihler', icon: <SlidersHorizontal />, shortcut: 'g t', run: () => nav('/tercihler') },
      { id: 'shortcuts', label: 'Klavye kısayolları', group: 'Yardım', icon: <Keyboard />, shortcut: 'shift+?', run: () => setShortcuts(true) },
      {
        id: 'model',
        label: 'Model durumunu yenile',
        group: 'Yardım',
        icon: <RefreshCw />,
        run: () => {
          qc.invalidateQueries({ queryKey: qk.model })
          toast('Model durumu yenileniyor')
        },
      },
      { id: 'help', label: 'Yardım ve yedek', group: 'Yardım', icon: <Download />, shortcut: 'g y', run: () => nav('/yardim') },
      { id: 'stop', label: 'Uygulamayı durdur', group: 'Yardım', icon: <Power />, keywords: 'kapat durdur', run: () => nav('/yardim#durdur') },
    ]
    return list
  }, [nav, qc, setShortcuts, setExportOpen])
}

export const QUICK_ACTIONS: Record<QuickActionId, { label: string; icon: React.ReactNode; actionId: string }> = {
  'new-review': { label: 'Yeni inceleme', icon: <Plus />, actionId: 'new-procurement' },
  'try-example': { label: 'Örnekle dene', icon: <Sparkles />, actionId: 'try-example' },
  export: { label: 'Dışa aktar', icon: <FileDown />, actionId: 'export' },
  backup: { label: 'Yedek indir', icon: <Archive />, actionId: 'backup' },
  cases: { label: 'Kayıtlar', icon: <FolderOpen />, actionId: 'cases' },
  upload: { label: 'Dosya yükle', icon: <Upload />, actionId: 'upload' },
  legislation: { label: 'Mevzuat', icon: <BookOpen />, actionId: 'legislation' },
  print: { label: 'Yazdır', icon: <Printer />, actionId: 'print' },
  palette: { label: 'Komutlar', icon: <Command />, actionId: 'palette' },
}
