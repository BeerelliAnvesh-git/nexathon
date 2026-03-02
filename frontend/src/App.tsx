import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom"

import { DashboardLayout } from "@/layout/dashboard-layout"
import { AlertsPage } from "@/pages/alerts-page"
import { AnalyticsPage } from "@/pages/analytics-page"
import { LoginPage } from "@/pages/login-page"
import { MapPage } from "@/pages/map-page"
import { OverviewPage } from "@/pages/overview-page"
import { VerifyPage } from "@/pages/verify-page"
import { useAuth } from "@/providers/auth-provider"
import { TelemetryProvider } from "@/providers/telemetry-provider"

function ProtectedLayout() {
  const { user } = useAuth()

  if (!user) {
    return <Navigate to="/login" replace />
  }

  return (
    <TelemetryProvider>
      <DashboardLayout />
    </TelemetryProvider>
  )
}

function AuthOnlyLayout() {
  const { user } = useAuth()

  if (user) {
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AuthOnlyLayout />}>
          <Route path="/login" element={<LoginPage />} />
        </Route>

        <Route element={<ProtectedLayout />}>
          <Route path="/dashboard" element={<OverviewPage />} />
          <Route path="/dashboard/map" element={<MapPage />} />
          <Route path="/dashboard/analytics" element={<AnalyticsPage />} />
          <Route path="/dashboard/alerts" element={<AlertsPage />} />
          <Route path="/dashboard/verify" element={<VerifyPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}