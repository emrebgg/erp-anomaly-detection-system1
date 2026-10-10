import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/app-shell'
import { ErrorBlock } from '@/components/primitives'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AppProvider } from '@/context/app-context'
import { useApp } from '@/context/app-state'
import { DashboardPage } from '@/pages/dashboard'
import { EntryDetailPage } from '@/pages/entry-detail'
import { LegislationPage } from '@/pages/legislation'
import { ReportsPage } from '@/pages/reports'
import { ReviewQueuePage } from '@/pages/review-queue'
import { TransactionsPage } from '@/pages/transactions'

function Pages() {
  const { metaError, meta, reloadMeta } = useApp()
  // Without the released model files no page has anything to show; say so once, in place.
  if (metaError && !meta) {
    return (
      <main className="mx-auto max-w-2xl p-6">
        <ErrorBlock error={metaError} onRetry={reloadMeta} />
      </main>
    )
  }
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<DashboardPage />} />
        <Route path="islemler" element={<TransactionsPage />} />
        <Route path="inceleme" element={<ReviewQueuePage />} />
        <Route path="inceleme/:entryId" element={<EntryDetailPage />} />
        <Route path="mevzuat" element={<LegislationPage />} />
        <Route path="raporlar" element={<ReportsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <TooltipProvider>
          <Pages />
        </TooltipProvider>
      </AppProvider>
    </BrowserRouter>
  )
}
