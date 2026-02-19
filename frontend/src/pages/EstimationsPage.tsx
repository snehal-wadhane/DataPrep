import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { estimationsApi, datasetsApi } from '../services/api'
import toast from 'react-hot-toast'
import { Plus, TrendingUp, RefreshCw } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import Spinner from '../components/Spinner'
import { formatDistanceToNow } from 'date-fns'
import type { EstimationModel } from '../types'

const MODELS: { value: EstimationModel; label: string; desc: string }[] = [
  { value: 'regression',   label: 'Regression',         desc: 'Linear, Ridge, RF, GBM — auto-selects best' },
  { value: 'time_series',  label: 'Time Series',         desc: 'Trend + seasonal decomposition + forecast' },
  { value: 'statistical',  label: 'Statistical Analysis', desc: 'Descriptive stats, normality, correlation' },
  { value: 'boq',          label: 'BOQ Estimation',      desc: 'Bill of Quantities — qty × rate + contingency' },
]

export default function EstimationsPage() {
  const [searchParams] = useSearchParams()
  const preselectedDataset = searchParams.get('dataset')

  const [showForm, setShowForm] = useState(!!preselectedDataset)
  const [datasetId, setDatasetId] = useState(preselectedDataset || '')
  const [modelType, setModelType] = useState<EstimationModel>('regression')
  const [targetCol, setTargetCol] = useState('')
  const [featureCols, setFeatureCols] = useState('')
  const [forecastPeriods, setForecastPeriods] = useState('12')
  const qc = useQueryClient()

  const { data: estimations, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['estimations'],
    queryFn: () => estimationsApi.list(),
    refetchInterval: 8000,
  })

  const { data: datasets } = useQuery({
    queryKey: ['datasets'],
    queryFn: () => datasetsApi.list(1, 100),
  })

  const { data: dsInfo } = useQuery({
    queryKey: ['dataset', parseInt(datasetId)],
    queryFn: () => datasetsApi.get(parseInt(datasetId)),
    enabled: !!datasetId && !isNaN(parseInt(datasetId)),
  })

  const createMutation = useMutation({
    mutationFn: () => estimationsApi.create({
      dataset_id: parseInt(datasetId),
      model_type: modelType,
      target_column: targetCol || undefined,
      feature_columns: featureCols ? featureCols.split(',').map(s => s.trim()).filter(Boolean) : undefined,
      config: modelType === 'time_series' ? { forecast_periods: parseInt(forecastPeriods) } :
              modelType === 'boq' ? {} : {},
    }),
    onSuccess: () => {
      toast.success('Estimation started!')
      setShowForm(false)
      qc.invalidateQueries({ queryKey: ['estimations'] })
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to start estimation'),
  })

  const schemaColumns = dsInfo?.schema_info?.map((c: any) => c.name) ?? []

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="section-title mb-0">Estimations</h1>
        <div className="flex gap-2">
          <button onClick={() => refetch()} className="btn-ghost py-1.5" disabled={isFetching}>
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} /> Refresh
          </button>
          <button onClick={() => setShowForm(!showForm)} className="btn-primary">
            <Plus size={14} /> New Estimation
          </button>
        </div>
      </div>

      {/* Create form */}
      {showForm && (
        <div className="card space-y-4 border-teal/30">
          <h3 className="text-sm font-semibold text-teal uppercase tracking-wide">New Estimation</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="label">Dataset</label>
              <select
                value={datasetId}
                onChange={e => setDatasetId(e.target.value)}
                className="input"
              >
                <option value="">Select dataset...</option>
                {datasets?.filter(d => ['parsed', 'cleaned'].includes(d.status)).map(d => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">Model Type</label>
              <select value={modelType} onChange={e => setModelType(e.target.value as EstimationModel)} className="input">
                {MODELS.map(m => (
                  <option key={m.value} value={m.value}>{m.label}</option>
                ))}
              </select>
              <p className="text-xs text-ink-300 mt-1">{MODELS.find(m => m.value === modelType)?.desc}</p>
            </div>

            {['regression', 'time_series'].includes(modelType) && (
              <div>
                <label className="label">Target Column</label>
                <select value={targetCol} onChange={e => setTargetCol(e.target.value)} className="input">
                  <option value="">Select column...</option>
                  {schemaColumns.map((c: string) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            )}

            {modelType === 'regression' && (
              <div>
                <label className="label">Feature Columns (comma-separated, blank = auto)</label>
                <input
                  type="text"
                  value={featureCols}
                  onChange={e => setFeatureCols(e.target.value)}
                  className="input"
                  placeholder="age, income, region (or leave blank)"
                />
              </div>
            )}

            {modelType === 'time_series' && (
              <div>
                <label className="label">Forecast Periods</label>
                <input
                  type="number"
                  value={forecastPeriods}
                  onChange={e => setForecastPeriods(e.target.value)}
                  className="input"
                  min={1} max={60}
                />
              </div>
            )}
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => createMutation.mutate()}
              disabled={createMutation.isPending || !datasetId}
              className="btn-primary"
            >
              {createMutation.isPending ? (
                <><Spinner className="w-4 h-4" /> Starting...</>
              ) : (
                <><TrendingUp size={14} /> Run Estimation</>
              )}
            </button>
            <button onClick={() => setShowForm(false)} className="btn-secondary">Cancel</button>
          </div>
        </div>
      )}

      {/* List */}
      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner className="w-8 h-8" /></div>
      ) : !estimations?.length ? (
        <div className="card text-center py-16">
          <TrendingUp size={40} className="mx-auto text-ink-500 mb-3" />
          <p className="text-ink-300">No estimations yet.</p>
        </div>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Dataset</th>
                <th>Model</th>
                <th>Target</th>
                <th>Status</th>
                <th>Progress</th>
                <th>Metrics</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {estimations.map(est => (
                <tr key={est.id}>
                  <td className="font-mono">#{est.id}</td>
                  <td>
                    <Link to={`/datasets/${est.dataset_id}`} className="text-azure hover:text-teal text-xs">
                      DS#{est.dataset_id}
                    </Link>
                  </td>
                  <td><span className="badge badge-azure">{est.model_type}</span></td>
                  <td className="font-mono text-xs">{est.target_column ?? '—'}</td>
                  <td><StatusBadge status={est.status} /></td>
                  <td>
                    {est.status === 'running' && (
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-24 bg-ink-600 rounded-full overflow-hidden">
                          <div className="h-full bg-azure rounded-full transition-all" style={{ width: `${est.progress}%` }} />
                        </div>
                        <span className="text-xs font-mono text-azure">{est.progress}%</span>
                      </div>
                    )}
                  </td>
                  <td className="text-xs font-mono">
                    {est.metrics ? (
                      <Link to={`/estimations/${est.id}`} className="text-teal hover:underline">
                        {est.metrics.r2 ? `R²=${est.metrics.r2}` :
                         est.metrics.columns_analyzed ? `${est.metrics.columns_analyzed} cols` :
                         est.metrics.line_items ? `${est.metrics.line_items} items` : 'View'}
                      </Link>
                    ) : '—'}
                  </td>
                  <td className="text-xs text-ink-300">
                    {formatDistanceToNow(new Date(est.created_at), { addSuffix: true })}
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
