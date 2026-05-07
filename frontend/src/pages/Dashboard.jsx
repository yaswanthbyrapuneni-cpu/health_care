import { useEffect, useState } from 'react'
import { Users, Building2, MapPin, Activity, TrendingUp, AlertCircle, CheckCircle2, Zap, Stethoscope, BarChart3 } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts'
import StatCard from '../components/StatCard'
import { getSummary, getRiskFlags, getTopComplaints, getModelMetrics } from '../services/api'
import { useAuth } from '../context/AuthContext'

const DISEASE_COLORS = {
  'Fever / Infection': '#f97316',
  'Respiratory': '#3b82f6',
  'Hypertension / CVD': '#ef4444',
  'Diabetes': '#a855f7',
  'Musculoskeletal': '#eab308',
  'Gastrointestinal': '#22c55e',
  'Other': '#64748b',
}

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-sm">
        <p className="text-slate-300 font-medium">{label}</p>
        <p className="text-sky-400">{payload[0].value} cases</p>
      </div>
    )
  }
  return null
}

const ROLE_BANNER = {
  CHW: {
    icon: Stethoscope,
    color: 'border-sky-500/25 bg-sky-500/5',
    iconColor: 'text-sky-400 bg-sky-500/20',
    title: 'Community Health Worker Portal',
    desc: 'Screen patients, record vitals and get instant AI diagnosis. Refer high-risk patients to PHC.',
  },
  DOCTOR: {
    icon: Activity,
    color: 'border-purple-500/25 bg-purple-500/5',
    iconColor: 'text-purple-400 bg-purple-500/20',
    title: 'Medical Officer Dashboard',
    desc: 'Review AI-diagnosed cases, monitor facility-level disease trends, and manage telemedicine referrals.',
  },
  ADMIN: {
    icon: BarChart3,
    color: 'border-amber-500/25 bg-amber-500/5',
    iconColor: 'text-amber-400 bg-amber-500/20',
    title: 'Health Administrator Console',
    desc: 'District-wide population health surveillance, AI model performance tracking, and facility management.',
  },
}

