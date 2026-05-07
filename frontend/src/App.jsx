import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import Sidebar from './components/Sidebar'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import PatientAssessment from './pages/PatientAssessment'
import PatientRecords from './pages/PatientRecords'
import Analytics from './pages/Analytics'
import FacilityFinder from './pages/FacilityFinder'
import PopulationHealth from './pages/PopulationHealth'
import DeviceCapture from './pages/DeviceCapture'
import ReferralCenter from './pages/ReferralCenter'
import OfflineSync from './pages/OfflineSync'
import ComplianceCenter from './pages/ComplianceCenter'
import AarogyaCopilot from './components/AarogyaCopilot'

const DEFAULT_ROUTE = {
  CHW:    '/assess',
  DOCTOR: '/',
  ADMIN:  '/analytics',
}

function GuardedRoute({ user, allow, children }) {
  const defaultRoute = DEFAULT_ROUTE[user.role] || '/'
  return allow.includes(user.role) ? children : <Navigate to={defaultRoute} replace />
}

function AppShell() {
  const { user } = useAuth()

  if (!user) return <Login />

  const defaultRoute = DEFAULT_ROUTE[user.role] || '/'

  return (
    <div className="flex w-full min-h-screen bg-slate-950">
      <Sidebar />
      <main className="flex-1 overflow-auto min-w-0">
        <Routes>
          <Route path="/"           element={user.role === 'CHW' ? <Navigate to="/assess" replace /> : <Dashboard />} />
          <Route path="/assess"     element={<GuardedRoute user={user} allow={['CHW', 'DOCTOR']}><PatientAssessment /></GuardedRoute>} />
          <Route path="/records"    element={<PatientRecords />} />
          <Route path="/analytics"  element={<GuardedRoute user={user} allow={['DOCTOR', 'ADMIN']}><Analytics /></GuardedRoute>} />
          <Route path="/facilities" element={<FacilityFinder />} />
          <Route path="/devices"    element={<GuardedRoute user={user} allow={['CHW', 'DOCTOR']}><DeviceCapture /></GuardedRoute>} />
          <Route path="/referrals"  element={<ReferralCenter />} />
          <Route path="/sync"       element={<GuardedRoute user={user} allow={['CHW', 'DOCTOR']}><OfflineSync /></GuardedRoute>} />
          <Route path="/compliance" element={<GuardedRoute user={user} allow={['DOCTOR', 'ADMIN']}><ComplianceCenter /></GuardedRoute>} />
          <Route path="/population" element={<GuardedRoute user={user} allow={['DOCTOR', 'ADMIN']}><PopulationHealth /></GuardedRoute>} />
          <Route path="*"           element={<Navigate to={defaultRoute} replace />} />
        </Routes>
      </main>
      <AarogyaCopilot />
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </BrowserRouter>
  )
}
