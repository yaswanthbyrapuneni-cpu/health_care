import { useCallback, useEffect, useState } from 'react'
import { CheckCircle, Cloud, Database, RefreshCw, Tablet, UploadCloud, WifiOff } from 'lucide-react'
import { getPendingSync, syncBatch } from '../services/api'
import { listQueuedEvents, queueEvent, removeQueuedEvents } from '../offlineQueue'

function makeEvent() {
  return {
    client_event_id: crypto?.randomUUID?.() || `evt-${Date.now()}`,
    entity_type: 'field-assessment-draft',
    entity_id: `draft-${Date.now()}`,
    payload: {
      patient_id: `ANON-${Date.now().toString(36).toUpperCase()}`,
      captured_offline: true,
      vitals: { temperature: 99.1, systole: 136, diastole: 88, spo2: 96, rbs: 142 },
    },
  }
}

export default function OfflineSync() {
  const [queue, setQueue] = useState(() => {
    try { return JSON.parse(localStorage.getItem('aarogya_sync_queue') || '[]') } catch { return [] }
  })
  const [serverEvents, setServerEvents] = useState([])
  const [lastResult, setLastResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const persist = useCallback((items) => {
    localStorage.setItem('aarogya_sync_queue', JSON.stringify(items))
    setQueue(items)
  }, [])

  const loadIndexedDbQueue = useCallback(async () => {
    if (!('indexedDB' in window)) return
    const items = await listQueuedEvents()
    if (items.length) persist(items)
  }, [persist])

  const refresh = async () => {
    const res = await getPendingSync()
    setServerEvents(res.data)
  }

  useEffect(() => { refresh().catch(() => {}); loadIndexedDbQueue().catch(() => {}) }, [loadIndexedDbQueue])

  const addDraft = async () => {
    const event = makeEvent()
    if ('indexedDB' in window) await queueEvent(event)
    persist([event, ...queue])
  }

  const sync = async () => {
    if (!queue.length) return
    setLoading(true)
    try {
      const res = await syncBatch({ device_id: 'CHW-TABLET-001', events: queue })
      setLastResult(res.data)
      const conflicts = new Set(res.data.conflicts.map(c => c.client_event_id))
      const acceptedIds = res.data.accepted.map(a => a.client_event_id)
      if ('indexedDB' in window) await removeQueuedEvents(acceptedIds)
      persist(queue.filter(q => conflicts.has(q.client_event_id)))
      await refresh()
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-white flex items-center gap-2">
          <WifiOff size={24} className="text-sky-400" /> Offline Sync
        </h1>
        <p className="text-slate-400 mt-1 text-sm sm:text-base">
          This simulates how a village health worker can save screenings without internet and upload them later.
        </p>
      </div>

      <section className="card mb-6">
        <h2 className="text-white font-semibold mb-4">How This Page Works</h2>
        <div className="grid md:grid-cols-3 gap-3">
          {[
            [Tablet, '1. Work offline', 'A CHW records a patient visit on the tablet when there is no network.'],
            [Database, '2. Save locally', 'The draft is stored in browser IndexedDB and mirrored in local storage for visibility.'],
            [Cloud, '3. Sync later', 'When internet returns, the app sends queued drafts to the backend and removes accepted items.'],
          ].map(([Icon, title, desc]) => (
            <div key={title} className="rounded-xl border border-slate-800 bg-slate-950/40 p-4">
              <Icon size={18} className="text-sky-400 mb-3" />
              <p className="text-white text-sm font-semibold">{title}</p>
              <p className="text-slate-500 text-xs mt-1 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="grid xl:grid-cols-[380px_minmax(0,1fr)_420px] gap-6">
        <section className="card">
          <h2 className="text-white font-semibold mb-4">Local Queue</h2>
          <p className="text-5xl font-bold text-sky-400 mb-2">{queue.length}</p>
          <p className="text-slate-500 text-sm mb-5">draft events waiting on this tablet</p>
          <div className="flex flex-wrap gap-2">
            <button onClick={addDraft} className="btn-secondary flex items-center gap-2 text-sm">
              <Database size={14} /> Add draft
            </button>
            <button onClick={sync} disabled={!queue.length || loading} className="btn-primary flex items-center gap-2 text-sm">
              <UploadCloud size={14} /> {loading ? 'Syncing...' : 'Sync'}
            </button>
          </div>
          {!queue.length && (
            <p className="text-slate-600 text-xs mt-4">Click Add draft to create a sample offline patient visit.</p>
          )}
        </section>

        <section className="card">
          <h2 className="text-white font-semibold mb-4">Queued Draft Preview</h2>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {queue.map(q => (
              <div key={q.client_event_id} className="rounded-xl border border-slate-800 bg-slate-950/40 px-3 py-3 text-xs">
                <div className="flex items-center justify-between gap-3">
                  <p className="text-slate-200 font-medium">{q.payload.patient_id}</p>
                  <span className="text-amber-300 bg-amber-500/10 rounded-lg px-2 py-1">waiting</span>
                </div>
                <p className="text-slate-500 mt-1">BP {q.payload.vitals.systole}/{q.payload.vitals.diastole} - SpO2 {q.payload.vitals.spo2}% - RBS {q.payload.vitals.rbs}</p>
              </div>
            ))}
            {queue.length === 0 && <p className="text-slate-600 text-sm">No local drafts are waiting.</p>}
          </div>
        </section>

        <section className="card">
          <div className="flex items-center justify-between gap-3 mb-4">
            <h2 className="text-white font-semibold">Server Sync Log</h2>
            <button onClick={refresh} className="btn-secondary px-3 py-2" title="Refresh server log">
              <RefreshCw size={14} />
            </button>
          </div>

          {lastResult && (
            <div className="mb-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-sm">
              <p className="text-emerald-400 flex items-center gap-2"><CheckCircle size={16} /> Accepted {lastResult.accepted.length}</p>
              <p className="text-amber-400 mt-1">Conflicts {lastResult.conflicts.length}</p>
            </div>
          )}

          <div className="space-y-2 max-h-72 overflow-y-auto">
            {serverEvents.map(e => (
              <div key={e.id} className="bg-slate-800 rounded-xl px-3 py-2 text-xs">
                <p className="text-slate-200">{e.entity_type}</p>
                <p className="text-slate-500">{e.status} / {e.created_at}</p>
              </div>
            ))}
            {serverEvents.length === 0 && <p className="text-slate-600 text-sm">No synced server events yet.</p>}
          </div>
        </section>
      </div>
    </div>
  )
}
