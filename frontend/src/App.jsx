import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import Layout from './components/Layout'
import { LoadingState } from './components/UI'

import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import HotelsPage from './pages/HotelsPage'
import RoomsPage from './pages/RoomsPage'
import BookingsPage from './pages/BookingsPage'
import BookingDetailPage from './pages/BookingDetailPage'
import GuestsPage from './pages/GuestsPage'
import CancellationPredictionPage from './pages/CancellationPredictionPage'
import RiskAnalysisPage from './pages/RiskAnalysisPage'
import BatchPredictionPage from './pages/BatchPredictionPage'
import PredictionExplanationPage from './pages/PredictionExplanationPage'
import NoShowPredictionPage from './pages/NoShowPredictionPage'
import OccupancyForecastPage from './pages/OccupancyForecastPage'
import RevenueAnalyticsPage from './pages/RevenueAnalyticsPage'
import SeasonalDemandPage from './pages/SeasonalDemandPage'
import RoomRecommendationsPage from './pages/RoomRecommendationsPage'
import CancellationPreventionPage from './pages/CancellationPreventionPage'
import AlertsPage from './pages/AlertsPage'
import ReportsPage from './pages/ReportsPage'
import ModelPerformancePage from './pages/ModelPerformancePage'
import UserManagementPage from './pages/UserManagementPage'
import SettingsPage from './pages/SettingsPage'

function ProtectedRoute({ children, roles }) {
  const { user, loading, roleName } = useAuth()
  if (loading) {
    return (
      <div className="p-8">
        <LoadingState message="Verifying session..." />
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(roleName)) {
    return <Navigate to="/dashboard" replace />
  }
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="hotels" element={<HotelsPage />} />
            <Route path="rooms" element={<RoomsPage />} />
            <Route path="bookings" element={<BookingsPage />} />
            <Route path="bookings/:id" element={<BookingDetailPage />} />
            <Route
              path="guests"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'hotel_staff']}>
                  <GuestsPage />
                </ProtectedRoute>
              }
            />
            <Route path="predict" element={<CancellationPredictionPage />} />
            <Route path="risk-analysis" element={<RiskAnalysisPage />} />
            <Route
              path="batch-prediction"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'data_analyst']}>
                  <BatchPredictionPage />
                </ProtectedRoute>
              }
            />
            <Route path="explanations" element={<PredictionExplanationPage />} />
            <Route path="noshow-prediction" element={<NoShowPredictionPage />} />
            <Route path="occupancy-forecast" element={<OccupancyForecastPage />} />
            <Route
              path="revenue-analytics"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'data_analyst']}>
                  <RevenueAnalyticsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="seasonal-demand"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'data_analyst']}>
                  <SeasonalDemandPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="room-recommendations"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'hotel_staff']}>
                  <RoomRecommendationsPage />
                </ProtectedRoute>
              }
            />
            <Route path="cancellation-prevention" element={<CancellationPreventionPage />} />
            <Route path="alerts" element={<AlertsPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route
              path="model-performance"
              element={
                <ProtectedRoute roles={['super_admin', 'hotel_manager', 'data_analyst']}>
                  <ModelPerformancePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="users"
              element={
                <ProtectedRoute roles={['super_admin']}>
                  <UserManagementPage />
                </ProtectedRoute>
              }
            />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
