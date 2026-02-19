import axios from 'axios'
import type {
  AuthToken, User, Dataset, DatasetPreview, AnomalyFlag,
  Estimation, EstimationCreate, Report, ReportCreate,
  DashboardStats, QualityTrend, ImageJob, PipelineConfig
} from '../types'

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

// Auth token injection
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auth error redirect
api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// ── Auth ──────────────────────────────────────────────────────────────────────
export const authApi = {
  login: (email: string, password: string) =>
    api.post<AuthToken>('/auth/login', { email, password }).then(r => r.data),
  register: (data: { email: string; full_name: string; password: string; role?: string }) =>
    api.post<User>('/auth/register', data).then(r => r.data),
  me: () => api.get<User>('/auth/me').then(r => r.data),
}

// ── Datasets ──────────────────────────────────────────────────────────────────
export const datasetsApi = {
  upload: (files: File[], onProgress?: (pct: number) => void) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    return api.post<Dataset[]>('/datasets/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round(e.loaded * 100 / e.total))
      },
    }).then(r => r.data)
  },
  list: (page = 1, pageSize = 20) =>
    api.get<Dataset[]>('/datasets/', { params: { page, page_size: pageSize } }).then(r => r.data),
  get: (id: number) => api.get<Dataset>(`/datasets/${id}`).then(r => r.data),
  preview: (id: number, page = 1, pageSize = 50) =>
    api.get<DatasetPreview>(`/datasets/${id}/preview`, { params: { page, page_size: pageSize } }).then(r => r.data),
  anomalies: (id: number, status?: string, severity?: string) =>
    api.get<AnomalyFlag[]>(`/datasets/${id}/anomalies`, { params: { status, severity } }).then(r => r.data),
  reviewAnomaly: (datasetId: number, flagId: number, status: string) =>
    api.post(`/datasets/${datasetId}/anomalies/${flagId}/review`, { status }).then(r => r.data),
  delete: (id: number) => api.delete(`/datasets/${id}`).then(r => r.data),
  query: (id: number, filters: Record<string, string>, page = 1) =>
    api.get(`/datasets/${id}/query`, {
      params: { filters: JSON.stringify(filters), page }
    }).then(r => r.data),
  download: async (id: number, format: 'cleaned' | 'original' = 'cleaned', name = `dataset_${id}`) => {
    const response = await api.get(`/datasets/${id}/download`, {
      params: { format },
      responseType: 'blob',
    })
    const disposition = response.headers['content-disposition'] as string | undefined
    const filename = disposition?.match(/filename="?([^"]+)"?/)?.[1]
      ?? (format === 'cleaned' ? `${name}_cleaned.csv` : name)
    const url = URL.createObjectURL(response.data)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  },
}

// ── Estimations ───────────────────────────────────────────────────────────────
export const estimationsApi = {
  create: (data: EstimationCreate) =>
    api.post<Estimation>('/estimations/', data).then(r => r.data),
  list: (datasetId?: number) =>
    api.get<Estimation[]>('/estimations/', { params: { dataset_id: datasetId } }).then(r => r.data),
  get: (id: number) => api.get<Estimation>(`/estimations/${id}`).then(r => r.data),
}

// ── Reports ───────────────────────────────────────────────────────────────────
export const reportsApi = {
  create: (data: ReportCreate) =>
    api.post<Report>('/reports/', data).then(r => r.data),
  list: () => api.get<Report[]>('/reports/').then(r => r.data),
  get: (id: number) => api.get<Report>(`/reports/${id}`).then(r => r.data),
  regenerate: (id: number) =>
    api.post<Report>(`/reports/${id}/regenerate`).then(r => r.data),
  download: async (id: number, format: 'pdf' | 'docx' | 'pptx', title = `report_${id}`) => {
    const ext = { pdf: '.pdf', docx: '.docx', pptx: '.pptx' }[format]
    const response = await api.get(`/reports/${id}/download/${format}`, {
      responseType: 'blob',
    })
    const disposition = response.headers['content-disposition'] as string | undefined
    const filename = disposition?.match(/filename="?([^"]+)"?/)?.[1]
      ?? `${title}_${format}${ext}`
    const url = URL.createObjectURL(response.data)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  },
}

// ── Image Processing ──────────────────────────────────────────────────────────
export const imageProcessingApi = {
  create: (datasetId: number, config?: Partial<PipelineConfig>) =>
    api.post<ImageJob>('/image-processing/', { dataset_id: datasetId, config }).then(r => r.data),
  list: (datasetId?: number) =>
    api.get<ImageJob[]>('/image-processing/', { params: { dataset_id: datasetId } }).then(r => r.data),
  get: (id: number) => api.get<ImageJob>(`/image-processing/${id}`).then(r => r.data),
  delete: (id: number) => api.delete(`/image-processing/${id}`).then(r => r.data),
  download: async (id: number, filename = `image_features_${id}.csv`) => {
    const response = await api.get(`/image-processing/${id}/download`, { responseType: 'blob' })
    const url = URL.createObjectURL(response.data)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  },
}

// ── Analytics ─────────────────────────────────────────────────────────────────
export const analyticsApi = {
  dashboard: () => api.get<DashboardStats>('/analytics/dashboard').then(r => r.data),
  qualityTrend: () => api.get<QualityTrend>('/analytics/quality-trend').then(r => r.data),
}

export default api
