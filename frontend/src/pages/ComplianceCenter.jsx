import { useCallback, useEffect, useState } from 'react'
import { FileCheck, KeyRound, ScrollText, Shield, UserCheck } from 'lucide-react'
import {
  createConsent,
  deletePatientData,
  exportPatientData,
  getAuditLogs,
  getDpdpStatus,
  listPatients,
  exportHealthRecord,
  purgeExpiredRecords,
  syncAbdm,
} from '../services/api'
import { useAuth } from '../context/AuthContext'

export default function ComplianceCenter() {
  const { user } = useAuth()
  const [status, setStatus] = useState(null)
  const [records, setRecords] = useState([])
  const [audit, setAudit] = useState([])
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    const [dpdp, patients] = await Promise.all([getDpdpStatus(), listPatients(20, 0)])
    setStatus(dpdp.data)
    setRecords(patients.data.records)
    if (user?.role === 'ADMIN') {
      const logs = await getAuditLogs(30)
      setAudit(logs.data)
    }
  }, [user?.role])

  useEffect(() => { load().catch(() => {}) }, [load])

  const consent = async (record) => {
    await createConsent({
      patient_id: record.patient_id,
      purpose: 'AI screening, referral, and digital health record sync',
      granted_by: user?.name || 'field-worker',
      days_valid: 180,
    })
    setMessage(`Consent recorded for ${record.patient_id}`)
  }

  const exportRecord = async (record) => {
    await exportHealthRecord(record.id)
    setMessage(`FHIR-like health record prepared for ${record.patient_id}`)
  }

  const abdm = async (record) => {
    const res = await syncAbdm(record.id)
    setMessage(res.data.message || `ABDM sync status: ${res.data.status}`)
  }

  const exportAll = async (record) => {
    const res = await exportPatientData(record.patient_id)
    setMessage(`Encrypted export prepared (${res.data.encrypted_payload.length} chars)`)
  }

  const deleteAll = async (record) => {
    if (!confirm(`Delete all retained data for ${record.patient_id}?`)) return
    const res = await deletePatientData(record.patient_id)
    setMessage(`Deleted ${res.data.deleted_rows} rows for ${record.patient_id}`)
    await load()
  }

  const purge = async () => {
    const res = await purgeExpiredRecords(365)
    setMessage(`Retention purge completed: ${res.data.deleted_records} records`)
    await load()
  }

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Shield size={24} className="text-sky-400" /> Compliance and Health Records
        </h1>
        <p className="text-slate-400 mt-1">Consent, audit trail, role controls, and digital health record export.</p>
      </div>

      {message && <div className="mb-5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-emerald-300 text-sm">{message}</div>}

      <div className="grid grid-cols-2 gap-6 mb-6">
        <div className="card">
          <h2 className="text-white font-semibold mb-4 flex items-center gap-2"><KeyRound size={17} className="text-sky-400" /> DPDP Controls</h2>
          <div className="space-y-3">
            {status?.controls?.map(c => (
              <div key={c.name} className="flex items-center justify-between text-sm border-b border-slate-800/60 pb-2">
                <span className="text-slate-300">{c.name}</span>
                <span className={`text-xs px-2 py-1 rounded-lg ${c.state === 'active' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'}`}>{c.state}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <h2 className="text-white font-semibold mb-4 flex items-center gap-2"><UserCheck size={17} className="text-sky-400" /> Patient Consent and Exports</h2>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {records.map(r => (
              <div key={r.id} className="bg-slate-800 rounded-xl px-3 py-3 flex items-center justify-between gap-3">
                <div>
                  <p className="text-white text-sm font-semibold">{r.patient_id}</p>
                  <p className="text-slate-500 text-xs">{r.predicted_disease} / {r.risk_level}</p>
                </div>
                <div className="flex flex-wrap gap-2 justify-end">
                  <button onClick={() => consent(r)} className="btn-secondary px-3 py-2 text-xs flex items-center gap-1"><FileCheck size={12} /> Consent</button>
                  <button onClick={() => exportRecord(r)} className="btn-primary px-3 py-2 text-xs flex items-center gap-1"><ScrollText size={12} /> Export</button>
                  <button onClick={() => abdm(r)} className="btn-secondary px-3 py-2 text-xs">ABDM</button>
                  <button onClick={() => exportAll(r)} className="btn-secondary px-3 py-2 text-xs">Data</button>
                  {user?.role === 'ADMIN' && <button onClick={() => deleteAll(r)} className="btn-secondary px-3 py-2 text-xs text-red-300">Delete</button>}
                </div>
              </div>
            ))}
            {records.length === 0 && <p className="text-slate-600 text-sm">No patient records available yet.</p>}
          </div>
        </div>
      </div>

      {user?.role === 'ADMIN' && (
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-white font-semibold">Audit Trail</h2>
            <button onClick={purge} className="btn-secondary px-3 py-2 text-xs">Run retention purge</button>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {audit.map(a => (
              <div key={a.id} className="grid grid-cols-4 gap-3 bg-slate-800 rounded-xl px-3 py-2 text-xs">
                <span className="text-sky-300">{a.action}</span>
                <span className="text-slate-400">{a.actor_role || 'system'}</span>
                <span className="text-slate-500">{a.resource_type || '-'}</span>
                <span className="text-slate-500">{a.created_at}</span>
              </div>
            ))}
            {audit.length === 0 && <p className="text-slate-600 text-sm">No audit logs visible for this role.</p>}
          </div>
        </div>
      )}
    </div>
  )
}
