import { useState } from 'react'
import { Activity, Shield, Stethoscope, BarChart3, ChevronRight, Lock } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { loginUser } from '../services/api'

const ROLE_CONFIG = [
  {
    role: 'CHW',
    icon: Stethoscope,
    title: 'Community Health Worker',
    desc: 'Village-level screening, patient intake, facility referrals',
    color: 'sky',
    border: 'border-sky-500/40 hover:border-sky-400',
    bg: 'bg-sky-500/10',
    text: 'text-sky-400',
  },
  {
    role: 'DOCTOR',
    icon: Shield,
    title: 'Medical Officer',
    desc: 'Clinical review, patient records, telemedicine consultations',
    color: 'purple',
    border: 'border-purple-500/40 hover:border-purple-400',
    bg: 'bg-purple-500/10',
    text: 'text-purple-400',
  },
  {
    role: 'ADMIN',
    icon: BarChart3,
    title: 'Health Administrator',
    desc: 'Population analytics, facility management, policy planning',
    color: 'amber',
    border: 'border-amber-500/40 hover:border-amber-400',
    bg: 'bg-amber-500/10',
    text: 'text-amber-400',
  },
]

export default function Login() {
  const { login } = useAuth()
  const [email, setEmail] = useState('chw@aarogya.ai')
  const [password, setPassword] = useState('Chw@12345')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async () => {
    if (!email.trim()) { setError('Please enter your email.'); return }
    setLoading(true)
    try {
      const res = await loginUser({
        email: email.trim().toLowerCase(),
        password,
      })
      login(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-6">
      <div className="w-full max-w-2xl">
        {/* Brand header */}
        <div className="text-center mb-10">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-sky-500 mb-4 shadow-lg shadow-sky-500/30">
            <Activity size={32} className="text-white" />
          </div>
          <h1 className="text-3xl font-bold text-white">AarogyaAI</h1>
          <p className="text-slate-400 mt-2">AI-Enabled Affordable Healthcare Platform</p>
          <p className="text-slate-600 text-sm mt-1">Government of Andhra Pradesh - Health, Medical & Family Welfare Dept</p>
        </div>

        <div className="card">
          <div className="flex items-center gap-2 mb-6">
            <Lock size={16} className="text-slate-400" />
            <h2 className="text-white font-semibold">Select your role to continue</h2>
          </div>

          {/* Role cards */}
          <div className="grid grid-cols-3 gap-3 mb-6">
            {ROLE_CONFIG.map(({ role, icon: Icon, title, desc, border, bg, text }) => (
              <button
                key={role}
                onClick={() => {
                  const demo = {
                    CHW: ['chw@aarogya.ai', 'Chw@12345'],
                    DOCTOR: ['medical.officer@aarogya.ai', 'Doctor@12345'],
                    ADMIN: ['health.admin@aarogya.ai', 'Admin@12345'],
                  }[role]
                  setEmail(demo[0])
                  setPassword(demo[1])
                  setError('')
                }}
                className={`relative p-4 rounded-xl border-2 text-left transition-all duration-200 cursor-pointer ${
                  email.includes(role === 'CHW' ? 'chw' : role === 'DOCTOR' ? 'medical.officer' : 'admin')
                    ? `${border.split(' ')[0]} ${bg}`
                    : 'border-slate-800 hover:border-slate-700 bg-slate-900/50'
                }`}
              >
                {email.includes(role === 'CHW' ? 'chw' : role === 'DOCTOR' ? 'medical.officer' : 'admin') && (
                  <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-sky-400" />
                )}
                <div className={`w-9 h-9 rounded-xl ${bg} flex items-center justify-center mb-3`}>
                  <Icon size={18} className={text} />
                </div>
                <p className={`text-sm font-semibold mb-1 ${email.includes(role === 'CHW' ? 'chw' : role === 'DOCTOR' ? 'medical.officer' : 'admin') ? 'text-white' : 'text-slate-300'}`}>{title}</p>
                <p className="text-slate-500 text-xs leading-snug">{desc}</p>
              </button>
            ))}
          </div>

          {/* Fields */}
          <div className="grid grid-cols-2 gap-4 mb-6">
            <div>
              <label className="label">Email *</label>
              <input
                className="input-field"
                placeholder="chw@aarogya.ai"
                value={email}
                onChange={e => { setEmail(e.target.value); setError('') }}
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                className="input-field"
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
              />
            </div>
          </div>

          {error && (
            <p className="text-red-400 text-sm mb-4">{error}</p>
          )}

          <button onClick={handleLogin} disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2 py-3">
            {loading ? 'Signing in...' : 'Access Platform'} <ChevronRight size={18} />
          </button>

          <p className="text-center text-slate-600 text-xs mt-4 flex items-center justify-center gap-1.5">
            <Shield size={11} /> DPDP Act 2023 Compliant - Anonymized data - Role-based access control
          </p>
        </div>
      </div>
    </div>
  )
}
