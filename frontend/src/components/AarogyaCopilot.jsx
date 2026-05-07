import { useEffect, useRef, useState } from 'react'
import { BarChart3, Bot, ChevronRight, MessageCircle, Send, Sparkles, Stethoscope, X } from 'lucide-react'
import { chatCopilot } from '../services/api'
import { useAuth } from '../context/AuthContext'

const CHW_STARTERS = [
  'Explain this result',
  'Find nearest free PHC',
  'Refer this patient to the best facility',
  'How much money can they save?',
  'Explain this to the family',
  'Queue teleconsult',
]

const OFFICER_STARTERS = [
  'How many total patients are screened?',
  'How many patients have fever?',
  'How many hypertension cases?',
  'How many diabetes risk cases?',
  'Which district needs a screening camp?',
  'How many pending referrals?',
]

function AnalyticsCard({ data }) {
  const items = [
    ['Patients', data.total_patients],
    ['Visits', data.total_visits],
    ['Fever', data.fever_cases],
    ['Hypertension', data.hypertension_cases],
    ['Diabetes', data.diabetes_cases],
    ['Pending referrals', data.pending_referrals],
  ]
  return (
    <div className="rounded-xl border border-purple-500/30 bg-purple-500/10 p-3 text-sm">
      <div className="flex items-center gap-2 mb-3">
        <BarChart3 size={16} className="text-purple-300" />
        <p className="text-white font-semibold">Population Snapshot</p>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {items.map(([label, value]) => (
          <div key={label} className="rounded-lg bg-slate-950/60 px-2 py-2">
            <p className="text-slate-500 text-xs">{label}</p>
            <p className="text-slate-100 font-semibold">{Number(value || 0).toLocaleString()}</p>
          </div>
        ))}
      </div>
      {data.district_summary?.length > 0 && (
        <div className="mt-3 space-y-1">
          {data.district_summary.slice(0, 3).map(d => (
            <p key={d.district} className="text-xs text-slate-300">
              {d.district}: {d.total_cases} visits
            </p>
          ))}
        </div>
      )}
    </div>
  )
}

function FacilityCard({ data }) {
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-950/60 p-3 text-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-white font-semibold truncate">{data.facility_name}</p>
          <p className="text-slate-500 text-xs truncate">{data.mandal}, {data.district}</p>
        </div>
        <span className="text-emerald-400 bg-emerald-500/10 px-2 py-1 rounded-lg text-xs">{data.type}</span>
      </div>
      <div className="grid grid-cols-3 gap-2 mt-3 text-xs">
        <span className="bg-slate-800 rounded-lg px-2 py-1 text-slate-300">{data.distance_km} km</span>
        <span className="bg-slate-800 rounded-lg px-2 py-1 text-slate-300">INR {data.estimated_travel_cost}</span>
        <span className="bg-emerald-500/10 rounded-lg px-2 py-1 text-emerald-400">Save {data.estimated_savings}</span>
      </div>
    </div>
  )
}

function ReferralCard({ data }) {
  return (
    <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-3 text-sm">
      <p className="text-white font-semibold">Referral created</p>
      <p className="text-slate-400 text-xs mt-1">{data.facility_name}</p>
      <p className="text-sky-300 text-xs mt-2">Status: {data.status}</p>
    </div>
  )
}

