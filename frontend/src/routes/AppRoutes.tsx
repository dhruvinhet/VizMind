import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { AppShell } from '../layouts/AppShell'
import { Skeleton } from '../components/ui/Skeleton'

const AboutPage = lazy(() => import('../pages/AboutPage').then((module) => ({ default: module.AboutPage })))
const DashboardPage = lazy(() => import('../pages/DashboardPage').then((module) => ({ default: module.DashboardPage })))
const NotFoundPage = lazy(() => import('../pages/NotFoundPage').then((module) => ({ default: module.NotFoundPage })))
const SettingsPage = lazy(() => import('../pages/SettingsPage').then((module) => ({ default: module.SettingsPage })))
const UploadPage = lazy(() => import('../pages/UploadPage').then((module) => ({ default: module.UploadPage })))
const WorkflowDetailsPage = lazy(() => import('../pages/WorkflowDetailsPage').then((module) => ({ default: module.WorkflowDetailsPage })))
const WorkspacePage = lazy(() => import('../pages/WorkspacePage').then((module) => ({ default: module.WorkspacePage })))

export function AppRoutes() {
  return <Suspense fallback={<RouteFallback />}><Routes><Route element={<AppShell />}><Route index element={<DashboardPage />} /><Route path="upload" element={<UploadPage />} /><Route path="workspace" element={<WorkspacePage />} /><Route path="workflows/:workflowId" element={<WorkflowDetailsPage />} /><Route path="settings" element={<SettingsPage />} /><Route path="about" element={<AboutPage />} /><Route path="*" element={<NotFoundPage />} /></Route></Routes></Suspense>
}

function RouteFallback() {
  return <div className="space-y-4"><Skeleton className="h-24" /><Skeleton className="h-72" /></div>
}
