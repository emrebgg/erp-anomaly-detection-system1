import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { AppShell } from '@/components/layout/app-shell'
import { ErrorBlock, LoadingBlock } from '@/components/primitives'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AppProvider } from '@/context/app-context'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'

const DashboardPage = lazy(() => import('@/pages/dashboard').then((module) => ({ default: module.DashboardPage })))
const EntryDetailPage = lazy(() => import('@/pages/entry-detail').then((module) => ({ default: module.EntryDetailPage })))
const LegislationPage = lazy(() => import('@/pages/legislation').then((module) => ({ default: module.LegislationPage })))
const ProcurementReviewPage = lazy(() => import('@/pages/procurement-review').then((module) => ({ default: module.ProcurementReviewPage })))
const ProcurementSourcesPage = lazy(() => import('@/pages/procurement-sources').then((module) => ({ default: module.ProcurementSourcesPage })))
const ResearchHubPage = lazy(() => import('@/pages/research-hub').then((module) => ({ default: module.ResearchHubPage })))
const ProcurementDataPage = lazy(() => import('@/pages/procurement-data').then((module) => ({ default: module.ProcurementDataPage })))
const ProcurementHomePage = lazy(() => import('@/pages/procurement-home').then((module) => ({ default: module.ProcurementHomePage })))
const ProcurementProjectPage = lazy(() => import('@/pages/procurement-project').then((module) => ({ default: module.ProcurementProjectPage })))
const ReportsPage = lazy(() => import('@/pages/reports').then((module) => ({ default: module.ReportsPage })))
const ReviewQueuePage = lazy(() => import('@/pages/review-queue').then((module) => ({ default: module.ReviewQueuePage })))
const TransactionsPage = lazy(() => import('@/pages/transactions').then((module) => ({ default: module.TransactionsPage })))
const RealDataPage = lazy(() => import('@/pages/real-data').then((module) => ({ default: module.RealDataPage })))
const SalesRealPage = lazy(() => import('@/pages/sales-real').then((module) => ({ default: module.SalesRealPage })))
const SalesInvoicesPage = lazy(() => import('@/pages/sales-invoices').then((module) => ({ default: module.SalesInvoicesPage })))
const LabeledInvoicesPage = lazy(() => import('@/pages/labeled-invoices').then((module) => ({ default: module.LabeledInvoicesPage })))
const InvoiceOverviewPage = lazy(() => import('@/pages/invoice-workspace').then((module) => ({ default: module.InvoiceOverviewPage })))
const InvoiceExplorerPage = lazy(() => import('@/pages/invoice-workspace').then((module) => ({ default: module.InvoiceExplorerPage })))
const InvoicePlaygroundPage = lazy(() => import('@/pages/invoice-workspace').then((module) => ({ default: module.InvoicePlaygroundPage })))
const ExpertReviewPage = lazy(() => import('@/pages/expert-review').then((module) => ({ default: module.ExpertReviewPage })))
const AnomalyCoveragePage = lazy(() => import('@/pages/anomaly-coverage').then((module) => ({ default: module.AnomalyCoveragePage })))
const LabeledErpPage = lazy(() => import('@/pages/labeled-erp').then((module) => ({ default: module.LabeledErpPage })))
const LabeledErpsimPage = lazy(() => import('@/pages/labeled-erpsim').then((module) => ({ default: module.LabeledErpsimPage })))
const TeacherDemoPage = lazy(() => import('@/pages/teacher-demo').then((module) => ({ default: module.TeacherDemoPage })))
const GroupedErpsimPage = lazy(() => import('@/pages/grouped-erpsim').then((module) => ({ default: module.GroupedErpsimPage })))
const CardPaymentsPage = lazy(() => import('@/pages/card-payments').then((module) => ({ default: module.CardPaymentsPage })))
const IeeeCisPage = lazy(() => import('@/pages/ieee-cis').then((module) => ({ default: module.IeeeCisPage })))
const ResearchComparisonPage = lazy(() => import('@/pages/research-comparison').then((module) => ({ default: module.ResearchComparisonPage })))
const SalesAuditPage = lazy(() => import('@/pages/sales-audit').then((module) => ({ default: module.SalesAuditPage })))
const PayablesPilotPage = lazy(() => import('@/pages/payables-pilot').then((module) => ({ default: module.PayablesPilotPage })))
const LocalApplication = lazy(() => import('@/pages/local-application').then(module => ({ default: module.LocalApplication })))

