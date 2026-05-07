import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use(config => {
  try {
    const user = JSON.parse(localStorage.getItem('aarogya_user') || 'null')
    if (user?.token) config.headers.Authorization = `Bearer ${user.token}`
  } catch {
    // Continue without auth if local storage is unavailable.
  }
  return config
})

api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      localStorage.removeItem('aarogya_user')
      window.dispatchEvent(new CustomEvent('aarogya:unauthorized'))
    }
    return Promise.reject(error)
  }
)

export const assessPatient = (data) => api.post('/predict/assess', data)
export const getSummary = () => api.get('/analytics/summary')
export const getDiseaseByDistrict = () => api.get('/analytics/disease-by-district')
export const getVitalsStats = () => api.get('/analytics/vitals-stats')
export const getAgeGenderDist = () => api.get('/analytics/age-gender-distribution')
export const getTopComplaints = (limit = 15) => api.get(`/analytics/top-complaints?limit=${limit}`)
export const getDiseaseTrend = () => api.get('/analytics/disease-trend-by-month')
export const getRiskFlags = () => api.get('/analytics/risk-flags-summary')
export const getModelMetrics = () => api.get('/analytics/model-metrics')
export const searchFacilities = (params) => api.get('/facilities/search', { params })
export const recommendFacilities = (params) => api.get('/facilities/recommend', { params })
export const getDistricts = () => api.get('/facilities/districts')
export const getMandals = (district) => api.get('/facilities/mandals', { params: { district } })

export const listPatients = (limit = 50, offset = 0) => api.get('/patients/', { params: { limit, offset } })
export const deletePatient = (id) => api.delete(`/patients/${id}`)
export const downloadReport = (id) => api.get(`/patients/${id}/report`, { responseType: 'blob' })

export const loginUser = (data) => api.post('/auth/login', data)
export const createConsent = (data) => api.post('/compliance/consents', data)
export const getDpdpStatus = () => api.get('/compliance/dpdp-status')
export const getAuditLogs = (limit = 50) => api.get('/compliance/audit', { params: { limit } })
export const captureDeviceReading = (data) => api.post('/devices/readings', data)
export const uploadEyeScreening = (patientId, file) => {
  const form = new FormData()
  form.append('file', file)
  return api.post('/devices/eye-screening/upload', form, { params: { patient_id: patientId } })
}
export const getSupportedDevices = () => api.get('/devices/supported')
export const syncBatch = (data) => api.post('/sync/batch', data)
export const getPendingSync = () => api.get('/sync/pending')
export const createReferral = (data) => api.post('/referrals/', data)
export const listReferrals = () => api.get('/referrals/')
export const updateReferralStatus = (id, status) => api.patch(`/referrals/${id}/status`, null, { params: { status } })
export const exportHealthRecord = (id) => api.post(`/health-records/${id}/export`)
export const getFhirRecord = (id) => api.get(`/health-records/${id}/fhir`)
export const syncAbdm = (id) => api.post(`/health-records/${id}/sync-abdm`)
export const syncTelemedicine = (id) => api.post(`/referrals/${id}/sync-telemedicine`)
export const exportPatientData = (patientId) => api.get(`/compliance/patient-data/${patientId}`)
export const deletePatientData = (patientId) => api.delete(`/compliance/patient-data/${patientId}`)
export const purgeExpiredRecords = (days = 365) => api.post('/compliance/retention/purge', null, { params: { days } })
export const chatCopilot = (data) => api.post('/copilot/chat', data)
