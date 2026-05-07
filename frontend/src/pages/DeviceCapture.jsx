import { useEffect, useState } from 'react'
import { Activity, Bluetooth, CheckCircle, Cpu, RefreshCw, Send } from 'lucide-react'
import { assessPatient, captureDeviceReading, getSupportedDevices, uploadEyeScreening } from '../services/api'
import { useAuth } from '../context/AuthContext'
import RiskBadge from '../components/RiskBadge'

const SAMPLE_READING = {
  temperature: 99.8,
  pulse: 104,
  respiratory_rate: 24,
  systole: 146,
  diastole: 92,
  spo2: 94,
  rbs: 156,
  haemoglobin: 11.8,
  height: 162,
  weight: 64,
}

export default function DeviceCapture() {
  const { user } = useAuth()
  const [devices, setDevices] = useState([])
  const [patientId, setPatientId] = useState(() => `ANON-${Date.now().toString(36).toUpperCase()}`)
  const [reading, setReading] = useState(SAMPLE_READING)
  const [result, setResult] = useState(null)
  const [saved, setSaved] = useState(null)
  const [hardwareStatus, setHardwareStatus] = useState('')
  const [imageStatus, setImageStatus] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    getSupportedDevices().then(r => setDevices(r.data)).catch(() => {})
  }, [])

  const simulate = () => {
    setReading({
      ...SAMPLE_READING,
      temperature: +(98 + Math.random() * 4).toFixed(1),
      pulse: Math.round(70 + Math.random() * 45),
      systole: Math.round(110 + Math.random() * 60),
      diastole: Math.round(70 + Math.random() * 35),
      spo2: Math.round(91 + Math.random() * 8),
      rbs: Math.round(90 + Math.random() * 170),
    })
    setSaved(null)
    setResult(null)
  }

  const captureAndAssess = async () => {
    setLoading(true)
    try {
      const capture = await captureDeviceReading({
        patient_id: patientId,
        device_id: 'SIM-RURAL-KIT-001',
        device_type: 'portable-vitals-kit',
        source: 'simulated-bluetooth',
        readings: reading,
        quality_score: 0.96,
      })
      setSaved(capture.data)
      const assessment = await assessPatient({
        ...reading,
        age: 42,
        gender: 'F',
        patient_id: patientId,
        district: user?.district || '',
        facility_name: user?.facility || 'PHC',
        type: 'PHC',
      })
      setResult(assessment.data)
    } finally {
      setLoading(false)
    }
  }

  const pairBluetooth = async () => {
    if (!navigator.bluetooth) {
      setHardwareStatus('Web Bluetooth is not available in this browser.')
      return
    }
    try {
      const device = await navigator.bluetooth.requestDevice({ acceptAllDevices: true, optionalServices: ['battery_service'] })
      setHardwareStatus(`Bluetooth paired: ${device.name || device.id}`)
    } catch (err) {
      setHardwareStatus(err.message)
    }
  }

  const pairUsb = async () => {
    if (!navigator.usb) {
      setHardwareStatus('WebUSB is not available in this browser.')
      return
    }
    try {
      const device = await navigator.usb.requestDevice({ filters: [] })
      setHardwareStatus(`USB paired: ${device.productName || device.serialNumber || 'device'}`)
    } catch (err) {
      setHardwareStatus(err.message)
    }
  }

  const uploadImage = async (file) => {
    if (!file) return
    const res = await uploadEyeScreening(patientId, file)
    setImageStatus(`Eye image queued: ${res.data.status}`)
  }

  return (
    <div className="flex-1 p-8 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Bluetooth size={24} className="text-sky-400" /> Portable Device Capture
        </h1>
        <p className="text-slate-400 mt-1">Capture vitals from low-cost field devices, store readings, and run AI inference.</p>
      </div>

      <div className="grid grid-cols-3 gap-4 mb-6">
        {devices.map(d => (
          <div key={d.type} className="card-sm">
            <Cpu size={18} className="text-sky-400 mb-2" />
            <p className="text-white text-sm font-semibold">{d.type}</p>
            <p className="text-slate-500 text-xs mt-1">{d.readings.join(', ')}</p>
            <p className="text-emerald-400 text-xs mt-2">{d.mode}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-6">
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-white font-semibold">Live Reading Packet</h2>
            <div className="flex gap-2">
              <button className="btn-secondary flex items-center gap-2 text-sm" onClick={pairBluetooth}>Bluetooth</button>
              <button className="btn-secondary flex items-center gap-2 text-sm" onClick={pairUsb}>USB</button>
              <button className="btn-secondary flex items-center gap-2 text-sm" onClick={simulate}>
                <RefreshCw size={14} /> Simulate
              </button>
            </div>
          </div>
          {hardwareStatus && <p className="text-sky-300 text-xs mb-3">{hardwareStatus}</p>}
          <label className="label">Patient ID</label>
          <input className="input-field mb-4" value={patientId} onChange={e => setPatientId(e.target.value)} />
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(reading).map(([key, value]) => (
              <div key={key}>
                <label className="label capitalize">{key.replace(/_/g, ' ')}</label>
                <input className="input-field" type="number" value={value} onChange={e => setReading(r => ({ ...r, [key]: Number(e.target.value) }))} />
              </div>
            ))}
          </div>
          <button onClick={captureAndAssess} disabled={loading} className="btn-primary mt-5 flex items-center gap-2">
            <Send size={16} /> {loading ? 'Capturing...' : 'Capture and Run AI'}
          </button>
          <div className="mt-5 border-t border-slate-800 pt-4">
            <label className="label">Eye screening image</label>
            <input className="input-field" type="file" accept="image/*" capture="environment" onChange={e => uploadImage(e.target.files?.[0])} />
            {imageStatus && <p className="text-emerald-400 text-xs mt-2">{imageStatus}</p>}
          </div>
        </div>

        <div className="card">
          <h2 className="text-white font-semibold mb-4">AI Result</h2>
          {saved && (
            <div className="mb-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-sm text-emerald-300 flex items-center gap-2">
              <CheckCircle size={16} /> Device reading stored with quality score {(saved.quality_score * 100).toFixed(0)}%
            </div>
          )}
          {result ? (
            <div>
              <div className="flex items-center justify-between mb-3">
                <p className="text-xl font-bold text-white">{result.predicted_disease}</p>
                <RiskBadge level={result.risk_level} />
              </div>
              <p className="text-slate-400 text-sm mb-4">Confidence {(result.confidence * 100).toFixed(1)}% via {result.source}</p>
              <div className="space-y-2">
                {result.recommended_tests?.map(t => (
                  <div key={t.code} className="bg-slate-800 rounded-xl px-3 py-2 text-sm text-slate-300">
                    {t.name} <span className="text-emerald-400 float-right">{t.cost}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="py-20 text-center text-slate-600">
              <Activity size={30} className="mx-auto mb-3" />
              Capture a reading to run screening.
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
