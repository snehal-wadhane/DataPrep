import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { reportsApi } from '../services/api'
import toast from 'react-hot-toast'
import {
  ArrowLeft, Download, Database, Sparkles, LayoutList,
  AlertTriangle, BarChart2, Lightbulb, CheckCircle2, RefreshCw,
} from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import Spinner from '../components/Spinner'

// ── Section icon map ────────────────────────────────────────────────────────
const ICON_MAP: Record<string, React.ReactNode> = {
  database:  <Database   size={18} className="text-teal"   />,
  sparkles:  <Sparkles   size={18} className="text-gold"   />,
  columns:   <LayoutList size={18} className="text-azure"  />,
  alert:     <AlertTriangle size={18} className="text-crimson" />,
  check:     <CheckCircle2  size={18} className="text-teal"    />,
  chart:     <BarChart2  size={18} className="text-azure"  />,
  lightbulb: <Lightbulb size={18} className="text-gold"   />,
}

// ── Render inline **bold** markdown ─────────────────────────────────────────
function RichText({ text }: { text: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g)
  return (
    <span>
      {parts.map((part, i) =>
        i % 2 === 1
          ? <strong key={i} className="text-white font-semibold">{part}</strong>
          : <span key={i}>{part}</span>
      )}
    </span>
  )
}

// ── Story section card ───────────────────────────────────────────────────────
function StorySection({ section, index }: { section: any; index: number }) {
  const icon = ICON_MAP[section.icon] ?? <Database size={18} className="text-teal" />
  const paragraphs = (section.body as string).split('\n\n').filter(Boolean)

  const borderColor =
    section.icon === 'alert'    ? 'border-crimson/30' :
    section.icon === 'sparkles' ? 'border-gold/30'    :
    section.icon === 'chart'    ? 'border-azure/30'   :
    section.icon === 'lightbulb'? 'border-gold/30'    :
    'border-ink-600'

  return (
    <div className={`card ${borderColor} space-y-3`}>
      {/* Section header */}
      <div className="flex items-center gap-2">
        <span className="flex items-center justify-center w-7 h-7 rounded-full bg-ink-600 shrink-0">
          {icon}
        </span>
        <h3 className="text-sm font-semibold text-ink-100 uppercase tracking-wide">
          {section.title}
        </h3>
        <span className="ml-auto text-xs text-ink-400 font-mono">§{index + 1}</span>
      </div>

      {/* Body paragraphs */}
      <div className="space-y-2 text-sm text-ink-200 leading-relaxed">
        {paragraphs.map((para, i) => {
          // Numbered list items (e.g. "1. Something")
          const numbered = /^\d+\.\s/.test(para)
          if (numbered) {
            return (
              <div key={i} className="flex gap-2">
                <span className="text-teal font-mono shrink-0">{para.match(/^\d+/)?.[0]}.</span>
                <RichText text={para.replace(/^\d+\.\s/, '')} />
              </div>
            )
          }
          return (
            <p key={i}>
              <RichText text={para} />
            </p>
          )
        })}
      </div>
    </div>
  )
}

