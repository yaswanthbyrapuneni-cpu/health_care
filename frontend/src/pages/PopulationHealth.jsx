import { useEffect, useState } from 'react'
import { AlertCircle, Users, Zap, Shield, CheckCircle2, Target } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { getRiskFlags, getSummary, getModelMetrics } from '../services/api'

const CT = ({ active, payload, label }) => active && payload?.length ? (
  <div className="bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs">
    <p className="text-slate-300 font-medium">{label}</p>
    <p className="text-sky-400">{payload[0].value?.toLocaleString()} patients</p>
  </div>
) : null

const RULE_LABELS = {
  'Hypertension / CVD': { color: '#ef4444', threshold: 'Systole >= 140 mmHg' },
  'Diabetes':           { color: '#a855f7', threshold: 'RBS >= 200 mg/dL' },
  'Fever / Infection':  { color: '#f97316', threshold: 'Temp >= 99.5 deg F' },
  'Respiratory':        { color: '#3b82f6', threshold: 'SpO2 < 95%' },
}

export default function PopulationHealth() {
  const [flags, setFlags]     = useState(null)
  const [summary, setSummary] = useState(null)
  const [metrics, setMetrics] = useState(null)

  useEffect(() => {
    getRiskFlags().then(r => setFlags(r.data)).catch(() => {})
    getSummary().then(r => setSummary(r.data)).catch(() => {})
    getModelMetrics().then(r => setMetrics(r.data)).catch(() => {})
  }, [])

  const riskData = flags ? [
    { name: 'Hypertension', value: flags.hypertension_cases, color: '#ef4444' },
    { name: 'Diabetes',     value: flags.diabetes_cases,     color: '#a855f7' },
    { name: 'Fever',        value: flags.fever_cases,        color: '#f97316' },
    { name: 'Low SpO2',    value: flags.low_spo2_cases,     color: '#3b82f6' },
    { name: 'Underweight',  value: flags.underweight_cases,  color: '#eab308' },
    { name: 'Obese',        value: flags.obese_cases,        color: '#ec4899' },
  ] : []

  const binaryMetrics = metrics?.binary_classifiers || {}

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Users size={24} className="text-sky-400" /> Population Health
        </h1>
        <p className="text-slate-400 mt-1">Real-time health surveillance, AI performance metrics, and compliance status</p>
      </div>

      {/* AI Accuracy Banner */}
      {metrics && (
        <div className="card mb-6 border-sky-500/30 bg-sky-500/5">
          <div className="flex items-center gap-3 mb-5">
            <div className="w-10 h-10 rounded-xl bg-sky-500/20 flex items-center justify-center">
              <Zap size={20} className="text-sky-400" />
            </div>
            <div>
              <p className="text-white font-semibold">AI Diagnostic Engine - LightGBM Binary Ensemble</p>
              <p className="text-slate-500 text-xs mt-0.5">
                {metrics.n_samples?.toLocaleString()} AP patient records - {metrics.n_features} clinical features - {metrics.classes?.length} disease categories
              </p>
            </div>
            <CheckCircle2 size={18} className="text-sky-400 ml-auto" />
          </div>

          {/* ML binary classifier metrics */}
          {Object.keys(binaryMetrics).length > 0 && (
            <>
              <p className="text-slate-500 text-xs font-medium mb-3 uppercase tracking-wider">
                LightGBM Binary Classifiers - per-condition accuracy
              </p>
              <div className="grid grid-cols-4 gap-3">
                {Object.entries(binaryMetrics).map(([disease, m]) => {
                  const info = RULE_LABELS[disease] || {}
                  const pct  = m.balanced_accuracy > 0 ? (m.balanced_accuracy * 100).toFixed(1) : null
                  return (
                    <div key={disease} className="bg-slate-800/60 rounded-xl p-3 text-center">
                      <p className="text-2xl font-bold" style={{ color: info.color || '#0ea5e9' }}>
                        {pct ? `${pct}%` : '-'}
                      </p>
                      <p className="text-slate-300 text-xs mt-0.5 font-medium leading-tight">{disease}</p>
                      <p className="text-slate-600 text-xs mt-0.5">
                        F1 {m.f1?.toFixed(2) || '-'} - AUC {m.auc?.toFixed(2) || '-'}
                      </p>
                    </div>
                  )
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* Risk Population Chart */}
      <div className="card mb-6">
        <h2 className="text-white font-semibold mb-4 flex items-center gap-2">
          <AlertCircle size={18} className="text-red-400" /> High-Risk Population by Condition
        </h2>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={riskData} margin={{ left: -10 }}>
            <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <Tooltip content={<CT />} />
            <Bar dataKey="value" radius={[6, 6, 0, 0]}>
              {riskData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* DPDP Compliance */}
        <div className="card border-emerald-500/20 bg-emerald-500/5">
          <div className="flex items-center gap-2 mb-4">
            <Shield size={18} className="text-emerald-400" />
            <h2 className="text-white font-semibold">DPDP Act 2023 Compliance</h2>
          </div>
          <div className="space-y-3">
            {[
              'All patient IDs anonymized (UUID-based)',
              'No PII stored in ML models',
              'SQLite local storage - offline-first architecture',
              'Role-based access control (CHW / Doctor / Admin)',
              'No data transfer to third-party servers',
              'Government-approved infrastructure compatible',
            ].map((item, i) => (
              <div key={i} className="flex items-center gap-2.5 text-sm text-slate-300">
                <span className="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center flex-shrink-0 text-xs">OK</span>
                {item}
              </div>
            ))}
          </div>
        </div>

        {/* Platform Capabilities */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <Target size={18} className="text-sky-400" />
            <h2 className="text-white font-semibold">Platform Capabilities</h2>
          </div>
          <div className="space-y-3">
            {[
              ['AI Diagnosis Pipeline', 'Binary LightGBM -> Multi-class fallback'],
              ['Best Model Accuracy',  metrics ? `${Math.max(...Object.values(metrics.binary_classifiers || {}).map(m => m.balanced_accuracy || 0)) * 100 | 0}% (Fever/Infection)` : '93% Fever - 89% Diabetes'],
              ['Offline Mode',         'SQLite local cache + background sync'],
              ['Mobile-first UI',      'React + Tailwind - works on tablets'],
              ['Telemedicine Ready',   '104 / 108 / eSanjeevani integration'],
              ['Facilities Mapped',    `${summary?.total_facilities?.toLocaleString() || '-'} AP PHCs & UPHCs`],
              ['PDF Reports',          'One-click clinical report download'],
              ['Languages',            'English - Telugu-ready'],
            ].map(([cap, val], i) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <span className="text-slate-400">{cap}</span>
                <span className="text-sky-300 font-medium text-xs bg-sky-500/10 px-2.5 py-1 rounded-lg">{val}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
