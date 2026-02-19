import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { datasetsApi } from '../services/api'
import { formatDistanceToNow } from 'date-fns'
import { Plus, Database, RefreshCw, Download } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import QualityScore from '../components/QualityScore'
import Spinner from '../components/Spinner'
import type { Dataset } from '../types'

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const FILE_TYPE_COLORS: Record<string, string> = {
  csv: 'text-teal', excel: 'text-teal', json: 'text-azure', jsonl: 'text-azure',
  xml: 'text-gold', yaml: 'text-gold', pdf: 'text-crimson', txt: 'text-ink-200',
  docx: 'text-azure', image: 'text-gold',
}

export default function DatasetsPage() {
  const [page, setPage] = useState(1)

  const { data: datasets, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['datasets', page],
    queryFn: () => datasetsApi.list(page),
    refetchInterval: 10_000,
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="section-title mb-0">Datasets</h1>
        <div className="flex gap-2">
          <button
            onClick={() => refetch()}
            className="btn-ghost py-1.5"
            disabled={isFetching}
          >
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
            Refresh
          </button>
          <Link to="/datasets/upload" className="btn-primary">
            <Plus size={14} /> Upload
          </Link>
        </div>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center h-40">
          <Spinner className="w-8 h-8" />
        </div>
      ) : !datasets?.length ? (
        <div className="card text-center py-16">
          <Database size={40} className="mx-auto text-ink-500 mb-3" />
          <p className="text-ink-300">No datasets yet.</p>
          <Link to="/datasets/upload" className="btn-primary mt-4 inline-flex">
            <Plus size={14} /> Upload your first dataset
          </Link>
        </div>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Size</th>
                <th>Rows</th>
                <th>Cols</th>
                <th>Quality</th>
                <th>Status</th>
                <th>Created</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {datasets.map((ds: Dataset) => (
                <tr key={ds.id} className="cursor-pointer group">
                  <td>
                    <Link
                      to={`/datasets/${ds.id}`}
                      className="text-azure hover:text-teal font-medium transition-colors"
                    >
                      {ds.name}
                    </Link>
                    <div className="text-xs text-ink-300">{ds.original_filename}</div>
                  </td>
                  <td>
                    <span className={`font-mono text-xs uppercase ${FILE_TYPE_COLORS[ds.file_type] || 'text-ink-200'}`}>
                      {ds.file_type}
                    </span>
                  </td>
                  <td className="font-mono text-xs">{formatBytes(ds.file_size)}</td>
                  <td className="font-mono">{ds.row_count?.toLocaleString() ?? '—'}</td>
                  <td className="font-mono">{ds.column_count ?? '—'}</td>
                  <td><QualityScore score={ds.quality_score} size="sm" /></td>
                  <td><StatusBadge status={ds.status} /></td>
                  <td className="text-xs text-ink-300">
                    {formatDistanceToNow(new Date(ds.created_at), { addSuffix: true })}
                  </td>
                  <td>
                    {ds.status === 'cleaned' && (
                      <button
                        onClick={() => datasetsApi.download(ds.id, 'cleaned', ds.name)}
                        className="btn-ghost py-1 px-2 text-teal hover:text-teal"
                        title="Download cleaned CSV"
                      >
                        <Download size={13} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {datasets && datasets.length === 20 && (
        <div className="flex gap-2">
          <button
            onClick={() => setPage(p => Math.max(1, p - 1))}
            disabled={page === 1}
            className="btn-secondary py-1.5 text-xs"
          >
            Previous
          </button>
          <span className="flex items-center text-xs text-ink-300 font-mono">Page {page}</span>
          <button
            onClick={() => setPage(p => p + 1)}
            className="btn-secondary py-1.5 text-xs"
          >
            Next
          </button>
        </div>
      )}
    </div>
  )
}
