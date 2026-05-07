import { useEffect, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  LineChart, Line, Legend, RadarChart, Radar, PolarGrid, PolarAngleAxis
} from 'recharts'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { getDiseaseByDistrict, getAgeGenderDist, getDiseaseTrend, getVitalsStats, getTopComplaints } from '../services/api'

// AP district approximate centroids
const AP_DISTRICTS = {
  'EAST GODAVARI':                 { lat: 17.00, lng: 82.00 },
  'KRISHNA':                       { lat: 16.50, lng: 80.80 },
  'WEST GODAVARI':                 { lat: 16.70, lng: 81.10 },
  'VISAKHAPATNAM':                 { lat: 17.70, lng: 83.20 },
  'GUNTUR':                        { lat: 16.30, lng: 80.45 },
  'SRI POTTI SRIRAMULU NELLORE':   { lat: 14.45, lng: 79.98 },
  'VIZIANAGARAM':                  { lat: 18.10, lng: 83.40 },
  'SRIKAKULAM':                    { lat: 18.30, lng: 84.00 },
  'PRAKASAM':                      { lat: 15.35, lng: 79.70 },
  'KURNOOL':                       { lat: 15.83, lng: 78.05 },
  'CHITTOOR':                      { lat: 13.20, lng: 79.10 },
  'ANANTHAPURAMU':                 { lat: 14.68, lng: 77.60 },
  'YSR KADAPA':                    { lat: 14.47, lng: 78.82 },
}

const DISEASE_COLORS = ['#0ea5e9', '#f97316', '#ef4444', '#a855f7', '#eab308', '#22c55e', '#64748b']

function getRiskColor(total) {
  if (total > 120) return '#ef4444'
  if (total > 80)  return '#f97316'
  if (total > 40)  return '#eab308'
  return '#22c55e'
}

const CT = ({ active, payload, label }) => active && payload?.length ? (
  <div className="bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs">
    <p className="text-slate-300 font-medium mb-1">{label}</p>
    {payload.map((p, i) => <p key={i} style={{ color: p.color }}>{p.name}: {p.value}</p>)}
  </div>
) : null

