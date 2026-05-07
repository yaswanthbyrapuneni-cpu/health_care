import { useState, useEffect } from 'react'
import { MapPin, Building2, CheckCircle, Search, Filter } from 'lucide-react'
import { searchFacilities, getDistricts, recommendFacilities } from '../services/api'

const TYPE_COLORS = {
  PHC: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
  UPHC: 'text-sky-400 bg-sky-500/10 border-sky-500/30',
}

function FacilityCard({ facility }) {
  return (
    <div className="card-sm hover:border-slate-700 transition-colors">
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-slate-800 flex items-center justify-center flex-shrink-0">
            <Building2 size={16} className="text-slate-400" />
          </div>
          <div>
            <p className="text-white font-semibold text-sm leading-tight">{facility.facility_name}</p>
            <p className="text-slate-500 text-xs mt-0.5 flex items-center gap-1">
              <MapPin size={10} /> {[facility.mandal, facility.district].filter(Boolean).join(', ')}
            </p>
          </div>
        </div>
        <span className={`text-xs font-semibold px-2 py-1 rounded-lg border ${TYPE_COLORS[facility.type] || TYPE_COLORS.PHC}`}>
          {facility.type}
        </span>
      </div>

      <div className="mb-3 flex items-center gap-2">
        <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 text-xs font-semibold px-2.5 py-1 rounded-lg">
          {facility.cost_info}
        </span>
        {facility.pincode && (
          <span className="text-slate-500 text-xs">{facility.pincode}</span>
        )}
      </div>
      {Number.isFinite(facility.distance_km) && (
        <div className="mb-3 grid grid-cols-3 gap-2 text-xs">
          <span className="bg-slate-800 rounded-lg px-2 py-1 text-slate-300">{facility.distance_km} km</span>
          <span className="bg-slate-800 rounded-lg px-2 py-1 text-slate-300">Travel INR {facility.estimated_travel_cost}</span>
          <span className="bg-emerald-500/10 rounded-lg px-2 py-1 text-emerald-400">Saves INR {facility.estimated_savings}</span>
        </div>
      )}

      <div>
        <p className="text-slate-500 text-xs mb-2 font-medium uppercase tracking-wider">Available Services</p>
        <div className="flex flex-wrap gap-1.5">
          {facility.services?.map(s => (
            <span key={s} className="text-slate-300 text-xs bg-slate-800 px-2 py-0.5 rounded-lg flex items-center gap-1">
              <CheckCircle size={10} className="text-sky-400" /> {s}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

export default function FacilityFinder() {
  const [districts, setDistricts] = useState([])
  const [filters, setFilters] = useState({ district: '', mandal: '', service: '' })
  const [facilities, setFacilities] = useState([])
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    getDistricts().then(r => setDistricts(r.data)).catch(() => {})
    // Load all on mount
    searchFacilities({ limit: 20 }).then(r => { setFacilities(r.data); setSearched(true) }).catch(() => {})
  }, [])

  const handleSearch = async () => {
    setLoading(true)
    try {
      const res = await recommendFacilities({ ...filters, limit: 30 })
      setFacilities(res.data)
      setSearched(true)
    } catch {
      setFacilities([])
    }
    finally { setLoading(false) }
  }

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <MapPin size={24} className="text-sky-400" /> Facility Finder
        </h1>
        <p className="text-slate-400 mt-1">Locate nearest free government health facilities - PHCs & UPHCs across Andhra Pradesh</p>
      </div>

      {/* Cost Comparison Banner */}
      <div className="mb-6 card bg-emerald-500/5 border-emerald-500/20">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-xl bg-emerald-500/20 flex items-center justify-center flex-shrink-0">
            <CheckCircle size={22} className="text-emerald-400" />
          </div>
          <div>
            <p className="text-emerald-300 font-semibold">Cost Savings at Government Facilities</p>
            <p className="text-slate-400 text-sm mt-0.5">
              Hb% test: <strong className="text-white">FREE at PHC</strong> vs INR 150-300 private -
              RBS test: <strong className="text-white">FREE at PHC</strong> vs INR 80-200 private -
              BP check: <strong className="text-white">FREE</strong> always
            </p>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="card mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Filter size={16} className="text-slate-400" />
          <h2 className="text-white font-semibold">Search Filters</h2>
        </div>
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="label">District</label>
            <select value={filters.district} onChange={e => setFilters(f => ({ ...f, district: e.target.value }))} className="input-field">
              <option value="">All Districts</option>
              {districts.map(d => <option key={d} value={d}>{d}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Mandal / Area</label>
            <input type="text" placeholder="e.g. Vijayawada" value={filters.mandal}
              onChange={e => setFilters(f => ({ ...f, mandal: e.target.value }))} className="input-field" />
          </div>
          <div>
            <label className="label">Service Needed</label>
            <select value={filters.service} onChange={e => setFilters(f => ({ ...f, service: e.target.value }))} className="input-field">
              <option value="">Any Service</option>
              <option value="RBS">Random Blood Sugar (RBS)</option>
              <option value="Hb">Haemoglobin (Hb%)</option>
              <option value="BP">BP Monitoring</option>
              <option value="SpO2">SpO2</option>
              <option value="Eye">Eye Screening</option>
            </select>
          </div>
        </div>
        <button onClick={handleSearch} disabled={loading} className="btn-primary mt-4 flex items-center gap-2">
          <Search size={16} /> {loading ? 'Searching...' : 'Search Facilities'}
        </button>
      </div>

      {/* Results */}
      {searched && (
        <>
          <p className="text-slate-400 text-sm mb-4">
            Showing <strong className="text-white">{facilities.length}</strong> facilities
            {filters.district && <> in <strong className="text-white">{filters.district}</strong></>}
          </p>
          <div className="grid grid-cols-2 gap-4">
            {facilities.map((f, i) => <FacilityCard key={i} facility={f} />)}
            {facilities.length === 0 && (
              <div className="col-span-2 card text-center py-12">
                <p className="text-slate-500">No facilities found for the selected filters.</p>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
