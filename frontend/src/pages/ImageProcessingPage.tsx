import { useState, useEffect, useCallback } from 'react'
import {
  ScanSearch, Play, Trash2, Download, ChevronDown, ChevronUp,
  RefreshCw, AlertCircle, CheckCircle, Clock, Loader2, Image as ImageIcon
} from 'lucide-react'
import { datasetsApi, imageProcessingApi } from '../services/api'
import type { Dataset, ImageJob, PipelineConfig, StageResult } from '../types'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell
} from 'recharts'

// ── Defaults ──────────────────────────────────────────────────────────────────
const DEFAULT_CONFIG: PipelineConfig = {
  resize_width: 224,
  resize_height: 224,
  noise_method: 'gaussian',
  noise_kernel: 5,
  color_space: 'rgb',
  segmentation_method: 'otsu',
  features: ['pixel', 'color_histogram', 'statistical'],
  detect_faces: true,
  detect_contours: true,
  dominant_colors: true,
}

// ── Status badge ──────────────────────────────────────────────────────────────
function StatusBadge({ status }: { status: ImageJob['status'] }) {
  const map = {
    pending:  { cls: 'bg-gold/10 text-gold border-gold/20',   icon: <Clock size={12}/>,    label: 'Pending'  },
    running:  { cls: 'bg-azure/10 text-azure border-azure/20', icon: <Loader2 size={12} className="animate-spin"/>, label: 'Running' },
    done:     { cls: 'bg-teal/10 text-teal border-teal/20',   icon: <CheckCircle size={12}/>, label: 'Done'  },
    error:    { cls: 'bg-crimson/10 text-crimson border-crimson/20', icon: <AlertCircle size={12}/>, label: 'Error' },
  }
  const { cls, icon, label } = map[status] ?? map.pending
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs border font-medium ${cls}`}>
      {icon}{label}
    </span>
  )
}

// ── Progress bar ──────────────────────────────────────────────────────────────
function ProgressBar({ value }: { value: number }) {
  return (
    <div className="w-full h-1.5 bg-ink-600 rounded-full overflow-hidden">
      <div
        className="h-full bg-teal rounded-full transition-all duration-500"
        style={{ width: `${value}%` }}
      />
    </div>
  )
}

// ── Stage card ────────────────────────────────────────────────────────────────
function StageCard({ title, result }: { title: string; result?: StageResult }) {
  if (!result) return (
    <div className="card p-3 text-xs text-ink-300 italic">No data for {title}</div>
  )
  const statusColour = result.status === 'done' ? 'text-teal' : result.status === 'error' ? 'text-crimson' : 'text-gold'
  return (
    <div className="card p-3 space-y-1">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-ink-200">{title}</span>
        <span className={`text-xs font-mono capitalize ${statusColour}`}>{result.status}</span>
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-0.5">
        {Object.entries(result.stats || {}).map(([k, v]) => (
          <div key={k} className="flex justify-between text-xs text-ink-300">
            <span className="capitalize">{k.replace(/_/g, ' ')}</span>
            <span className="font-mono text-ink-100">{String(v)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Previews tab ──────────────────────────────────────────────────────────────
function PreviewsTab({ stages }: { stages: ImageJob['stage_results'] }) {
  if (!stages) return <p className="text-sm text-ink-300">No preview data available.</p>
  const items = [
    { label: 'Original',     b64: stages.acquisition?.preview },
    { label: 'Preprocessed', b64: stages.preprocessing?.preview },
    { label: 'Segmentation Mask', b64: stages.segmentation?.mask_preview },
    { label: 'Edge Map',     b64: stages.segmentation?.edge_preview },
  ].filter(x => x.b64)
  if (!items.length) return <p className="text-sm text-ink-300">No previews generated.</p>
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {items.map(({ label, b64 }) => (
        <div key={label} className="space-y-1">
          <p className="text-xs text-ink-300 text-center">{label}</p>
          <img
            src={`data:image/png;base64,${b64}`}
            alt={label}
            className="w-full rounded border border-ink-600 object-contain bg-ink-800"
          />
        </div>
      ))}
    </div>
  )
}

// ── Features tab ──────────────────────────────────────────────────────────────
function FeaturesTab({ stages }: { stages: ImageJob['stage_results'] }) {
  const feat = stages?.features
  if (!feat) return <p className="text-sm text-ink-300">No feature data.</p>

  const histData = feat.histogram_data || {}
  const statsData = feat.stats_data || {}

  const COLOURS: Record<string, string> = { r: '#ff5c5c', g: '#00d4aa', b: '#4f9cf9', gray: '#aaa' }

  return (
    <div className="space-y-4">
      {/* Histograms */}
      {Object.entries(histData).map(([ch, bins]) => {
        const data = bins.map((v, i) => ({ bin: i, value: v }))
        return (
          <div key={ch}>
            <p className="text-xs text-ink-300 mb-1 uppercase font-mono">Channel: {ch}</p>
            <ResponsiveContainer width="100%" height={80}>
              <BarChart data={data} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                <XAxis dataKey="bin" tick={false} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip formatter={(v: number) => v.toFixed(4)} />
                <Bar dataKey="value">
                  {data.map((_, i) => <Cell key={i} fill={COLOURS[ch] ?? '#00d4aa'} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )
      })}

      {/* Statistical moments */}
      {Object.keys(statsData).length > 0 && (
        <div>
          <p className="text-xs text-ink-300 mb-2 uppercase font-mono">Statistical Moments</p>
          <table className="w-full text-xs text-ink-100">
            <thead>
              <tr className="border-b border-ink-600">
                <th className="text-left py-1 font-semibold text-ink-300">Channel</th>
                <th className="text-right py-1 font-semibold text-ink-300">Mean</th>
                <th className="text-right py-1 font-semibold text-ink-300">Std</th>
                <th className="text-right py-1 font-semibold text-ink-300">Skew</th>
                <th className="text-right py-1 font-semibold text-ink-300">Kurt</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(statsData).map(([ch, s]) => (
                <tr key={ch} className="border-b border-ink-600/40">
                  <td className="py-1 capitalize">{ch}</td>
                  <td className="text-right font-mono">{s.mean}</td>
                  <td className="text-right font-mono">{s.std}</td>
                  <td className="text-right font-mono">{s.skew}</td>
                  <td className="text-right font-mono">{s.kurtosis}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Detection tab ─────────────────────────────────────────────────────────────
function DetectionTab({ stages }: { stages: ImageJob['stage_results'] }) {
  const det = stages?.detection
  if (!det || det.status === 'skipped') return <p className="text-sm text-ink-300">Detection skipped or not run.</p>

  const faces = (det.stats as Record<string, unknown>)?.face_count ?? det.contours?.length
  const domColours = (det as unknown as { dominant_colours?: { hex: string; rgb: number[]; pct: number }[] }).dominant_colours
  const contours = det.contours

  return (
    <div className="space-y-4">
      {/* Faces */}
      <div className="card p-3">
        <p className="text-xs text-ink-300 uppercase font-mono mb-1">Face Detection</p>
        <p className="text-2xl font-display text-teal">{String((det.stats as Record<string, number>).face_count ?? 0)}</p>
        <p className="text-xs text-ink-300">faces detected</p>
      </div>

      {/* Dominant colours */}
      {domColours && domColours.length > 0 && (
        <div>
          <p className="text-xs text-ink-300 uppercase font-mono mb-2">Dominant Colours</p>
          <div className="flex gap-2 flex-wrap">
            {domColours.map((c, i) => (
              <div key={i} className="flex flex-col items-center gap-1">
                <div
                  className="w-10 h-10 rounded border border-ink-600"
                  style={{ backgroundColor: c.hex }}
                  title={`RGB(${c.rgb.join(', ')})`}
                />
                <span className="text-xs font-mono text-ink-300">{c.pct}%</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Contours */}
      {contours && contours.length > 0 && (
        <div>
          <p className="text-xs text-ink-300 uppercase font-mono mb-2">Contours (top 10)</p>
          <table className="w-full text-xs text-ink-100">
            <thead>
              <tr className="border-b border-ink-600">
                <th className="text-left py-1 text-ink-300">#</th>
                <th className="text-right py-1 text-ink-300">Area</th>
                <th className="text-right py-1 text-ink-300">Bounding Box</th>
              </tr>
            </thead>
            <tbody>
              {contours.map((c, i) => (
                <tr key={i} className="border-b border-ink-600/40">
                  <td className="py-1">{i + 1}</td>
                  <td className="text-right font-mono">{c.area}</td>
                  <td className="text-right font-mono">[{c.bbox.join(', ')}]</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Job detail panel ──────────────────────────────────────────────────────────
type DetailTab = 'overview' | 'previews' | 'features' | 'detection' | 'export'

function JobDetailPanel({ job, datasets, onDelete }: {
  job: ImageJob
  datasets: Dataset[]
  onDelete: () => void
}) {
  const [activeTab, setActiveTab] = useState<DetailTab>('overview')
  const ds = datasets.find(d => d.id === job.dataset_id)
  const sr = job.stage_results

  const tabs: { id: DetailTab; label: string }[] = [
    { id: 'overview', label: 'Overview' },
    { id: 'previews', label: 'Previews' },
    { id: 'features', label: 'Features' },
    { id: 'detection', label: 'Detection' },
    { id: 'export', label: 'Export' },
  ]

  return (
    <div className="mt-2 border-t border-ink-600 pt-4 space-y-3">
      {/* Tabs */}
      <div className="flex gap-1 border-b border-ink-600 pb-2">
        {tabs.map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`px-3 py-1 text-xs rounded-t transition-colors ${
              activeTab === t.id
                ? 'bg-teal/10 text-teal border border-teal/20 border-b-0'
                : 'text-ink-300 hover:text-white'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
          <StageCard title="Acquisition"  result={sr?.acquisition} />
          <StageCard title="Preprocessing" result={sr?.preprocessing} />
          <StageCard title="Segmentation" result={sr?.segmentation} />
          <StageCard title="Features"     result={sr?.features} />
          <StageCard title="Detection"    result={sr?.detection} />
          <StageCard title="Post-process" result={sr?.postprocess} />
        </div>
      )}

      {activeTab === 'previews' && <PreviewsTab stages={sr} />}
      {activeTab === 'features' && <FeaturesTab stages={sr} />}
      {activeTab === 'detection' && <DetectionTab stages={sr} />}

      {activeTab === 'export' && (
        <div className="space-y-3">
          <p className="text-sm text-ink-200">
            Download the ML-ready feature CSV generated by the pipeline.
          </p>
          {job.status === 'done' && job.output_csv_path ? (
            <button
              onClick={() => imageProcessingApi.download(job.id, `image_features_${job.id}.csv`)}
              className="btn-primary flex items-center gap-2"
            >
              <Download size={14} /> Download Feature CSV
            </button>
          ) : (
            <p className="text-xs text-ink-300 italic">
              {job.status === 'running' ? 'Pipeline still running…' : 'No output CSV available.'}
            </p>
          )}
          {sr?.postprocess?.stats && (
            <div className="card p-3 text-xs space-y-1">
              {Object.entries(sr.postprocess.stats).map(([k, v]) => (
                <div key={k} className="flex justify-between text-ink-300">
                  <span className="capitalize">{k.replace(/_/g, ' ')}</span>
                  <span className="font-mono text-ink-100">{String(v)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Error */}
      {job.error_message && (
        <div className="text-xs text-crimson bg-crimson/10 border border-crimson/20 rounded p-2 font-mono">
          {job.error_message}
        </div>
      )}

      <button
        onClick={onDelete}
        className="btn-ghost text-crimson hover:text-crimson flex items-center gap-1 text-xs"
      >
        <Trash2 size={12} /> Delete Job
      </button>
    </div>
  )
}

// ── Config panel ──────────────────────────────────────────────────────────────
function ConfigPanel({
  datasets,
  onSubmit,
  submitting,
}: {
  datasets: Dataset[]
  onSubmit: (datasetId: number, cfg: PipelineConfig) => Promise<void>
  submitting: boolean
}) {
  const [datasetId, setDatasetId] = useState<number | null>(null)
  const [cfg, setCfg] = useState<PipelineConfig>({ ...DEFAULT_CONFIG })
  const [openSection, setOpenSection] = useState<string | null>('preprocessing')

  const toggleFeature = (f: string) => {
    setCfg(prev => ({
      ...prev,
      features: prev.features.includes(f)
        ? prev.features.filter(x => x !== f)
        : [...prev.features, f],
    }))
  }

  const handleSubmit = async () => {
    if (!datasetId) return
    await onSubmit(datasetId, cfg)
  }

  const SectionHeader = ({ id, label }: { id: string; label: string }) => (
    <button
      onClick={() => setOpenSection(openSection === id ? null : id)}
      className="w-full flex items-center justify-between px-3 py-2 bg-ink-600 rounded text-xs font-semibold uppercase tracking-wide text-ink-200 hover:text-white"
    >
      {label}
      {openSection === id ? <ChevronUp size={12}/> : <ChevronDown size={12}/>}
    </button>
  )

  return (
    <div className="space-y-3">
      {/* Dataset selector */}
      <div>
        <label className="block text-xs text-ink-300 mb-1">Image Dataset (cleaned)</label>
        <select
          value={datasetId ?? ''}
          onChange={e => setDatasetId(Number(e.target.value) || null)}
          className="input w-full text-sm"
        >
          <option value="">— Select dataset —</option>
          {datasets.map(d => (
            <option key={d.id} value={d.id}>
              #{d.id} — {d.name}
            </option>
          ))}
        </select>
      </div>

      {/* Preprocessing */}
      <SectionHeader id="preprocessing" label="Preprocessing" />
      {openSection === 'preprocessing' && (
        <div className="space-y-2 px-1">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs text-ink-300 mb-0.5">Width px</label>
              <input type="number" className="input w-full text-sm" value={cfg.resize_width}
                onChange={e => setCfg(p => ({ ...p, resize_width: Number(e.target.value) }))} />
            </div>
            <div>
              <label className="block text-xs text-ink-300 mb-0.5">Height px</label>
              <input type="number" className="input w-full text-sm" value={cfg.resize_height}
                onChange={e => setCfg(p => ({ ...p, resize_height: Number(e.target.value) }))} />
            </div>
          </div>
          <div>
            <label className="block text-xs text-ink-300 mb-0.5">Noise Removal</label>
            <select className="input w-full text-sm" value={cfg.noise_method}
              onChange={e => setCfg(p => ({ ...p, noise_method: e.target.value as PipelineConfig['noise_method'] }))}>
              <option value="none">None</option>
              <option value="gaussian">Gaussian</option>
              <option value="median">Median</option>
              <option value="bilateral">Bilateral</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-ink-300 mb-0.5">Kernel Size</label>
            <input type="number" className="input w-full text-sm" value={cfg.noise_kernel} min={3} step={2}
              onChange={e => setCfg(p => ({ ...p, noise_kernel: Number(e.target.value) }))} />
          </div>
          <div>
            <label className="block text-xs text-ink-300 mb-0.5">Color Space</label>
            <select className="input w-full text-sm" value={cfg.color_space}
              onChange={e => setCfg(p => ({ ...p, color_space: e.target.value as PipelineConfig['color_space'] }))}>
              <option value="rgb">RGB</option>
              <option value="grayscale">Grayscale</option>
              <option value="hsv">HSV</option>
              <option value="lab">LAB</option>
            </select>
          </div>
        </div>
      )}

      {/* Segmentation */}
      <SectionHeader id="segmentation" label="Segmentation" />
      {openSection === 'segmentation' && (
        <div className="space-y-2 px-1">
          <div>
            <label className="block text-xs text-ink-300 mb-0.5">Method</label>
            <select className="input w-full text-sm" value={cfg.segmentation_method}
              onChange={e => setCfg(p => ({ ...p, segmentation_method: e.target.value as PipelineConfig['segmentation_method'] }))}>
              <option value="otsu">Otsu Threshold</option>
              <option value="canny">Canny Edges</option>
              <option value="both">Both</option>
            </select>
          </div>
        </div>
      )}

      {/* Features */}
      <SectionHeader id="features" label="Feature Extraction" />
      {openSection === 'features' && (
        <div className="space-y-1 px-1">
          {[
            { id: 'pixel', label: 'Pixel Vector (flattened, normalised)' },
            { id: 'color_histogram', label: 'Color Histogram (32 bins/channel)' },
            { id: 'statistical', label: 'Statistical Moments (mean/std/skew/kurt)' },
            { id: 'hog', label: 'HOG (requires skimage)' },
            { id: 'lbp', label: 'LBP (requires skimage)' },
          ].map(f => (
            <label key={f.id} className="flex items-center gap-2 text-xs text-ink-200 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg.features.includes(f.id)}
                onChange={() => toggleFeature(f.id)}
                className="accent-teal"
              />
              {f.label}
            </label>
          ))}
        </div>
      )}

      {/* Detection */}
      <SectionHeader id="detection" label="Object Detection" />
      {openSection === 'detection' && (
        <div className="space-y-1 px-1">
          {[
            { key: 'detect_faces', label: 'Face Detection (Haar cascade)' },
            { key: 'detect_contours', label: 'Contour Analysis' },
            { key: 'dominant_colors', label: 'Dominant Colours (K-Means k=5)' },
          ].map(item => (
            <label key={item.key} className="flex items-center gap-2 text-xs text-ink-200 cursor-pointer">
              <input
                type="checkbox"
                checked={cfg[item.key as keyof PipelineConfig] as boolean}
                onChange={e => setCfg(p => ({ ...p, [item.key]: e.target.checked }))}
                className="accent-teal"
              />
              {item.label}
            </label>
          ))}
        </div>
      )}

      <button
        onClick={handleSubmit}
        disabled={!datasetId || submitting}
        className="btn-primary w-full flex items-center justify-center gap-2"
      >
        {submitting ? <Loader2 size={14} className="animate-spin"/> : <Play size={14}/>}
        {submitting ? 'Queuing…' : 'Run Pipeline'}
      </button>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function ImageProcessingPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [jobs, setJobs] = useState<ImageJob[]>([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [expandedJob, setExpandedJob] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadData = useCallback(async () => {
    try {
      const [allDatasets, allJobs] = await Promise.all([
        datasetsApi.list(1, 200),
        imageProcessingApi.list(),
      ])
      setDatasets(allDatasets.filter(d => d.file_type === 'image' && d.status === 'cleaned'))
      setJobs(allJobs)
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Failed to load data'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Poll while any job is pending/running
  useEffect(() => {
    const hasActive = jobs.some(j => j.status === 'pending' || j.status === 'running')
    if (!hasActive) return
    const timer = setInterval(async () => {
      try {
        const updated = await imageProcessingApi.list()
        setJobs(updated)
      } catch {
        // silently ignore poll errors
      }
    }, 3000)
    return () => clearInterval(timer)
  }, [jobs])

  const handleCreate = async (datasetId: number, cfg: PipelineConfig) => {
    setSubmitting(true)
    setError(null)
    try {
      const newJob = await imageProcessingApi.create(datasetId, cfg)
      setJobs(prev => [newJob, ...prev])
      setExpandedJob(newJob.id)
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Failed to create job'
      setError(msg)
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (jobId: number) => {
    try {
      await imageProcessingApi.delete(jobId)
      setJobs(prev => prev.filter(j => j.id !== jobId))
      if (expandedJob === jobId) setExpandedJob(null)
    } catch {
      setError('Failed to delete job')
    }
  }

  const datasetName = (id: number) => {
    const d = datasets.find(x => x.id === id)
    return d ? d.name : `Dataset #${id}`
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg bg-teal/10 border border-teal/20 flex items-center justify-center">
          <ScanSearch size={20} className="text-teal" />
        </div>
        <div>
          <h1 className="font-display text-xl text-white">Image Processing</h1>
          <p className="text-sm text-ink-300">Multi-stage CV pipeline — resize, denoise, segment, extract features</p>
        </div>
        <button onClick={loadData} className="btn-ghost ml-auto" title="Refresh">
          <RefreshCw size={14} />
        </button>
      </div>

      {error && (
        <div className="card p-3 border-crimson/30 bg-crimson/10 text-crimson text-sm flex items-center gap-2">
          <AlertCircle size={14} />
          {error}
          <button onClick={() => setError(null)} className="ml-auto text-xs underline">dismiss</button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* ── Config panel ─────────────────────────────────────────────────── */}
        <div className="card p-4 space-y-4 lg:col-span-1 self-start">
          <h2 className="font-display text-base text-white flex items-center gap-2">
            <ImageIcon size={14} className="text-teal" /> New Pipeline Job
          </h2>
          {datasets.length === 0 && !loading ? (
            <div className="text-xs text-ink-300 italic">
              No cleaned image datasets found. Upload and process an image file first.
            </div>
          ) : (
            <ConfigPanel datasets={datasets} onSubmit={handleCreate} submitting={submitting} />
          )}
        </div>

        {/* ── Jobs list ─────────────────────────────────────────────────────── */}
        <div className="lg:col-span-2 space-y-2">
          <h2 className="font-display text-base text-white">Jobs</h2>

          {loading ? (
            <div className="flex items-center gap-2 text-ink-300 text-sm">
              <Loader2 size={14} className="animate-spin" /> Loading…
            </div>
          ) : jobs.length === 0 ? (
            <div className="card p-6 text-center text-ink-300 text-sm">
              No image pipeline jobs yet. Select a dataset and run the pipeline.
            </div>
          ) : (
            <div className="space-y-2">
              {jobs.map(job => (
                <div key={job.id} className="card p-4">
                  {/* Row */}
                  <div
                    className="flex items-center gap-3 cursor-pointer"
                    onClick={() => setExpandedJob(expandedJob === job.id ? null : job.id)}
                  >
                    <span className="text-xs font-mono text-ink-300 w-8">#{job.id}</span>
                    <span className="flex-1 text-sm font-medium text-ink-100 truncate">
                      {datasetName(job.dataset_id)}
                    </span>
                    <StatusBadge status={job.status} />
                    {(job.status === 'running' || job.status === 'pending') && (
                      <div className="w-24">
                        <ProgressBar value={job.progress} />
                        <span className="text-xs text-ink-300 font-mono">{job.progress}%</span>
                      </div>
                    )}
                    <span className="text-xs text-ink-300 hidden sm:block">
                      {new Date(job.created_at).toLocaleString()}
                    </span>
                    {expandedJob === job.id
                      ? <ChevronUp size={14} className="text-ink-300" />
                      : <ChevronDown size={14} className="text-ink-300" />
                    }
                  </div>

                  {/* Expanded detail */}
                  {expandedJob === job.id && (
                    <JobDetailPanel
                      job={job}
                      datasets={datasets}
                      onDelete={() => handleDelete(job.id)}
                    />
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
