import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { reportsApi, datasetsApi, estimationsApi } from '../services/api'
import toast from 'react-hot-toast'
import { Plus, FileText, RefreshCw, Download } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import Spinner from '../components/Spinner'
import { formatDistanceToNow } from 'date-fns'
import type { ReportTemplate } from '../types'

const TEMPLATES: { value: ReportTemplate; label: string; desc: string }[] = [
  { value: 'standard',    label: 'Standard',          desc: 'Balanced detail, key metrics, narrative' },
  { value: 'executive',   label: 'Executive Summary',  desc: 'Concise one-pager for decision makers' },
  { value: 'detailed',    label: 'Detailed Technical', desc: 'Full analysis with all data and logs' },
  { value: 'government',  label: 'Government Format',  desc: 'MoSPI-aligned format for policy submissions' },
]

const LANGUAGES = [
  { code: 'en', name: 'English' },
  { code: 'hi', name: 'Hindi' },
  { code: 'mr', name: 'Marathi' },
  { code: 'ta', name: 'Tamil' },
  { code: 'te', name: 'Telugu' },
  { code: 'bn', name: 'Bengali' },
  { code: 'gu', name: 'Gujarati' },
  { code: 'pa', name: 'Punjabi' },
]

export default function ReportsPage() {
  const [searchParams] = useSearchParams()
  const preselectedDataset = searchParams.get('dataset')
  const [showForm, setShowForm] = useState(!!preselectedDataset)
  const [datasetId, setDatasetId] = useState(preselectedDataset || '')
  const [estimationId, setEstimationId] = useState('')
  const [title, setTitle] = useState('')
  const [template, setTemplate] = useState<ReportTemplate>('standard')
  const [language, setLanguage] = useState('en')
  const qc = useQueryClient()

  const [downloading, setDownloading] = useState<string | null>(null)
  const handleDownload = async (reportId: number, format: 'pdf' | 'docx' | 'pptx', title?: string) => {
    const key = `${reportId}-${format}`
    setDownloading(key)
    try {
      await reportsApi.download(reportId, format, title)
    } catch {
      toast.error(`Failed to download ${format.toUpperCase()}`)
    } finally {
      setDownloading(null)
    }
  }

  const [regenerating, setRegenerating] = useState<number | null>(null)
  const handleRegenerate = async (reportId: number) => {
    setRegenerating(reportId)
    try {
      await reportsApi.regenerate(reportId)
      toast.success('Regenerating report — downloads will be ready shortly')
      qc.invalidateQueries({ queryKey: ['reports'] })
    } catch {
      toast.error('Regeneration failed')
    } finally {
      setRegenerating(null)
    }
  }

  const { data: reports, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['reports'],
    queryFn: reportsApi.list,
    refetchInterval: 10_000,
  })

  const { data: datasets } = useQuery({
    queryKey: ['datasets'],
    queryFn: () => datasetsApi.list(1, 100),
  })

  const { data: estimations } = useQuery({
    queryKey: ['estimations'],
    queryFn: () => estimationsApi.list(datasetId ? parseInt(datasetId) : undefined),
    enabled: !!datasetId,
  })

  const createMutation = useMutation({
    mutationFn: () => reportsApi.create({
      dataset_id: parseInt(datasetId),
      estimation_id: estimationId ? parseInt(estimationId) : undefined,
      title: title || `Report - ${new Date().toLocaleDateString()}`,
      template,
      language,
    }),
    onSuccess: () => {
      toast.success('Report generation started!')
      setShowForm(false)
      qc.invalidateQueries({ queryKey: ['reports'] })
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to create report'),
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="section-title mb-0">Reports</h1>
        <div className="flex gap-2">
          <button onClick={() => refetch()} className="btn-ghost py-1.5" disabled={isFetching}>
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
          </button>
          <button onClick={() => setShowForm(!showForm)} className="btn-primary">
            <Plus size={14} /> New Report
          </button>
        </div>
      </div>

      {showForm && (
        <div className="card space-y-4 border-gold/30">
          <h3 className="text-sm font-semibold text-gold uppercase tracking-wide">Generate Report</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="label">Dataset</label>
              <select value={datasetId} onChange={e => setDatasetId(e.target.value)} className="input">
                <option value="">Select dataset...</option>
                {datasets?.filter(d => ['parsed', 'cleaned'].includes(d.status)).map(d => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">Estimation (optional)</label>
              <select value={estimationId} onChange={e => setEstimationId(e.target.value)} className="input">
                <option value="">None</option>
                {estimations?.filter(e => e.status === 'done').map(e => (
                  <option key={e.id} value={e.id}>#{e.id} — {e.model_type}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">Report Title</label>
              <input type="text" value={title} onChange={e => setTitle(e.target.value)} className="input"
                placeholder="Data Analysis Report" />
            </div>
            <div>
              <label className="label">Template</label>
              <select value={template} onChange={e => setTemplate(e.target.value as ReportTemplate)} className="input">
                {TEMPLATES.map(t => <option key={t.value} value={t.value}>{t.label} — {t.desc}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Language</label>
              <select value={language} onChange={e => setLanguage(e.target.value)} className="input">
                {LANGUAGES.map(l => <option key={l.code} value={l.code}>{l.name}</option>)}
              </select>
            </div>
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => createMutation.mutate()}
              disabled={createMutation.isPending || !datasetId}
              className="btn-primary"
            >
              {createMutation.isPending ? (
                <><Spinner className="w-4 h-4" /> Generating...</>
              ) : (
                <><FileText size={14} /> Generate Report</>
              )}
            </button>
            <button onClick={() => setShowForm(false)} className="btn-secondary">Cancel</button>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner className="w-8 h-8" /></div>
      ) : !reports?.length ? (
        <div className="card text-center py-16">
          <FileText size={40} className="mx-auto text-ink-500 mb-3" />
          <p className="text-ink-300">No reports yet.</p>
        </div>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Title</th>
                <th>Template</th>
                <th>Language</th>
                <th>Status</th>
                <th>Downloads</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {reports.map(report => (
                <tr key={report.id}>
                  <td className="font-mono">#{report.id}</td>
                  <td>
                    <Link to={`/reports/${report.id}`} className="text-azure hover:text-teal font-medium">
                      {report.title}
                    </Link>
                  </td>
                  <td><span className="badge badge-gold">{report.template}</span></td>
                  <td className="font-mono text-xs uppercase">{report.language}</td>
                  <td><StatusBadge status={report.status} /></td>
                  <td>
                    <div className="flex gap-1 flex-wrap">
                      {report.status === 'done' && (<>
                        {report.pdf_path && (
                          <button
                            onClick={() => handleDownload(report.id, 'pdf', report.title)}
                            disabled={downloading === `${report.id}-pdf`}
                            className="badge badge-crimson hover:opacity-80 cursor-pointer disabled:opacity-40 flex items-center gap-1"
                          >
                            <Download size={10} />PDF
                          </button>
                        )}
                        {report.docx_path && (
                          <button
                            onClick={() => handleDownload(report.id, 'docx', report.title)}
                            disabled={downloading === `${report.id}-docx`}
                            className="badge badge-azure hover:opacity-80 cursor-pointer disabled:opacity-40 flex items-center gap-1"
                          >
                            <Download size={10} />DOCX
                          </button>
                        )}
                        {report.pptx_path && (
                          <button
                            onClick={() => handleDownload(report.id, 'pptx', report.title)}
                            disabled={downloading === `${report.id}-pptx`}
                            className="badge badge-gold hover:opacity-80 cursor-pointer disabled:opacity-40 flex items-center gap-1"
                          >
                            <Download size={10} />PPTX
                          </button>
                        )}
                        <button
                          onClick={() => handleRegenerate(report.id)}
                          disabled={regenerating === report.id}
                          className="badge bg-ink-600 text-ink-200 hover:text-white cursor-pointer disabled:opacity-40 flex items-center gap-1"
                          title="Regenerate with latest formatting"
                        >
                          <RefreshCw size={10} className={regenerating === report.id ? 'animate-spin' : ''} />
                          Regen
                        </button>
                      </>)}
                    </div>
                  </td>
                  <td className="text-xs text-ink-300">
                    {formatDistanceToNow(new Date(report.created_at), { addSuffix: true })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
