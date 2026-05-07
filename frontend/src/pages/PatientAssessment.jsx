import { useState } from 'react'
import {
  Stethoscope, Activity, ChevronRight, RotateCcw, AlertTriangle,
  CheckCircle, TestTube, Loader2, Zap, Phone, Video, Download, RefreshCw,
  MessageCircle, ExternalLink
} from 'lucide-react'
import RiskBadge from '../components/RiskBadge'
import { assessPatient, downloadReport, listPatients } from '../services/api'
import { useAuth } from '../context/AuthContext'

// ── Demo scenarios ─────────────────────────────────────────────────────────────
const DEMO_SCENARIOS = [
  {
    label: 'Hypertension',
    color: 'red',
    icon: 'HTN',
    data: { age: 58, gender: 'M', temperature: 98.4, pulse: 88, respiratory_rate: 18,
            systole: 165, diastole: 105, spo2: 97, rbs: 112, height: 170, weight: 82 },
  },
  {
    label: 'Diabetes',
    color: 'purple',
    icon: 'DM',
    data: { age: 49, gender: 'F', temperature: 98.2, pulse: 82, respiratory_rate: 17,
            systole: 128, diastole: 84, spo2: 98, rbs: 248, height: 155, weight: 68 },
  },
  {
    label: 'Fever',
    color: 'orange',
    icon: 'FEVER',
    data: { age: 24, gender: 'M', temperature: 102.1, pulse: 108, respiratory_rate: 22,
            systole: 118, diastole: 76, spo2: 96, rbs: 88, height: 175, weight: 65 },
  },
  {
    label: 'Respiratory',
    color: 'blue',
    icon: 'RESP',
    data: { age: 35, gender: 'F', temperature: 99.0, pulse: 102, respiratory_rate: 28,
            systole: 122, diastole: 80, spo2: 91, rbs: 95, height: 158, weight: 55 },
  },
  {
    label: 'Healthy',
    color: 'green',
    icon: 'OK',
    data: { age: 28, gender: 'M', temperature: 98.4, pulse: 72, respiratory_rate: 16,
            systole: 118, diastole: 76, spo2: 99, rbs: 92, height: 175, weight: 70 },
  },
]

const VITALS_FIELDS = [
  { key: 'temperature',      label: 'Temperature',        unit: ' deg F',    min: 95,  max: 110, step: 0.1, default: 98.6, warn: 99.5, danger: 101 },
  { key: 'pulse',            label: 'Pulse Rate',         unit: 'bpm',   min: 30,  max: 200, step: 1,   default: 75,   warn: 100 },
  { key: 'respiratory_rate', label: 'Respiratory Rate',   unit: '/min',  min: 8,   max: 60,  step: 1,   default: 16,   warn: 20 },
  { key: 'systole',          label: 'Systolic BP',        unit: 'mmHg',  min: 60,  max: 250, step: 1,   default: 120,  warn: 130, danger: 160 },
  { key: 'diastole',         label: 'Diastolic BP',       unit: 'mmHg',  min: 30,  max: 150, step: 1,   default: 80,   warn: 85,  danger: 100 },
  { key: 'spo2',             label: 'SpO2',               unit: '%',     min: 70,  max: 100, step: 1,   default: 98 },
  { key: 'rbs',              label: 'Random Blood Sugar', unit: 'mg/dL', min: 40,  max: 600, step: 1,   default: 100,  warn: 140, danger: 200 },
  { key: 'height',           label: 'Height',             unit: 'cm',    min: 80,  max: 220, step: 0.5, default: 160 },
  { key: 'weight',           label: 'Weight',             unit: 'kg',    min: 10,  max: 200, step: 0.5, default: 60 },
]

const defaultForm = {
  age: 35, gender: 'M', district: '', mandal: '', type: 'PHC',
  ...Object.fromEntries(VITALS_FIELDS.map(f => [f.key, f.default])),
}

function anonymousPatientId() {
  const suffix = crypto?.randomUUID?.().slice(0, 8) || Date.now().toString(36)
  return `ANON-${suffix.toUpperCase()}`
}

