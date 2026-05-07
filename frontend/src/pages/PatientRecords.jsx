import { useEffect, useState } from 'react'
import { ClipboardList, Download, Trash2, Search, RefreshCw, FileText, Building2 } from 'lucide-react'
import RiskBadge from '../components/RiskBadge'
import { listPatients, deletePatient, downloadReport } from '../services/api'
import { useAuth } from '../context/AuthContext'

function VitalChip({ label, value, unit, warn, danger }) {
  const v = parseFloat(value)
  const cls = !v ? 'text-slate-600' :
    (danger && v >= danger) || (danger && danger < 0 && v <= Math.abs(danger)) ? 'text-red-400' :
    (warn && v >= warn) ? 'text-amber-400' : 'text-slate-300'
  return (
    <span className={`text-xs ${cls}`}>
      <span className="text-slate-500">{label}: </span>
      {value ? `${value}${unit}` : '-'}
    </span>
  )
}

function RecordRow({ record, onDelete, onDownload }) {
  const [deleting, setDeleting] = useState(false)
  const [downloading, setDownloading] = useState(false)

  const handleDelete = async () => {
    if (!confirm('Delete this record?')) return
    setDeleting(true)
    try { await onDelete(record.id) } finally { setDeleting(false) }
  }

  const handleDownload = async () => {
    setDownloading(true)
    try { await onDownload(record.id, record.patient_id) } finally { setDownloading(false) }
  }

  return (
    <div className="card-sm hover:border-slate-700 transition-colors">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <p className="text-white font-semibold text-sm">{record.patient_id}</p>
            <RiskBadge level={record.risk_level || 'Low'} />
          </div>
          <p className="text-slate-500 text-xs">
            {record.visit_date ? new Date(record.visit_date).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '-'}
            {record.facility_name && <> - {record.facility_name}</>}
            {record.district && <> - {record.district}</>}
          </p>
        </div>
        <div className="flex gap-1.5">
          <button
            onClick={handleDownload}
            disabled={downloading}
            title="Download PDF Report"
            className="w-8 h-8 rounded-lg bg-slate-800 hover:bg-sky-500/20 hover:text-sky-400 flex items-center justify-center text-slate-400 transition-colors"
          >
            {downloading ? <RefreshCw size={13} className="animate-spin" /> : <Download size={13} />}
          </button>
          <button
            onClick={handleDelete}
            disabled={deleting}
            title="Delete record"
            className="w-8 h-8 rounded-lg bg-slate-800 hover:bg-red-500/20 hover:text-red-400 flex items-center justify-center text-slate-400 transition-colors"
          >
            {deleting ? <RefreshCw size={13} className="animate-spin" /> : <Trash2 size={13} />}
          </button>
        </div>
      </div>

      {/* Disease & confidence */}
      <div className="flex items-center gap-3 mb-3">
        <span className="text-sky-400 font-semibold text-sm">{record.predicted_disease || '-'}</span>
        {record.confidence && (
          <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
            <div className="h-full bg-sky-500 rounded-full" style={{ width: `${record.confidence * 100}%` }} />
          </div>
        )}
        {record.confidence && (
          <span className="text-slate-400 text-xs">{Math.round(record.confidence * 100)}%</span>
        )}
      </div>

      {/* Vitals row */}
      <div className="flex flex-wrap gap-x-4 gap-y-1 mb-3">
        <VitalChip label="Temp" value={record.temperature} unit=" deg F" warn={99.5} danger={101} />
        <VitalChip label="BP" value={record.systole && record.diastole ? `${record.systole}/${record.diastole}` : null} unit="" warn={130} />
        <VitalChip label="SpO2" value={record.spo2} unit="%" />
        <VitalChip label="RBS" value={record.rbs} unit="mg/dL" warn={140} danger={200} />
        <VitalChip label="BMI" value={record.bmi} unit="" />
        <VitalChip label="Age" value={record.age} unit="y" />
      </div>

      {/* Tests */}
      {record.recommended_tests?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {record.recommended_tests.map((t, i) => (
            <span key={i} className="text-xs bg-slate-800 text-slate-400 px-2 py-0.5 rounded-lg">
              {t.name}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

export default function PatientRecords() {
  const { user } = useAuth()
  const isCHW   = user?.role === 'CHW'
  const isAdmin = user?.role === 'ADMIN'

  const [records, setRecords] = useState([])
  const [total, setTotal]     = useState(0)
  const [loading, setLoading] = useState(true)
  const [search, setSearch]   = useState('')
  const [page, setPage]       = useState(0)
  const PAGE_SIZE = 20

  const load = async (p = 0) => {
    setLoading(true)
    try {
      const res = await listPatients(PAGE_SIZE, p * PAGE_SIZE)
      setRecords(res.data.records)
      setTotal(res.data.total)
      setPage(p)
    } catch {
      setRecords([])
      setTotal(0)
    }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const handleDelete = async (id) => {
    await deletePatient(id)
    load(page)
  }

  const handleDownload = async (id, patientId) => {
    try {
      const res = await downloadReport(id)
      const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `patient_${patientId}_${id.slice(0, 8)}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      // Keep the records view usable even if the browser blocks a file download.
    }
  }

  const filtered = records.filter(r => {
    // CHW only sees records from their own facility
    if (isCHW && user?.facility && r.facility_name &&
        !r.facility_name.toLowerCase().includes(user.facility.toLowerCase())) return false
    if (!search) return true
    return (
      r.patient_id?.toLowerCase().includes(search.toLowerCase()) ||
      r.predicted_disease?.toLowerCase().includes(search.toLowerCase()) ||
      r.district?.toLowerCase().includes(search.toLowerCase()) ||
      r.facility_name?.toLowerCase().includes(search.toLowerCase())
    )
  })

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <ClipboardList size={24} className="text-sky-400" /> Patient Records
        </h1>
        {isCHW ? (
          <p className="text-slate-400 mt-1 flex items-center gap-2">
            <Building2 size={14} className="text-sky-400" />
            Showing records from <span className="text-sky-400 font-medium">{user?.facility || 'your facility'}</span>
          </p>
        ) : isAdmin ? (
          <p className="text-slate-400 mt-1">All facilities - All districts - read-only view</p>
        ) : (
          <p className="text-slate-400 mt-1">All patient records - digital health records with offline-first sync</p>
        )}
      </div>

      {/* Stats bar */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        {[
          ['Total Records', total, 'text-white'],
          ['High Risk', records.filter(r => r.risk_level === 'High').length, 'text-red-400'],
          ['Medium Risk', records.filter(r => r.risk_level === 'Medium').length, 'text-amber-400'],
          ['Low Risk', records.filter(r => r.risk_level === 'Low').length, 'text-emerald-400'],
        ].map(([label, val, color]) => (
          <div key={label} className="card-sm text-center">
            <p className={`text-2xl font-bold ${color}`}>{val}</p>
            <p className="text-slate-500 text-xs mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Search + refresh */}
      <div className="flex gap-3 mb-5">
        <div className="relative flex-1">
          <Search size={14} className="absolute left-3 top-3 text-slate-500" />
          <input
            className="input-field pl-9"
            placeholder="Search by patient ID, disease, district..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <button onClick={() => load(0)} className="btn-secondary flex items-center gap-2">
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {/* Records */}
      {loading ? (
        <div className="flex items-center justify-center py-20 text-slate-500">
          <RefreshCw size={20} className="animate-spin mr-2" /> Loading records...
        </div>
      ) : filtered.length === 0 ? (
        <div className="card text-center py-16">
          <FileText size={32} className="text-slate-700 mx-auto mb-3" />
          <p className="text-slate-500 font-medium">No records found</p>
          <p className="text-slate-600 text-sm mt-1">Assess a patient first to see records here</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 mb-6">
            {filtered.map(r => (
              <RecordRow key={r.id} record={r} onDelete={handleDelete} onDownload={handleDownload} />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <button disabled={page === 0} onClick={() => load(page - 1)} className="btn-secondary px-4 py-2 text-sm disabled:opacity-40">&lt;-</button>
              <span className="text-slate-400 text-sm">Page {page + 1} of {totalPages}</span>
              <button disabled={page >= totalPages - 1} onClick={() => load(page + 1)} className="btn-secondary px-4 py-2 text-sm disabled:opacity-40">-&gt;</button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
