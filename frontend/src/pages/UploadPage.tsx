import { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { useNavigate } from 'react-router-dom'
import { datasetsApi, imageProcessingApi } from '../services/api'
import toast from 'react-hot-toast'
import { Upload, X, CheckCircle, AlertCircle, File, Archive, Image } from 'lucide-react'
import clsx from 'clsx'

const ACCEPTED = {
  'text/csv': ['.csv', '.tsv'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
  'application/vnd.ms-excel': ['.xls'],
  'application/json': ['.json', '.jsonl'],
  'application/xml': ['.xml'],
  'text/xml': ['.xml'],
  'application/x-yaml': ['.yaml', '.yml'],
  'text/plain': ['.txt'],
  'application/pdf': ['.pdf'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'image/png': ['.png'],
  'image/jpeg': ['.jpg', '.jpeg'],
  'image/tiff': ['.tiff', '.tif'],
  'image/bmp': ['.bmp'],
  'image/webp': ['.webp'],
  'application/zip': ['.zip'],
  'application/x-zip-compressed': ['.zip'],
}

const IMAGE_EXTS = new Set(['.png', '.jpg', '.jpeg', '.tiff', '.tif', '.bmp', '.webp'])
const ZIP_EXTS   = new Set(['.zip'])

interface FileItem {
  file: File
  id: string
  progress: number
  status: 'queued' | 'uploading' | 'done' | 'error'
  error?: string
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function fileExt(name: string) {
  return name.includes('.') ? `.${name.split('.').pop()!.toLowerCase()}` : ''
}

function FileIcon({ name }: { name: string }) {
  const ext = fileExt(name)
  if (ZIP_EXTS.has(ext)) return <Archive size={14} className="text-gold" />
  if (IMAGE_EXTS.has(ext)) return <Image size={14} className="text-teal" />
  return <File size={14} className="text-azure" />
}

function FileHint({ name }: { name: string }) {
  const ext = fileExt(name)
  if (ZIP_EXTS.has(ext)) {
    return (
      <span className="text-[10px] text-gold font-mono ml-1">
        ZIP — will extract &amp; process each file inside
      </span>
    )
  }
  if (IMAGE_EXTS.has(ext)) {
    return (
      <span className="text-[10px] text-teal font-mono ml-1">
        image — full processing pipeline runs automatically
      </span>
    )
  }
  return null
}

export default function UploadPage() {
  const [files, setFiles] = useState<FileItem[]>([])
  const [uploading, setUploading] = useState(false)
  const navigate = useNavigate()

  const onDrop = useCallback((accepted: File[]) => {
    const items: FileItem[] = accepted.map(f => ({
      file: f,
      id: `${f.name}-${Date.now()}-${Math.random()}`,
      progress: 0,
      status: 'queued',
    }))
    setFiles(prev => [...prev, ...items])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED,
    maxSize: 100 * 1024 * 1024,
    multiple: true,
  })

  const removeFile = (id: string) => {
    setFiles(prev => prev.filter(f => f.id !== id))
  }

  const handleUpload = async () => {
    const queued = files.filter(f => f.status === 'queued')
    if (!queued.length) return

    setUploading(true)
    setFiles(prev => prev.map(f =>
      f.status === 'queued' ? { ...f, status: 'uploading', progress: 0 } : f
    ))

    try {
      const uploaded = await datasetsApi.upload(
        queued.map(f => f.file),
        (pct) => {
          setFiles(prev => prev.map(f =>
            f.status === 'uploading' ? { ...f, progress: pct } : f
          ))
        }
      )

      setFiles(prev => prev.map(f =>
        f.status === 'uploading' ? { ...f, status: 'done', progress: 100 } : f
      ))

      // Auto-trigger image processing for uploaded image datasets
      const imageDatasets = uploaded.filter(ds => ds.file_type === 'image')
      for (const ds of imageDatasets) {
        try {
          await imageProcessingApi.create(ds.id)
        } catch (_) {
          // silent — processing runs in background
        }
      }

      const zipCount = queued.filter(f => fileExt(f.file.name) === '.zip').length
      const imgCount = imageDatasets.length
      const msg = zipCount > 0
        ? `Uploaded! ZIP files are being extracted and processed in the background.`
        : imgCount > 0
          ? `${queued.length} file(s) uploaded — image processing started automatically.`
          : `${queued.length} file(s) uploaded — processing in background...`
      toast.success(msg)
      setTimeout(() => navigate('/datasets'), 1500)
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Upload failed'
      setFiles(prev => prev.map(f =>
        f.status === 'uploading' ? { ...f, status: 'error', error: msg } : f
      ))
      toast.error(msg)
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <h1 className="section-title">Upload Data</h1>

      {/* Dropzone */}
      <div
        {...getRootProps()}
        className={clsx(
          'border-2 border-dashed rounded p-10 text-center cursor-pointer transition-colors',
          isDragActive
            ? 'border-teal bg-teal/5 text-teal'
            : 'border-ink-500 hover:border-teal/50 hover:bg-ink-700/50 text-ink-300'
        )}
      >
        <input {...getInputProps()} />
        <Upload size={36} className="mx-auto mb-3 opacity-60" />
        <p className="font-semibold text-base">
          {isDragActive ? 'Drop files here...' : 'Drag & drop files here, or click to select'}
        </p>
        <p className="text-xs mt-2 font-mono">
          CSV, Excel, JSON, XML, YAML, PDF, TXT, DOCX, Images, ZIP — up to 100MB each
        </p>
      </div>

      {/* File list */}
      {files.length > 0 && (
        <div className="space-y-2">
          {files.map(({ id, file, status, progress, error }) => (
            <div key={id} className="card flex items-center gap-3">
              <div className="w-8 h-8 rounded bg-ink-600 flex items-center justify-center flex-shrink-0">
                <FileIcon name={file.name} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium truncate">{file.name}</span>
                  <span className="text-xs text-ink-300 font-mono flex-shrink-0">{formatBytes(file.size)}</span>
                </div>
                <FileHint name={file.name} />
                {status === 'uploading' && (
                  <div className="mt-1 h-1 bg-ink-600 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-teal transition-all duration-200 rounded-full"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                )}
                {status === 'error' && (
                  <p className="text-xs text-crimson mt-0.5 flex items-center gap-1">
                    <AlertCircle size={10} /> {error}
                  </p>
                )}
              </div>
              {status === 'done' && <CheckCircle size={16} className="text-teal flex-shrink-0" />}
              {status === 'queued' && (
                <button onClick={() => removeFile(id)} className="text-ink-300 hover:text-crimson flex-shrink-0">
                  <X size={14} />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={handleUpload}
          disabled={uploading || !files.some(f => f.status === 'queued')}
          className="btn-primary"
        >
          {uploading ? (
            <span className="flex items-center gap-2">
              <span className="w-4 h-4 border-2 border-ink-800 border-t-transparent rounded-full animate-spin" />
              Uploading...
            </span>
          ) : (
            <span className="flex items-center gap-2">
              <Upload size={14} /> Upload {files.filter(f => f.status === 'queued').length} File(s)
            </span>
          )}
        </button>
        <button
          onClick={() => setFiles([])}
          disabled={uploading}
          className="btn-secondary"
        >
          Clear All
        </button>
      </div>

      {/* Format guide */}
      <div className="card text-xs text-ink-300 space-y-1 font-mono">
        <p className="text-ink-200 font-sans font-semibold text-sm mb-2">Supported Formats</p>
        <p>Structured: CSV, TSV, Excel (.xlsx, .xls)</p>
        <p>Semi-structured: JSON, JSONL, XML, YAML</p>
        <p>Unstructured: PDF, TXT, DOCX</p>
        <p className="flex items-center gap-1">
          <span className="text-teal">Images:</span> PNG, JPG, TIFF, BMP, WEBP
          <span className="text-ink-400">— full processing pipeline runs automatically</span>
        </p>
        <p className="flex items-center gap-1">
          <span className="text-gold">Bulk (ZIP):</span> Drop a .zip with images/files inside
          <span className="text-ink-400">— auto-extracted &amp; processed</span>
        </p>
        <p className="text-teal mt-1">Auto-detection · Auto-cleaning · Anomaly detection</p>
      </div>
    </div>
  )
}