export default function AarogyaCopilot() {
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'I can help with patient referrals, PHC recommendations, cost savings, and officer-level population insights.' },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, open])

  const send = async (text = input, extraContext = {}) => {
    const content = text.trim()
    if (!content || loading) return
    setInput('')
    const userMessage = { role: 'user', content }
    setMessages(m => [...m, userMessage])
    setLoading(true)
    try {
      const context = { ...JSON.parse(localStorage.getItem('aarogya_copilot_context') || '{}'), ...extraContext }
      const res = await chatCopilot({ message: content, history: messages.slice(-8), context })
      setMessages(m => [...m, {
        role: 'assistant',
        content: res.data.answer,
        cards: res.data.cards || [],
        actions: res.data.actions || [],
        llm: res.data.llm,
      }])
    } catch (err) {
      setMessages(m => [...m, { role: 'assistant', content: err.response?.data?.detail || 'I could not complete that action. Please check login/backend and try again.' }])
    } finally {
      setLoading(false)
    }
  }

  const runAction = (action) => {
    if (action.action === 'ask') send(action.prompt)
    if (action.action === 'navigate') window.location.href = action.path
    if (action.action === 'create_referral') send('Refer this patient to the best facility')
    if (action.action === 'queue_teleconsult') send('Queue teleconsult', { referral_id: action.referral_id })
  }

  const starters = user?.role === 'CHW' ? CHW_STARTERS : OFFICER_STARTERS
  const subtitle = user?.role === 'CHW'
    ? 'Patient, PHC, referral and counseling assistant'
    : 'Population, referral and policy insights assistant'

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-5 right-5 z-40 h-14 w-14 rounded-2xl bg-sky-500 hover:bg-sky-600 shadow-xl shadow-sky-950/40 flex items-center justify-center text-white"
        title="Aarogya Copilot"
      >
        <Bot size={24} />
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40">
          <aside className="h-full w-full sm:w-[460px] bg-slate-950 border-l border-slate-800 flex flex-col shadow-2xl">
            <div className="p-4 border-b border-slate-800 flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-sky-500/20 text-sky-400 flex items-center justify-center">
                  <Sparkles size={20} />
                </div>
                <div>
                  <p className="text-white font-bold">Aarogya Copilot</p>
                  <p className="text-slate-500 text-xs">{subtitle}</p>
                </div>
              </div>
              <button onClick={() => setOpen(false)} className="w-9 h-9 rounded-xl bg-slate-900 hover:bg-slate-800 flex items-center justify-center text-slate-400">
                <X size={18} />
              </button>
            </div>

            <div className="p-4 border-b border-slate-800">
              <p className="text-slate-500 text-xs font-semibold uppercase tracking-wider mb-2">Suggested actions</p>
              <div className="flex flex-wrap gap-2">
                {starters.map(s => (
                  <button key={s} onClick={() => send(s)} className="text-xs bg-slate-900 hover:bg-slate-800 border border-slate-800 rounded-lg px-2.5 py-1.5 text-slate-300">
                    {s}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {messages.map((m, i) => (
                <div key={i} className={m.role === 'user' ? 'ml-10' : 'mr-6'}>
                  <div className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.role === 'user' ? 'bg-sky-500 text-white' : 'bg-slate-900 border border-slate-800 text-slate-200'
                  }`}>
                    {m.content}
                  </div>
                  {m.cards?.length > 0 && (
                    <div className="mt-2 space-y-2">
                      {m.cards.map((card, idx) => (
                        card.type === 'facility'
                          ? <FacilityCard key={idx} data={card.data} />
                          : card.type === 'analytics'
                            ? <AnalyticsCard key={idx} data={card.data} />
                            : <ReferralCard key={idx} data={card.data} />
                      ))}
                    </div>
                  )}
                  {m.actions?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {m.actions.map((a, idx) => (
                        <button key={idx} onClick={() => runAction(a)} className="text-xs bg-sky-500/10 hover:bg-sky-500/20 text-sky-300 border border-sky-500/30 rounded-lg px-2.5 py-1.5 flex items-center gap-1">
                          {a.label} <ChevronRight size={12} />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {loading && (
                <div className="mr-6 rounded-2xl px-4 py-3 text-sm bg-slate-900 border border-slate-800 text-slate-500">
                  Thinking and checking platform data...
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            <div className="p-4 border-t border-slate-800">
              <div className="flex items-center gap-2">
                <div className="flex-1 relative">
                  <MessageCircle size={15} className="absolute left-3 top-3 text-slate-500" />
                  <input
                    value={input}
                    onChange={e => setInput(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter') send() }}
                    className="input-field pl-9"
                    placeholder="Ask: find nearest free PHC..."
                  />
                </div>
                <button onClick={() => send()} disabled={loading} className="btn-primary px-4 py-3">
                  <Send size={16} />
                </button>
              </div>
              <p className="text-slate-600 text-xs mt-2 flex items-center gap-1">
                <Stethoscope size={11} /> Screening support only. No medicine prescriptions.
              </p>
            </div>
          </aside>
        </div>
      )}
    </>
  )
}