export default function Dashboard() {
  const { user } = useAuth()
  const [summary, setSummary] = useState(null)
  const [riskFlags, setRiskFlags] = useState(null)
  const [topComplaints, setTopComplaints] = useState([])
  const [metrics, setMetrics] = useState(null)

  useEffect(() => {
    getSummary().then(r => setSummary(r.data)).catch(() => {})
    getRiskFlags().then(r => setRiskFlags(r.data)).catch(() => {})
    getTopComplaints(10).then(r => setTopComplaints(r.data)).catch(() => {})
    getModelMetrics().then(r => setMetrics(r.data)).catch(() => {})
  }, [])

  const diseaseData = summary
    ? Object.entries(summary.disease_distribution).map(([name, value]) => ({ name, value }))
    : []

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">AarogyaAI Dashboard</h1>
        <p className="text-slate-400 mt-1">AI-Enabled Affordable Healthcare Platform - Andhra Pradesh</p>
      </div>

      {/* Role-specific welcome banner */}
      {user && (() => {
        const banner = ROLE_BANNER[user.role]
        if (!banner) return null
        const Icon = banner.icon
        return (
          <div className={`mb-6 card ${banner.color}`}>
            <div className="flex items-center gap-4">
              <div className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${banner.iconColor}`}>
                <Icon size={20} />
              </div>
              <div>
                <p className="text-white font-semibold text-sm">
                  Welcome, {user.name} - {banner.title}
                </p>
                <p className="text-slate-400 text-xs mt-0.5">{banner.desc}</p>
              </div>
            </div>
          </div>
        )
      })()}

      {/* AI System Accuracy Banner */}
      {metrics && (
        <div className="mb-6 card border-sky-500/25 bg-sky-500/5">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-9 h-9 rounded-xl bg-sky-500/20 flex items-center justify-center flex-shrink-0">
              <Zap size={18} className="text-sky-400" />
            </div>
            <div>
              <p className="text-sky-300 font-semibold">AI Diagnostic Engine Active</p>
              <p className="text-slate-500 text-xs">
                {metrics.n_samples?.toLocaleString()} AP patient records - {metrics.n_features} clinical features - {metrics.classes?.length} disease categories - LightGBM ensemble
              </p>
            </div>
            <CheckCircle2 size={18} className="text-sky-400 ml-auto" />
          </div>

          {/* ML classifier accuracy */}
          {metrics.binary_classifiers && Object.values(metrics.binary_classifiers).some(m => m.balanced_accuracy > 0) && (
            <div className="grid grid-cols-4 gap-3">
              {Object.entries(metrics.binary_classifiers).map(([disease, m]) => (
                <div key={disease} className="bg-slate-800/60 rounded-xl p-3 text-center">
                  <p className="text-2xl font-bold text-emerald-400">
                    {m.balanced_accuracy > 0 ? `${(m.balanced_accuracy * 100).toFixed(0)}%` : '-'}
                  </p>
                  <p className="text-slate-400 text-xs mt-0.5 leading-tight">{disease}</p>
                  <p className="text-slate-600 text-xs">F1 {m.f1?.toFixed(2) || '-'} - AUC {m.auc?.toFixed(2) || '-'}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <StatCard label="Total Patients" value={summary?.total_patients?.toLocaleString() || '-'} icon={Users} color="sky" sub="Registered in AP" />
        <StatCard label="Total Visits" value={summary?.total_visits?.toLocaleString() || '-'} icon={Activity} color="green" sub="PHC + UPHC" />
        <StatCard label="Facilities" value={summary?.total_facilities?.toLocaleString() || '-'} icon={Building2} color="purple" sub="Across AP" />
        <StatCard label="Districts" value={summary?.total_districts || '-'} icon={MapPin} color="amber" sub="Districts covered" />
      </div>

      {/* Risk Flags */}
      {riskFlags && (
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div className="card flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl bg-red-500/10 flex items-center justify-center">
              <AlertCircle size={18} className="text-red-400" />
            </div>
            <div>
              <p className="text-slate-400 text-sm">Hypertension Cases</p>
              <p className="text-xl font-bold text-red-400">{riskFlags.hypertension_cases?.toLocaleString()}</p>
            </div>
          </div>
          <div className="card flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl bg-purple-500/10 flex items-center justify-center">
              <Activity size={18} className="text-purple-400" />
            </div>
            <div>
              <p className="text-slate-400 text-sm">Diabetes Cases</p>
              <p className="text-xl font-bold text-purple-400">{riskFlags.diabetes_cases?.toLocaleString()}</p>
            </div>
          </div>
          <div className="card flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 flex items-center justify-center">
              <TrendingUp size={18} className="text-amber-400" />
            </div>
            <div>
              <p className="text-slate-400 text-sm">Fever Cases</p>
              <p className="text-xl font-bold text-amber-400">{riskFlags.fever_cases?.toLocaleString()}</p>
            </div>
          </div>
        </div>
      )}

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-6">
        {/* Disease Distribution Pie */}
        <div className="card">
          <h2 className="text-white font-semibold mb-4">Disease Distribution</h2>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie data={diseaseData} cx="50%" cy="50%" innerRadius={60} outerRadius={110}
                dataKey="value" nameKey="name" label={({ percent }) => `${(percent * 100).toFixed(0)}%`}
                labelLine={false}>
                {diseaseData.map((entry) => (
                  <Cell key={entry.name} fill={DISEASE_COLORS[entry.name] || '#64748b'} />
                ))}
              </Pie>
              <Tooltip formatter={(v) => [`${v} cases`, '']} contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 12 }} />
              <Legend iconType="circle" iconSize={8} formatter={(v) => <span className="text-slate-300 text-xs">{v}</span>} />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Top Complaints Bar */}
        <div className="card">
          <h2 className="text-white font-semibold mb-4">Top 10 Complaints</h2>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={topComplaints} layout="vertical" margin={{ left: 10, right: 20 }}>
              <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis type="category" dataKey="complaint" tick={{ fill: '#94a3b8', fontSize: 11 }} width={130} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="count" fill="#0ea5e9" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