export default function Analytics() {
  const [districtData, setDistrictData] = useState([])
  const [districtRaw, setDistrictRaw] = useState({})
  const [ageGender, setAgeGender] = useState([])
  const [trend, setTrend] = useState([])
  const [vitals, setVitals] = useState(null)

  useEffect(() => {
    getDiseaseByDistrict().then(r => {
      setDistrictRaw(r.data)
      const data = Object.entries(r.data).map(([district, diseases]) => ({
        district: district.split(' ')[0],
        fullDistrict: district,
        ...diseases,
      }))
      setDistrictData(data)
    }).catch(() => {})

    getAgeGenderDist().then(r => {
      const groups = {}
      r.data.forEach(({ age_group, gender, count }) => {
        if (!groups[age_group]) groups[age_group] = { age_group, M: 0, F: 0 }
        groups[age_group][gender?.toUpperCase() === 'M' ? 'M' : 'F'] += count
      })
      setAgeGender(Object.values(groups).sort((a, b) => a.age_group.localeCompare(b.age_group)))
    }).catch(() => {})

    getDiseaseTrend().then(r => {
      const months = Object.keys(r.data).sort()
      const diseases = new Set()
      months.forEach(m => Object.keys(r.data[m]).forEach(d => diseases.add(d)))
      const data = months.map(m => ({ month: m.slice(5), ...r.data[m] }))
      setTrend(data)
    }).catch(() => {})

    getVitalsStats().then(r => setVitals(r.data)).catch(() => {})
    getTopComplaints(15).catch(() => undefined)
  }, [])

  const allDiseases = districtData.length > 0
    ? Object.keys(districtData[0]).filter(k => k !== 'district' && k !== 'fullDistrict')
    : []

  const vitalsRadar = vitals
    ? [
        { subject: 'Temp', value: Math.min(100, ((vitals.temperature?.mean - 97) / 3) * 100) },
        { subject: 'Pulse', value: Math.min(100, (vitals.pulse?.mean / 120) * 100) },
        { subject: 'Systole', value: Math.min(100, (vitals.systole?.mean / 160) * 100) },
        { subject: 'Diastole', value: Math.min(100, (vitals.diastole?.mean / 100) * 100) },
        { subject: 'SpO2', value: Math.min(100, vitals.spo2?.mean) },
        { subject: 'RBS', value: Math.min(100, (vitals.rbs?.mean / 200) * 100) },
        { subject: 'BMI', value: Math.min(100, (vitals.bmi?.mean / 35) * 100) },
      ]
    : []

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">Population Analytics</h1>
        <p className="text-slate-400 mt-1">Disease trends, demographics & health indicators across Andhra Pradesh</p>
      </div>

      <div className="space-y-6">
        {/* AP District Heatmap */}
        <div className="card">
          <h2 className="text-white font-semibold mb-1">Andhra Pradesh - Disease Density Map</h2>
          <p className="text-slate-500 text-xs mb-4">Circle size & color = total cases per district - Click a circle for details</p>
          <div className="rounded-xl overflow-hidden" style={{ height: 360 }}>
            <MapContainer
              center={[16.0, 80.5]}
              zoom={6}
              style={{ height: '100%', width: '100%', background: '#0f172a' }}
              scrollWheelZoom={false}
            >
              <TileLayer
                url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
                attribution='&copy; <a href="https://carto.com">CARTO</a>'
              />
              {Object.entries(AP_DISTRICTS).map(([district, { lat, lng }]) => {
                const diseases = districtRaw[district] || {}
                const total = Object.values(diseases).reduce((s, v) => s + (v || 0), 0)
                if (!total) return null
                return (
                  <CircleMarker
                    key={district}
                    center={[lat, lng]}
                    radius={Math.max(8, Math.min(32, total / 15))}
                    fillColor={getRiskColor(total)}
                    color={getRiskColor(total)}
                    weight={1.5}
                    fillOpacity={0.65}
                  >
                    <Popup className="custom-popup">
                      <div style={{ minWidth: 180 }}>
                        <p style={{ fontWeight: 700, marginBottom: 6, color: '#fff' }}>{district}</p>
                        <p style={{ color: '#94a3b8', fontSize: 12, marginBottom: 6 }}>Total: <strong style={{ color: '#fff' }}>{total} cases</strong></p>
                        {Object.entries(diseases).sort((a, b) => b[1] - a[1]).map(([d, c]) => (
                          <p key={d} style={{ fontSize: 11, color: '#cbd5e1', margin: '2px 0' }}>
                            {d}: <strong style={{ color: '#e2e8f0' }}>{c}</strong>
                          </p>
                        ))}
                      </div>
                    </Popup>
                  </CircleMarker>
                )
              })}
            </MapContainer>
          </div>
          <div className="flex items-center gap-4 mt-3 text-xs text-slate-500">
            {[['#ef4444', '>120 cases'], ['#f97316', '80-120'], ['#eab308', '40-80'], ['#22c55e', '<40']].map(([c, l]) => (
              <span key={l} className="flex items-center gap-1.5">
                <span className="w-3 h-3 rounded-full inline-block" style={{ background: c }} />{l}
              </span>
            ))}
          </div>
        </div>

        {/* Disease by District */}
        <div className="card">
          <h2 className="text-white font-semibold mb-4">Disease Distribution by District</h2>
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={districtData} margin={{ left: -10 }}>
              <XAxis dataKey="district" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <Tooltip content={<CT />} />
              <Legend iconType="circle" iconSize={8} formatter={v => <span className="text-slate-300 text-xs">{v}</span>} />
              {allDiseases.map((d, i) => (
                <Bar key={d} dataKey={d} stackId="a" fill={DISEASE_COLORS[i % DISEASE_COLORS.length]} radius={i === allDiseases.length - 1 ? [4, 4, 0, 0] : [0, 0, 0, 0]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="grid grid-cols-2 gap-6">
          {/* Age-Gender Pyramid */}
          <div className="card">
            <h2 className="text-white font-semibold mb-4">Age-Gender Distribution</h2>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={ageGender} layout="vertical">
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis type="category" dataKey="age_group" tick={{ fill: '#94a3b8', fontSize: 11 }} width={40} />
                <Tooltip content={<CT />} />
                <Legend iconType="circle" iconSize={8} formatter={v => <span className="text-slate-300 text-xs">{v === 'M' ? 'Male' : 'Female'}</span>} />
                <Bar dataKey="M" fill="#0ea5e9" name="M" radius={[0, 4, 4, 0]} />
                <Bar dataKey="F" fill="#ec4899" name="F" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Vitals Radar */}
          <div className="card">
            <h2 className="text-white font-semibold mb-4">Population Vitals Profile</h2>
            <ResponsiveContainer width="100%" height={260}>
              <RadarChart data={vitalsRadar}>
                <PolarGrid stroke="#334155" />
                <PolarAngleAxis dataKey="subject" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Radar name="Population Mean" dataKey="value" stroke="#0ea5e9" fill="#0ea5e9" fillOpacity={0.25} />
                <Tooltip content={<CT />} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Disease Trend */}
        {trend.length > 0 && (
          <div className="card">
            <h2 className="text-white font-semibold mb-4">Disease Trend by Month</h2>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={trend}>
                <XAxis dataKey="month" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip content={<CT />} />
                <Legend iconType="circle" iconSize={8} formatter={v => <span className="text-slate-300 text-xs">{v}</span>} />
                {['Fever / Infection', 'Respiratory', 'Hypertension / CVD', 'Diabetes', 'Musculoskeletal', 'Gastrointestinal'].map((d, i) => (
                  <Line key={d} type="monotone" dataKey={d} stroke={DISEASE_COLORS[i]} strokeWidth={2} dot={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Vitals Stats Table */}
        {vitals && (
          <div className="card">
            <h2 className="text-white font-semibold mb-4">Population Vitals Statistics</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-800">
                    {['Vital', 'Mean', 'Median', 'Min', 'Max', 'Std Dev'].map(h => (
                      <th key={h} className="text-slate-400 text-left pb-3 pr-6 font-medium">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(vitals).map(([key, stats]) => (
                    <tr key={key} className="border-b border-slate-800/50">
                      <td className="py-3 pr-6 text-slate-300 font-medium capitalize">{key.replace(/_/g, ' ')}</td>
                      <td className="py-3 pr-6 text-white">{stats.mean}</td>
                      <td className="py-3 pr-6 text-slate-300">{stats.median}</td>
                      <td className="py-3 pr-6 text-slate-400">{stats.min}</td>
                      <td className="py-3 pr-6 text-slate-400">{stats.max}</td>
                      <td className="py-3 pr-6 text-slate-500">{stats.std}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