// ── Main page ────────────────────────────────────────────────────────────────
export default function ReportDetailPage() {
  const { id } = useParams<{ id: string }>()
  const reportId = parseInt(id!)
  const qc = useQueryClient()
  const [downloading, setDownloading] = useState<string | null>(null)

  const regenMutation = useMutation({
    mutationFn: () => reportsApi.regenerate(reportId),
    onSuccess: () => {
      toast.success('Regenerating report with latest formatting…')
      qc.invalidateQueries({ queryKey: ['report', reportId] })
    },
    onError: () => toast.error('Regeneration failed'),
  })

  const handleDownload = async (format: 'pdf' | 'docx' | 'pptx') => {
    setDownloading(format)
    try {
      await reportsApi.download(reportId, format, report?.title)
    } catch {
      toast.error(`Failed to download ${format.toUpperCase()}`)
    } finally {
      setDownloading(null)
    }
  }

  const { data: report, isLoading } = useQuery({
    queryKey: ['report', reportId],
    queryFn: () => reportsApi.get(reportId),
    refetchInterval: (data: any) =>
      data?.status && ['pending', 'generating'].includes(data.status) ? 3000 : false,
  })

  if (isLoading) return <div className="flex justify-center pt-20"><Spinner className="w-8 h-8" /></div>
  if (!report)  return <div className="text-crimson">Report not found</div>

  const sections: any[] = report.sections ?? []

  return (
    <div className="max-w-4xl space-y-6">

      {/* ── Header ── */}
      <div>
        <Link to="/reports" className="btn-ghost py-1 px-0 text-xs mb-2 inline-flex">
          <ArrowLeft size={13} /> Back to Reports
        </Link>
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="font-display text-2xl">{report.title}</h1>
          <StatusBadge status={report.status} />
        </div>
        <p className="text-ink-300 text-sm mt-1">
          Template: <span className="text-gold">{report.template}</span> ·
          Language: <span className="text-azure uppercase">{report.language}</span>
        </p>
      </div>

      {/* ── Generating spinner ── */}
      {['pending', 'generating'].includes(report.status) && (
        <div className="card border-azure/30 flex items-center gap-3">
          <Spinner />
          <div>
            <p className="text-azure text-sm font-medium">Building your data story…</p>
            <p className="text-ink-400 text-xs mt-0.5">Generating PDF · DOCX · PPTX and narrative</p>
          </div>
        </div>
      )}

      {/* ── Error ── */}
      {report.status === 'error' && (
        <div className="card border-crimson/30 bg-crimson/5 text-crimson text-sm">
          Error: {report.error_message}
        </div>
      )}

      {/* ── Downloads ── */}
      {report.status === 'done' && (
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-ink-300 uppercase tracking-wide">Download Report</h3>
            <button
              onClick={() => regenMutation.mutate()}
              disabled={regenMutation.isPending}
              className="btn-ghost py-1 text-xs flex items-center gap-1"
              title="Regenerate with latest formatting"
            >
              <RefreshCw size={12} className={regenMutation.isPending ? 'animate-spin' : ''} />
              Regenerate
            </button>
          </div>
          <div className="grid grid-cols-3 gap-3">
            {[
              { key: 'pdf'  as const, label: 'PDF',  accent: 'border-crimson/40 hover:border-crimson' },
              { key: 'docx' as const, label: 'DOCX', accent: 'border-azure/40 hover:border-azure'     },
              { key: 'pptx' as const, label: 'PPTX', accent: 'border-gold/40 hover:border-gold'       },
            ].map(({ key, label, accent }) => (
              <button
                key={key}
                onClick={() => handleDownload(key)}
                disabled={downloading === key}
                className={`card ${accent} flex flex-col items-center gap-2 py-5 cursor-pointer transition-colors group disabled:opacity-60 w-full`}
              >
                {downloading === key
                  ? <Spinner className="w-5 h-5" />
                  : <Download size={20} className="text-ink-400 group-hover:text-white transition-colors" />
                }
                <span className="text-sm font-mono font-bold">{label}</span>
                <span className="text-xs text-ink-400">
                  {downloading === key ? 'Downloading…' : 'Click to download'}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ── Data Story ── */}
      {sections.length > 0 && (
        <div className="space-y-4">
          {/* Story header */}
          <div className="flex items-center gap-2 border-b border-ink-600 pb-3">
            <Sparkles size={16} className="text-gold" />
            <h2 className="text-sm font-semibold text-ink-100 uppercase tracking-wider">
              Data Story
            </h2>
            <span className="ml-2 text-xs text-ink-400">{sections.length} sections</span>
          </div>

          {sections.map((sec, i) => (
            <StorySection key={i} section={sec} index={i} />
          ))}
        </div>
      )}

      {/* ── Fallback: raw narrative (old reports) ── */}
      {!sections.length && report.narrative && (
        <div className="card space-y-3">
          <div className="flex items-center gap-2">
            <Sparkles size={16} className="text-gold" />
            <h3 className="text-sm font-semibold text-ink-100 uppercase tracking-wide">Narrative</h3>
          </div>
          <div className="space-y-2 text-sm text-ink-200 leading-relaxed">
            {report.narrative.split('\n\n').map((para: string, i: number) => (
              <p key={i}><RichText text={para} /></p>
            ))}
          </div>
        </div>
      )}

      {/* ── Metadata ── */}
      <div className="card text-xs font-mono text-ink-400 space-y-1 border-ink-600">
        <p>Report ID: #{report.id}</p>
        <p>Dataset ID: #{report.dataset_id}</p>
        {report.estimation_id && <p>Estimation ID: #{report.estimation_id}</p>}
        <p>Created: {new Date(report.created_at).toLocaleString()}</p>
      </div>
    </div>
  )
}