function ApplicationProfile() {
  const state = useApi<{ mode: 'local' | 'research'; version: number }>('/api/client-profile')
  if (state.loading) return <main className="mx-auto max-w-2xl p-6"><LoadingBlock rows={5} /></main>
  if (state.error || !state.data || !['local', 'research'].includes(state.data.mode) || state.data.version !== 1) return <main className="mx-auto max-w-2xl p-6"><ErrorBlock error={state.error || new Error('Uygulama bağlantısı doğrulanamadı. Başlatma dosyasını yeniden açın.')} onRetry={state.reload} /></main>
  const localMode = state.data.mode === 'local'
  return <AppProvider localMode={localMode}><TooltipProvider><Suspense fallback={<main className="p-6"><LoadingBlock rows={5} /></main>}>{localMode ? <LocalApplication /> : <Pages />}</Suspense></TooltipProvider></AppProvider>
}

function Pages() {
  const { metaError, meta, reloadMeta } = useApp()
  const location = useLocation()
  const { data: deploymentMode } = useApi<{ review_only: boolean }>('/api/expert-review/mode')
  const independentRealData = ['/', '/synb2b-inceleme', '/fatura-denemesi', '/satis-denetimi', '/karsilastirmalar', '/gercek-veri', '/gercek-satis', '/satis-faturalari', '/etiketli-faturalar', '/uzman-incelemesi', '/kapsam', '/etiketli-erp', '/etiketli-erpsim', '/hoca-demo', '/grup-dogrulama', '/kart-odemeleri', '/ieee-cis'].includes(location.pathname)
  if (deploymentMode?.review_only && location.pathname !== '/uzman-incelemesi') {
    return <Navigate to="/uzman-incelemesi" replace />
  }
  // Real process/sales analyses have their own source and model artifacts.
  if (metaError && !meta && !independentRealData && !['/fatura-odeme', '/synb2b-sonuclar', '/mevzuat', '/satin-alma-inceleme', '/veri-kaynaklari', '/arastirma', '/arastirma/mevzuat-plani', '/proje-ozeti'].includes(location.pathname)) {
    return (
      <main className="mx-auto max-w-2xl p-6">
        <ErrorBlock error={metaError} onRetry={reloadMeta} />
      </main>
    )
  }
  return (
    <Suspense fallback={<main className="mx-auto w-full max-w-2xl p-6"><LoadingBlock rows={6} /></main>}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<ProcurementHomePage />} />
          <Route path="fatura-odeme" element={<PayablesPilotPage />} />
          <Route path="synb2b-sonuclar" element={<InvoiceOverviewPage />} />
          <Route path="synb2b-inceleme" element={<InvoiceExplorerPage />} />
          <Route path="fatura-denemesi" element={<InvoicePlaygroundPage />} />
          <Route path="arastirma/genel-bakis" element={<DashboardPage />} />
          <Route path="islemler" element={<TransactionsPage />} />
          <Route path="gercek-veri" element={<RealDataPage />} />
          <Route path="gercek-satis" element={<SalesRealPage />} />
          <Route path="satis-faturalari" element={<SalesInvoicesPage />} />
          <Route path="etiketli-faturalar" element={<LabeledInvoicesPage />} />
          <Route path="uzman-incelemesi" element={<ExpertReviewPage />} />
          <Route path="kapsam" element={<AnomalyCoveragePage />} />
          <Route path="etiketli-erp" element={<LabeledErpPage />} />
          <Route path="etiketli-erpsim" element={<LabeledErpsimPage />} />
          <Route path="hoca-demo" element={<TeacherDemoPage />} />
          <Route path="grup-dogrulama" element={<GroupedErpsimPage />} />
          <Route path="kart-odemeleri" element={<CardPaymentsPage />} />
          <Route path="ieee-cis" element={<IeeeCisPage />} />
          <Route path="karsilastirmalar" element={<ResearchComparisonPage />} />
          <Route path="satis-denetimi" element={<SalesAuditPage />} />
          <Route path="inceleme" element={<ReviewQueuePage />} />
          <Route path="inceleme/:entryId" element={<EntryDetailPage />} />
          <Route path="mevzuat" element={<ProcurementSourcesPage />} />
          <Route path="arastirma/mevzuat-plani" element={<LegislationPage />} />
          <Route path="arastirma" element={<ResearchHubPage />} />
          <Route path="satin-alma-inceleme" element={<ProcurementReviewPage />} />
          <Route path="veri-kaynaklari" element={<ProcurementDataPage />} />
          <Route path="proje-ozeti" element={<ProcurementProjectPage />} />
          <Route path="raporlar" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ApplicationProfile />
    </BrowserRouter>
  )
}