function VitalInput({ field, value, onChange }) {
  const v = parseFloat(value)
  const status = !v ? 'normal'
    : (field.danger && v >= field.danger) ? 'danger'
    : (field.warn && v >= field.warn) ? 'warn'
    : 'normal'
  const border = {
    normal: 'border-slate-700 focus:border-sky-500 focus:ring-sky-500',
    warn:   'border-amber-500/70 focus:border-amber-400 focus:ring-amber-400',
    danger: 'border-red-500/70 focus:border-red-400 focus:ring-red-400',
  }[status]

  return (
    <div>
      <label className="label flex justify-between">
        {field.label}
        <span className="text-slate-600 text-xs font-normal">{field.unit}</span>
      </label>
      <div className="relative">
        <input
          type="number" min={field.min} max={field.max} step={field.step}
          value={value} onChange={e => onChange(field.key, e.target.value)}
          className={`bg-slate-800 border text-slate-100 rounded-xl px-4 py-2.5 w-full focus:outline-none focus:ring-1 transition-colors ${border}`}
        />
        {status !== 'normal' && (
          <AlertTriangle size={13} className={`absolute right-3 top-3 ${status === 'danger' ? 'text-red-400' : 'text-amber-400'}`} />
        )}
      </div>
    </div>
  )
}

function TelemedicinePanel({ result, recordId }) {
  const [showOptions, setShowOptions] = useState(false)
  const disease = result?.predicted_disease || 'Assessment pending'
  const riskLevel = result?.risk_level || 'Low'
  if (riskLevel === 'Low') return null

  const tests = result?.recommended_tests?.map(t => t.name).join(', ') || 'Clinical review'
  const whatsappMessage = [
    'AarogyaAI referral summary',
    `Record: ${recordId || 'pending'}`,
    `Risk: ${riskLevel}`,
    `AI assessment: ${disease}`,
    `Recommended tests: ${tests}`,
    'Please review for telemedicine consultation.',
  ].join('\n')
  const whatsappUrl = `https://wa.me/?text=${encodeURIComponent(whatsappMessage)}`

  return (
    <div className="mt-4 border border-sky-500/30 bg-sky-500/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Video size={16} className="text-sky-400" />
          <p className="text-sky-300 font-semibold text-sm">Telemedicine Referral</p>
          <span className="text-xs bg-red-500/20 text-red-400 border border-red-500/30 px-2 py-0.5 rounded-full">
            {riskLevel} Risk - Refer Now
          </span>
        </div>
        <button onClick={() => setShowOptions(!showOptions)} className="text-xs text-sky-400 hover:text-sky-300">
          {showOptions ? 'Hide' : 'Show options'}
        </button>
      </div>

      {showOptions && (
        <div className="grid grid-cols-2 gap-2">
          <a href="tel:104" className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 rounded-xl px-3 py-2.5 transition-colors text-sm text-slate-200">
            <Phone size={14} className="text-emerald-400" />
            <div>
              <p className="font-medium">Call 104</p>
              <p className="text-slate-500 text-xs">AP Health Helpline (Free)</p>
            </div>
          </a>
          <a href="tel:108" className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 rounded-xl px-3 py-2.5 transition-colors text-sm text-slate-200">
            <Phone size={14} className="text-red-400" />
            <div>
              <p className="font-medium">Call 108</p>
              <p className="text-slate-500 text-xs">Emergency Ambulance</p>
            </div>
          </a>
          <a href="https://esanjeevani.mohfw.gov.in/" target="_blank" rel="noreferrer" className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 rounded-xl px-3 py-2.5 transition-colors text-sm text-slate-200">
            <Video size={14} className="text-sky-400" />
            <div className="text-left">
              <p className="font-medium flex items-center gap-1">eSanjeevani OPD <ExternalLink size={11} /></p>
              <p className="text-slate-500 text-xs">Govt teleconsult portal</p>
            </div>
          </a>
          <a href={whatsappUrl} target="_blank" rel="noreferrer" className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 rounded-xl px-3 py-2.5 transition-colors text-sm text-slate-200">
            <MessageCircle size={14} className="text-green-400" />
            <div className="text-left">
              <p className="font-medium">WhatsApp Doctor</p>
              <p className="text-slate-500 text-xs">Share referral summary</p>
            </div>
          </a>
        </div>
      )}
    </div>
  )
}

