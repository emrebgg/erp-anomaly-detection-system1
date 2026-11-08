import { lazy } from 'react'
import { createBrowserRouter, Navigate } from 'react-router'
import { Layout } from '@/components/shell/Layout'
import { RouteError } from './RouteError'

const Home = lazy(() => import('@/features/home/HomePage'))
const Review = lazy(() => import('@/features/review/ReviewPage'))
const Cases = lazy(() => import('@/features/cases/CasesPage'))
const CaseDetail = lazy(() => import('@/features/cases/CaseDetailPage'))
const Evaluation = lazy(() => import('@/features/evaluation/EvaluationPage'))
const Comparison = lazy(() => import('@/features/evaluation/ComparisonPage'))
const Legislation = lazy(() => import('@/features/legislation/LegislationPage'))
const Help = lazy(() => import('@/features/help/HelpPage'))
const Preferences = lazy(() => import('@/features/help/PreferencesPage'))
const Showcase = import.meta.env.DEV ? lazy(() => import('@/features/dev/Showcase')) : null

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <Home /> },
      { path: 'satin-alma-inceleme', element: <Review module="procurement" /> },
      { path: 'ihale-inceleme', element: <Review module="tender" /> },
      { path: 'sozlesme-inceleme', element: <Review module="contract" /> },
      { path: 'odeme-mutabakat', element: <Review module="payment" /> },
      { path: 'yillik-alim-siniri', element: <Review module="budget" /> },
      { path: 'dosyalar', element: <Cases /> },
      { path: 'dosyalar/:id', element: <CaseDetail /> },
      { path: 'degerlendirme', element: <Evaluation /> },
      { path: 'degerlendirme/karsilastir', element: <Comparison /> },
      { path: 'mevzuat', element: <Legislation /> },
      { path: 'yardim', element: <Help /> },
      { path: 'tercihler', element: <Preferences /> },
      ...(Showcase ? [{ path: '_ui', element: <Showcase /> }] : []),
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])
