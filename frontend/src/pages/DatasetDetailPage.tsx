import { useState } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { datasetsApi } from '../services/api'
import toast from 'react-hot-toast'
import {
  ArrowLeft, Database, Shield, TrendingUp, FileText,
  CheckCircle, XCircle, AlertTriangle, Info, Trash2, Download
} from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import QualityScore from '../components/QualityScore'
import Spinner from '../components/Spinner'
import type { AnomalyFlag } from '../types'
import clsx from 'clsx'

type Tab = 'overview' | 'preview' | 'schema' | 'cleaning' | 'anomalies'

export default function DatasetDetailPage() {
  const { id } = useParams<{ id: string }>()
  const dsId = parseInt(id!)
  const [tab, setTab] = useState<Tab>('overview')
  const navigate = useNavigate()
  const qc = useQueryClient()

  const { data: ds, isLoading } = useQuery({
    queryKey: ['dataset', dsId],
    queryFn: () => datasetsApi.get(dsId),
    refetchInterval: (data) =>
      data?.status && ['pending', 'parsing', 'cleaning'].includes(data.status) ? 3000 : false,
  })

  const { data: preview } = useQuery({
    queryKey: ['dataset-preview', dsId],
    queryFn: () => datasetsApi.preview(dsId),
    enabled: tab === 'preview' && !!ds?.preview_data,
  })

  const { data: anomalies } = useQuery({
    queryKey: ['anomalies', dsId],
    queryFn: () => datasetsApi.anomalies(dsId),
    enabled: tab === 'anomalies',
  })

  const reviewMutation = useMutation({
    mutationFn: ({ flagId, status }: { flagId: number; status: string }) =>
      datasetsApi.reviewAnomaly(dsId, flagId, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['anomalies', dsId] })
      toast.success('Anomaly flag updated')
    },
    onError: () => toast.error('Failed to update flag'),
  })

  const deleteMutation = useMutation({
    mutationFn: () => datasetsApi.delete(dsId),
    onSuccess: () => {
      toast.success('Dataset deleted')
      navigate('/datasets')
    },
    onError: () => toast.error('Delete failed'),
  })

  const [downloading, setDownloading] = useState<'cleaned' | 'original' | null>(null)
  const handleDownload = async (format: 'cleaned' | 'original') => {
    setDownloading(format)
    try {
      await datasetsApi.download(dsId, format, ds?.name)
    } catch {
      toast.error('Download failed')
    } finally {
      setDownloading(null)
    }
  }

  if (isLoading) return <div className="flex justify-center pt-20"><Spinner className="w-8 h-8" /></div>
  if (!ds) return <div className="text-crimson">Dataset not found</div>

  const TABS: { key: Tab; label: string; icon: React.ReactNode }[] = [
    { key: 'overview',  label: 'Overview',  icon: <Info size={13} /> },
    { key: 'preview',   label: 'Preview',   icon: <Database size={13} /> },
    { key: 'schema',    label: 'Schema',    icon: <Info size={13} /> },
    { key: 'cleaning',  label: 'Cleaning',  icon: <Shield size={13} /> },
    { key: 'anomalies', label: 'Anomalies', icon: <AlertTriangle size={13} /> },
  ]

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link to="/datasets" className="btn-ghost py-1 px-0 text-xs mb-2 inline-flex">
            <ArrowLeft size={13} /> Back
          </Link>
          <h1 className="font-display text-2xl text-white">{ds.name}</h1>
          <p className="text-ink-300 text-sm font-mono">{ds.original_filename}</p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={ds.status} />
          <Link to={`/estimations?dataset=${dsId}`} className="btn-secondary py-1.5 text-xs">
            <TrendingUp size={13} /> Estimate
          </Link>
          <Link to={`/reports?dataset=${dsId}`} className="btn-secondary py-1.5 text-xs">
            <FileText size={13} /> Report
          </Link>
          {ds.status === 'cleaned' && (
            <button
              onClick={() => handleDownload('cleaned')}
              disabled={downloading === 'cleaned'}
              className="btn-secondary py-1.5 text-xs"
              title="Download cleaned CSV"
            >
              <Download size={13} />
              {downloading === 'cleaned' ? '…' : 'Cleaned CSV'}
            </button>
          )}
          <button
            onClick={() => handleDownload('original')}
            disabled={downloading === 'original'}
            className="btn-ghost py-1.5 text-xs"
            title="Download original file"
          >
            <Download size={13} />
            {downloading === 'original' ? '…' : 'Original'}
          </button>
          <button
            onClick={() => {
              if (confirm('Delete this dataset?')) deleteMutation.mutate()
            }}
            className="btn-danger py-1.5 text-xs"
          >
            <Trash2 size={13} />
          </button>
        </div>
      </div>

      {/* Processing notice */}
      {['pending', 'parsing', 'cleaning'].includes(ds.status) && (
        <div className="card border-azure/30 bg-azure/5 flex items-center gap-3">
          <Spinner className="w-5 h-5" />
          <span className="text-azure text-sm">
            {ds.status === 'parsing' ? 'Parsing file...' : ds.status === 'cleaning' ? 'Cleaning data...' : 'Processing...'}
          </span>
        </div>
      )}
      {ds.status === 'error' && (
        <div className="card border-crimson/30 bg-crimson/5 text-crimson text-sm">
          Error: {ds.error_message}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-0.5 border-b border-ink-600">
        {TABS.map(({ key, label, icon }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={clsx(
              'flex items-center gap-1.5 px-4 py-2.5 text-xs font-medium border-b-2 transition-colors',
              tab === key
                ? 'border-teal text-teal'
                : 'border-transparent text-ink-300 hover:text-white'
            )}
          >
            {icon} {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {tab === 'overview' && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: 'Rows', value: ds.row_count?.toLocaleString() ?? '—' },
            { label: 'Columns', value: ds.column_count ?? '—' },
            { label: 'Quality Score', value: <QualityScore score={ds.quality_score} size="lg" /> },
            { label: 'Null Before', value: ds.null_percentage_before != null ? `${ds.null_percentage_before.toFixed(1)}%` : '—' },
            { label: 'Null After', value: ds.null_percentage_after != null ? `${ds.null_percentage_after.toFixed(1)}%` : '—' },
            { label: 'Duplicates Removed', value: ds.duplicate_count ?? '—' },
            { label: 'File Type', value: ds.file_type.toUpperCase() },
            { label: 'File Size', value: `${(ds.file_size / 1024).toFixed(1)} KB` },
          ].map(({ label, value }) => (
            <div key={label} className="stat-card">
              <span className="stat-label">{label}</span>
              <div className="stat-value text-xl">{value}</div>
            </div>
          ))}
        </div>
      )}

      {tab === 'preview' && (
        <div>
          {!ds.preview_data?.length ? (
            <p className="text-ink-300 text-sm">No preview available yet.</p>
          ) : (
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    {Object.keys(ds.preview_data[0]).slice(0, 12).map(col => (
                      <th key={col}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {ds.preview_data.slice(0, 50).map((row: Record<string, string>, i: number) => (
                    <tr key={i}>
                      {Object.values(row).slice(0, 12).map((val, j) => (
                        <td key={j} className="max-w-32 truncate">{String(val)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'schema' && (
        <div>
          {!ds.schema_info?.length ? (
            <p className="text-ink-300 text-sm">Schema not yet available.</p>
          ) : (
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Column</th>
                    <th>Type</th>
                    <th>Nulls</th>
                    <th>Unique</th>
                    <th>Min</th>
                    <th>Max</th>
                    <th>Mean</th>
                    <th>Sample Values</th>
                  </tr>
                </thead>
                <tbody>
                  {ds.schema_info.map((col: any) => (
                    <tr key={col.name}>
                      <td className="font-semibold text-teal">{col.name}</td>
                      <td><span className="badge badge-azure">{col.dtype}</span></td>
                      <td className={col.null_pct > 10 ? 'text-gold' : ''}>{col.null_pct?.toFixed(1)}%</td>
                      <td>{col.unique_count}</td>
                      <td>{col.min ?? '—'}</td>
                      <td>{col.max ?? '—'}</td>
                      <td>{col.mean ?? '—'}</td>
                      <td className="text-xs text-ink-300 max-w-48 truncate">
                        {col.sample_values?.slice(0, 3).join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'cleaning' && (
        <div>
          {!ds.cleaning_log?.length ? (
            <p className="text-ink-300 text-sm">No cleaning log available yet.</p>
          ) : (
            <div className="space-y-2">
              {ds.cleaning_log.map((entry: any, i: number) => (
                <div key={i} className="card border-l-2 border-l-teal/40">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="badge badge-teal">{entry.action_type}</span>
                        {entry.column && <span className="badge badge-azure">{entry.column}</span>}
                        {entry.rows_affected > 0 && (
                          <span className="badge badge-gold">{entry.rows_affected} rows</span>
                        )}
                      </div>
                      <p className="text-sm text-ink-100">{entry.description}</p>
                    </div>
                    <span className="text-xs text-ink-300 font-mono flex-shrink-0">
                      {(entry.confidence * 100).toFixed(0)}% confidence
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'anomalies' && (
        <div>
          {!anomalies?.length ? (
            <p className="text-ink-300 text-sm">No anomalies flagged.</p>
          ) : (
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Column</th>
                    <th>Value</th>
                    <th>Reason</th>
                    <th>Severity</th>
                    <th>Fraud Score</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {anomalies.map((flag: AnomalyFlag) => (
                    <tr key={flag.id}>
                      <td className="font-mono">{flag.row_index ?? '—'}</td>
                      <td className="text-azure">{flag.column_name ?? '—'}</td>
                      <td className="font-mono max-w-24 truncate">{flag.value ?? '—'}</td>
                      <td className="max-w-64 text-xs">{flag.reason}</td>
                      <td><StatusBadge status={flag.severity} /></td>
                      <td className={clsx('font-mono', flag.fraud_score && flag.fraud_score > 0.7 ? 'text-crimson' : 'text-gold')}>
                        {flag.fraud_score ? `${(flag.fraud_score * 100).toFixed(0)}%` : '—'}
                      </td>
                      <td><StatusBadge status={flag.status} /></td>
                      <td>
                        {flag.status === 'pending' && (
                          <div className="flex gap-1">
                            <button
                              onClick={() => reviewMutation.mutate({ flagId: flag.id, status: 'approved' })}
                              className="text-teal hover:text-teal-600 p-1"
                              title="Approve"
                            >
                              <CheckCircle size={14} />
                            </button>
                            <button
                              onClick={() => reviewMutation.mutate({ flagId: flag.id, status: 'rejected' })}
                              className="text-crimson hover:text-crimson-600 p-1"
                              title="Reject"
                            >
                              <XCircle size={14} />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