function ResultPanel({ result, recordId }) {
  const [downloading, setDownloading] = useState(false)
  const bg = {
    High:   'border-red-500/40 bg-red-500/5',
    Medium: 'border-amber-500/40 bg-amber-500/5',
    Low:    'border-emerald-500/40 bg-emerald-500/5',
  }[result.risk_level] || 'border-slate-700'

  const probs = Object.entries(result.all_probabilities || {}).sort((a, b) => {
    if (a[0] === result.predicted_disease) return -1
    if (b[0] === result.predicted_disease) return 1
    return b[1] - a[1]
  })

  const handleDownload = async () => {
    if (!recordId) return
    setDownloading(true)
    try {
      const res = await downloadReport(recordId)
      const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url; a.download = `report_${recordId?.slice(0, 8)}.pdf`; a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      console.error('PDF download failed', err)
    }
    finally { setDownloading(false) }
  }

  return (
    <div className={`rounded-2xl border p-6 ${bg}`}>
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div>
          <p className="text-slate-400 text-xs mb-1 uppercase tracking-wider">AI Diagnosis</p>
          <h3 className="text-xl font-bold text-white">{result.predicted_disease}</h3>
          <p className="text-slate-400 text-sm mt-1">
            Confidence: <span className="text-white font-semibold">{(result.confidence * 100).toFixed(1)}%</span>
            <span className="ml-2 text-slate-600 text-xs">via {result.source}</span>
          </p>
        </div>
        <RiskBadge level={result.risk_level} />
      </div>

      {/* Probability bars */}
      <div className="mb-4">
        <p className="text-slate-500 text-xs font-medium mb-2 uppercase tracking-wider">Condition Risk Scores</p>
        <div className="space-y-1.5">
          {probs.map(([cls, prob]) => {
            const isDiagnosed = cls === result.predicted_disease
            return (
              <div key={cls} className="flex items-center gap-2">
                <span className={`text-xs w-40 truncate ${isDiagnosed ? 'text-white font-semibold' : 'text-slate-400'}`}>
                  {cls}{isDiagnosed ? ' OK' : ''}
                </span>
                <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                  <div className={`h-full rounded-full ${isDiagnosed ? 'bg-sky-400' : 'bg-slate-600'}`}
                    style={{ width: `${(prob * 100).toFixed(1)}%` }} />
                </div>
                <span className={`text-xs w-10 text-right ${isDiagnosed ? 'text-sky-300 font-medium' : 'text-slate-500'}`}>
                  {(prob * 100).toFixed(1)}%
                </span>
              </div>
            )
          })}
        </div>
      </div>

      {/* Clinical Flags */}
      <div className="mb-4">
        <p className="text-slate-500 text-xs font-medium mb-2 uppercase tracking-wider">Clinical Flags</p>
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(result.flags || {}).map(([flag, active]) => active && (
            <span key={flag} className="px-2 py-0.5 rounded-lg text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/30">
              ! {flag.replace(/_/g, ' ')}
            </span>
          ))}
          {!Object.values(result.flags || {}).some(Boolean) && (
            <span className="text-slate-500 text-sm flex items-center gap-1.5">
              <CheckCircle size={13} className="text-emerald-400" /> No critical flags
            </span>
          )}
        </div>
      </div>

      {/* Tests */}
      {result.recommended_tests?.length > 0 && (
        <div className="mb-4">
          <p className="text-slate-500 text-xs font-medium mb-2 uppercase tracking-wider">Recommended Tests</p>
          <div className="space-y-1.5">
            {result.recommended_tests.map((t, i) => (
              <div key={i} className="flex items-center gap-2 bg-slate-800/60 rounded-xl px-3 py-2">
                <TestTube size={14} className="text-sky-400 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-slate-200 text-sm">{t.name}</p>
                  {Number.isFinite(t.estimated_savings) && (
                    <p className="text-slate-500 text-xs">Private est. INR {t.private_cost} - saves INR {t.estimated_savings}</p>
                  )}
                </div>
                <span className="text-emerald-400 text-xs font-semibold bg-emerald-500/10 px-2 py-0.5 rounded-lg">{t.cost}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Actions row */}
      <div className="flex gap-2">
        {recordId && (
          <button onClick={handleDownload} disabled={downloading}
            className="btn-secondary flex-1 flex items-center justify-center gap-2 py-2 text-sm">
            {downloading ? <RefreshCw size={14} className="animate-spin" /> : <Download size={14} />}
            Download PDF
          </button>
        )}
      </div>

      {/* Telemedicine */}
      <TelemedicinePanel result={result} recordId={recordId} />
    </div>
  )
}

export default function PatientAssessment() {
  const { user } = useAuth()
  const [form, setForm] = useState(defaultForm)
  const [result, setResult] = useState(null)
  const [recordId, setRecordId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const update = (key, val) => setForm(f => ({ ...f, [key]: val }))

  const loadScenario = (scenario) => {
    setForm({ ...defaultForm, ...scenario.data, district: user?.facility || '', type: 'PHC' })
    setResult(null); setError(null); setRecordId(null)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true); setError(null); setResult(null); setRecordId(null)
    try {
      const payload = { ...form }
      payload.age = parseFloat(payload.age)
      VITALS_FIELDS.forEach(f => { payload[f.key] = parseFloat(payload[f.key]) })
      payload.patient_id = anonymousPatientId()
      payload.facility_name = user?.facility || ''
      const res = await assessPatient(payload)
      setResult(res.data)
      localStorage.setItem('aarogya_copilot_context', JSON.stringify({
        record_id: res.data.record_id,
        patient: { ...payload, ...res.data },
      }))
      // Backend now returns record_id directly - use it, fall back to latest record
      if (res.data.record_id) {
        setRecordId(res.data.record_id)
      } else {
        const prRes = await listPatients(1, 0)
        if (prRes.data.records[0]) setRecordId(prRes.data.records[0].id)
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Assessment failed. Please try again.')
    } finally { setLoading(false) }
  }

  const handleReset = () => { setForm(defaultForm); setResult(null); setError(null); setRecordId(null) }

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-5">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Stethoscope size={24} className="text-sky-400" /> Patient Assessment
        </h1>
        <p className="text-slate-400 mt-1">Enter vitals for AI-powered disease risk detection and referral guidance</p>
      </div>

      {/* Demo Scenarios */}
      <div className="mb-5">
        <p className="text-slate-500 text-xs font-medium mb-2 uppercase tracking-wider flex items-center gap-1.5">
          <Zap size={11} className="text-sky-400" /> Quick Demo Scenarios
        </p>
        <div className="flex gap-2 flex-wrap">
          {DEMO_SCENARIOS.map(s => (
            <button
              key={s.label}
              onClick={() => loadScenario(s)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 border border-slate-700 hover:border-slate-600 text-slate-300 transition-all"
            >
              <span>{s.icon}</span> {s.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Demographics */}
          <div className="card">
            <h2 className="text-white font-semibold mb-4 flex items-center gap-2">
              <span className="w-5 h-5 rounded-md bg-sky-500/20 text-sky-400 text-xs flex items-center justify-center font-bold">1</span>
              Demographics
            </h2>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Age (years)</label>
                <input type="number" min={0} max={120} value={form.age}
                  onChange={e => update('age', e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="label">Gender</label>
                <select value={form.gender} onChange={e => update('gender', e.target.value)} className="input-field">
                  <option value="M">Male</option>
                  <option value="F">Female</option>
                </select>
              </div>
              <div>
                <label className="label">District</label>
                <input type="text" value={form.district} onChange={e => update('district', e.target.value)}
                  placeholder="e.g. KRISHNA" className="input-field" />
              </div>
              <div>
                <label className="label">Facility Type</label>
                <select value={form.type} onChange={e => update('type', e.target.value)} className="input-field">
                  <option value="PHC">PHC</option>
                  <option value="UPHC">UPHC</option>
                </select>
              </div>
            </div>
          </div>

          {/* Vitals */}
          <div className="card">
            <h2 className="text-white font-semibold mb-4 flex items-center gap-2">
              <span className="w-5 h-5 rounded-md bg-sky-500/20 text-sky-400 text-xs flex items-center justify-center font-bold">2</span>
              Vital Signs
              <span className="text-slate-600 text-xs font-normal ml-1">- <span className="text-amber-400">!</span> = abnormal</span>
            </h2>
            <div className="grid grid-cols-2 gap-3">
              {VITALS_FIELDS.map(f => (
                <VitalInput key={f.key} field={f} value={form[f.key]} onChange={update} />
              ))}
            </div>
          </div>

          <div className="flex gap-3">
            <button type="submit" disabled={loading} className="btn-primary flex-1 flex items-center justify-center gap-2">
              {loading
                ? <><Loader2 size={16} className="animate-spin" /> Analyzing...</>
                : <><Activity size={16} /> Run AI Assessment <ChevronRight size={16} /></>}
            </button>
            <button type="button" onClick={handleReset} className="btn-secondary flex items-center gap-2">
              <RotateCcw size={14} /> Reset
            </button>
          </div>

          {error && (
            <div className="bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3 text-red-400 text-sm">{error}</div>
          )}
        </form>

        {/* Result */}
        <div>
          {result
            ? <ResultPanel result={result} recordId={recordId} />
            : (
              <div className="card h-full flex flex-col items-center justify-center text-center py-20">
                <div className="w-14 h-14 rounded-2xl bg-slate-800 flex items-center justify-center mb-4">
                  <Activity size={26} className="text-slate-700" />
                </div>
                <p className="text-slate-500 font-medium">Results will appear here</p>
                <p className="text-slate-600 text-sm mt-1">Use a demo scenario or fill in vitals</p>
              </div>
            )}
        </div>
      </div>
    </div>
  )
}
