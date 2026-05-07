import { useEffect, useState } from 'react'
import { CalendarClock, CheckCircle, RefreshCw, Send, Video } from 'lucide-react'
import { createReferral, listPatients, listReferrals, recommendFacilities, syncTelemedicine, updateReferralStatus } from '../services/api'
import RiskBadge from '../components/RiskBadge'

export default function ReferralCenter() {
  const [records, setRecords] = useState([])
  const [referrals, setReferrals] = useState([])
  const [selected, setSelected] = useState(null)
  const [facilities, setFacilities] = useState([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    const [patients, refs] = await Promise.all([listPatients(20, 0), listReferrals()])
    setRecords(patients.data.records)
    setReferrals(refs.data)
  }

  useEffect(() => { load().catch(() => {}) }, [])

  const chooseRecord = async (record) => {
    setSelected(record)
    const service = record.recommended_tests?.[0]?.code || ''
    const res = await recommendFacilities({ district: record.district, mandal: record.mandal, service, limit: 5 })
    setFacilities(res.data)
  }

  const refer = async (facility) => {
    if (!selected) return
    setLoading(true)
    try {
      await createReferral({
        patient_record_id: selected.id,
        patient_id: selected.patient_id,
        risk_level: selected.risk_level,
        condition: selected.predicted_disease,
        facility_name: facility.facility_name,
        facility_type: facility.type,
        service_needed: selected.recommended_tests?.[0]?.name || 'Clinical review',
        telemedicine_channel: 'eSanjeevani',
        notes: facility.referral_reason,
      })
      await load()
    } finally {
      setLoading(false)
    }
  }

  const markDone = async (id) => {
    await updateReferralStatus(id, 'completed')
    await load()
  }

  const queueTeleconsult = async (id) => {
    await syncTelemedicine(id)
    await load()
  }

  return (
    <div className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-white flex items-center gap-2">
          <Video size={24} className="text-sky-400" /> Referral and Telemedicine Center
        </h1>
        <p className="text-slate-400 mt-1 text-sm sm:text-base">
          Select a screened patient, choose the best low-cost facility, then track the referral queue.
        </p>
      </div>

      <div className="grid xl:grid-cols-[minmax(0,1fr)_420px] gap-6">
        <div className="space-y-6 min-w-0">
          <section className="card">
            <div className="flex items-center justify-between gap-3 mb-4">
              <div>
                <p className="text-sky-400 text-xs font-semibold uppercase tracking-wider">Step 1</p>
                <h2 className="text-white font-semibold">Choose a Recent Screening</h2>
              </div>
              <span className="text-slate-500 text-xs">{records.length} records</span>
            </div>

            <div className="grid sm:grid-cols-2 2xl:grid-cols-3 gap-3">
              {records.slice(0, 9).map(r => (
                <button
                  key={r.id}
                  onClick={() => chooseRecord(r)}
                  className={`text-left rounded-xl border p-4 transition-colors ${
                    selected?.id === r.id
                      ? 'border-sky-500/60 bg-sky-500/10'
                      : 'border-slate-800 bg-slate-950/40 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-white text-sm font-semibold truncate">{r.patient_id}</p>
                    <RiskBadge level={r.risk_level || 'Low'} />
                  </div>
                  <p className="text-sky-400 text-xs mt-2 truncate">{r.predicted_disease}</p>
                  <p className="text-slate-500 text-xs mt-1 truncate">{r.district || 'Unknown district'} / {r.facility_name || 'PHC'}</p>
                </button>
              ))}
            </div>
          </section>

          <section className="card">
            <div className="mb-4">
              <p className="text-sky-400 text-xs font-semibold uppercase tracking-wider">Step 2</p>
              <h2 className="text-white font-semibold">Recommended Facilities</h2>
              <p className="text-slate-500 text-sm mt-1">
                Facilities are ranked by service match, expected cost saving, travel estimate, and distance.
              </p>
            </div>

            {!selected && (
              <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
                <p className="text-slate-400 font-medium">Select a screening above to calculate referral options.</p>
              </div>
            )}

            {selected && (
              <div className="mb-4 rounded-xl border border-slate-800 bg-slate-950/40 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-white font-semibold">{selected.patient_id}</p>
                    <p className="text-slate-400 text-sm">{selected.predicted_disease} - {selected.recommended_tests?.[0]?.name || 'Clinical review'}</p>
                  </div>
                  <RiskBadge level={selected.risk_level || 'Low'} />
                </div>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-3">
              {facilities.map(f => (
                <div key={`${f.facility_name}-${f.pincode}`} className="rounded-xl border border-slate-800 bg-slate-950/40 p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-white text-sm font-semibold truncate">{f.facility_name}</p>
                      <p className="text-slate-500 text-xs truncate">{f.mandal}, {f.district}</p>
                      <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                        <span className="rounded-lg bg-slate-800 px-2 py-1 text-slate-300">{f.distance_km} km</span>
                        <span className="rounded-lg bg-slate-800 px-2 py-1 text-slate-300">INR {f.estimated_travel_cost}</span>
                        <span className="rounded-lg bg-emerald-500/10 px-2 py-1 text-emerald-400">Save {f.estimated_savings}</span>
                      </div>
                    </div>
                    <button onClick={() => refer(f)} disabled={loading} className="btn-primary px-3 py-2 text-xs flex items-center gap-1 shrink-0">
                      <Send size={12} /> Refer
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>

        <aside className="card h-fit xl:sticky xl:top-6">
          <div className="flex items-center justify-between gap-3 mb-4">
            <div>
              <p className="text-sky-400 text-xs font-semibold uppercase tracking-wider">Step 3</p>
              <h2 className="text-white font-semibold">Referral Queue</h2>
            </div>
            <button onClick={load} className="btn-secondary px-3 py-2" title="Refresh queue">
              <RefreshCw size={14} />
            </button>
          </div>

          <div className="space-y-3">
            {referrals.map(r => (
              <div key={r.id} className="rounded-xl border border-slate-800 bg-slate-950/40 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-white text-sm font-semibold truncate">{r.condition}</p>
                    <p className="text-slate-500 text-xs truncate">{r.patient_id} to {r.facility_name}</p>
                  </div>
                  <span className="text-xs text-sky-300 bg-sky-500/10 px-2 py-1 rounded-lg shrink-0">
                    {r.status === 'teleconsult_queued' ? 'teleconsult queued' : r.status}
                  </span>
                </div>
                <p className="text-slate-400 text-xs mt-3 flex items-center gap-1">
                  <CalendarClock size={12} /> {r.appointment_time ? new Date(r.appointment_time).toLocaleString('en-IN') : 'Pending'}
                </p>
                {r.status !== 'completed' && (
                  <div className="flex flex-wrap gap-2 mt-3">
                    <button onClick={() => queueTeleconsult(r.id)} className="btn-primary px-3 py-2 text-xs flex items-center gap-1">
                      <Video size={12} /> Queue Teleconsult
                    </button>
                    <button onClick={() => markDone(r.id)} className="btn-secondary px-3 py-2 text-xs flex items-center gap-1">
                      <CheckCircle size={12} /> Complete
                    </button>
                  </div>
                )}
              </div>
            ))}
            {referrals.length === 0 && (
              <div className="rounded-xl border border-dashed border-slate-700 p-6 text-center">
                <p className="text-slate-500 text-sm">No referrals yet.</p>
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  )
}
