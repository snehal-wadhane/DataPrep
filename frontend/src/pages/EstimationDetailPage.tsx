import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { estimationsApi } from '../services/api'
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend, AreaChart, Area
} from 'recharts'
import { ArrowLeft } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import Spinner from '../components/Spinner'

export default function EstimationDetailPage() {
  const { id } = useParams<{ id: string }>()
  const estId = parseInt(id!)

  const { data: est, isLoading } = useQuery({
    queryKey: ['estimation', estId],
    queryFn: () => estimationsApi.get(estId),
    refetchInterval: (data) => data?.status === 'running' ? 3000 : false,
  })

  if (isLoading) return <div className="flex justify-center pt-20"><Spinner className="w-8 h-8" /></div>
  if (!est) return <div className="text-crimson">Estimation not found</div>

  return (
    <div className="space-y-6">
      <div>
        <Link to="/estimations" className="btn-ghost py-1 px-0 text-xs mb-2 inline-flex">
          <ArrowLeft size={13} /> Back
        </Link>
        <div className="flex items-center gap-3">
          <h1 className="font-display text-2xl">Estimation #{est.id}</h1>
          <StatusBadge status={est.status} />
          <span className="badge badge-azure">{est.model_type}</span>
        </div>
        {est.summary && <p className="text-ink-300 text-sm font-mono mt-1">{est.summary}</p>}
      </div>

      {est.status === 'running' && (
        <div className="card border-azure/30 flex items-center gap-3">
          <Spinner />
          <div className="flex-1">
            <p className="text-azure text-sm">Running estimation... {est.progress}%</p>
            <div className="mt-1.5 h-1.5 bg-ink-600 rounded-full overflow-hidden">
              <div className="h-full bg-azure transition-all rounded-full" style={{ width: `${est.progress}%` }} />
            </div>
          </div>
        </div>
      )}

      {est.status === 'error' && (
        <div className="card border-crimson/30 bg-crimson/5 text-crimson text-sm">
          Error: {est.error_message}
        </div>
      )}

      {est.status === 'done' && est.metrics && (
        <>
          {/* Metrics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {Object.entries(est.metrics).map(([k, v]) => (
              <div key={k} className="stat-card">
                <span className="stat-label">{k.toUpperCase().replace('_', ' ')}</span>
                <span className="stat-value text-xl text-teal font-mono">{typeof v === 'number' ? v.toFixed(4) : String(v)}</span>
              </div>
            ))}
          </div>

          {/* Scenario Analysis */}
          {est.scenario_analysis && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Scenario Analysis</h3>
              <div className="grid grid-cols-3 gap-4">
                {[
                  { key: 'pessimistic', color: 'text-crimson', label: 'Pessimistic (−20%)' },
                  { key: 'base',        color: 'text-teal',    label: 'Base Case' },
                  { key: 'optimistic',  color: 'text-gold',    label: 'Optimistic (+20%)' },
                ].map(({ key, color, label }) => (
                  <div key={key} className="text-center">
                    <p className="text-xs text-ink-300 mb-1">{label}</p>
                    <p className={`text-2xl font-mono font-bold ${color}`}>
                      {(est.scenario_analysis![key as keyof typeof est.scenario_analysis] as number)?.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Regression: Actual vs Predicted */}
          {est.model_type === 'regression' && est.predictions && est.predictions.length > 0 && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Actual vs Predicted</h3>
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={est.predictions.slice(0, 50)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2535" />
                  <XAxis dataKey="index" tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: '#1f2535', border: '1px solid #4f9cf9', borderRadius: 4 }} />
                  <Legend />
                  <Line type="monotone" dataKey="actual" stroke="#4f9cf9" strokeWidth={2} dot={false} name="Actual" />
                  <Line type="monotone" dataKey="predicted" stroke="#00d4aa" strokeWidth={2} dot={false} name="Predicted" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Time Series: Forecast */}
          {est.model_type === 'time_series' && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Forecast</h3>
              {(() => {
                const hist = (est.charts_data?.historical as any[]) ?? []
                const fcast = (est.charts_data?.forecast as any[]) ?? []
                const combined = [
                  ...hist.map((h: any) => ({ index: h.index, historical: h.value })),
                  ...fcast.map((f: any) => ({ index: f.index, forecast: f.value, lower: f.lower, upper: f.upper })),
                ]
                return (
                  <ResponsiveContainer width="100%" height={250}>
                    <AreaChart data={combined}>
                      <defs>
                        <linearGradient id="fGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#4f9cf9" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="#4f9cf9" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f2535" />
                      <XAxis dataKey="index" tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                      <YAxis tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                      <Tooltip contentStyle={{ background: '#1f2535', border: '1px solid #4f9cf9', borderRadius: 4 }} />
                      <Line type="monotone" dataKey="historical" stroke="#00d4aa" strokeWidth={2} dot={false} name="Historical" connectNulls />
                      <Area type="monotone" dataKey="forecast" stroke="#4f9cf9" fill="url(#fGrad)" strokeWidth={2} name="Forecast" connectNulls />
                    </AreaChart>
                  </ResponsiveContainer>
                )
              })()}
            </div>
          )}

          {/* Feature Importance */}
          {est.feature_importance && Object.keys(est.feature_importance).length > 0 && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Feature Importance</h3>
              <ResponsiveContainer width="100%" height={Math.max(200, Object.keys(est.feature_importance).length * 28)}>
                <BarChart
                  data={Object.entries(est.feature_importance).slice(0, 15).map(([k, v]) => ({ name: k, importance: v }))}
                  layout="vertical"
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2535" />
                  <XAxis type="number" tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#9ea3b0', fontSize: 10 }} width={120} />
                  <Tooltip contentStyle={{ background: '#1f2535', border: '1px solid #4f9cf9', borderRadius: 4 }} />
                  <Bar dataKey="importance" fill="#00d4aa" radius={[0, 2, 2, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Statistical Analysis */}
          {est.model_type === 'statistical' && est.predictions && Array.isArray(est.predictions) && est.predictions.length > 0 && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Column Statistics</h3>
              <div className="table-wrapper overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      {Object.keys(est.predictions[0] as object).map(k => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(est.predictions as any[]).map((row: any, i: number) => (
                      <tr key={i}>
                        {Object.values(row).map((v: any, j: number) => (
                          <td key={j} className="font-mono text-xs">
                            {v === null || v === undefined ? '—' : typeof v === 'boolean' ? (v ? 'Yes' : 'No') : typeof v === 'number' ? v.toFixed(4) : String(v)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* BOQ Items */}
          {est.model_type === 'boq' && est.predictions && (
            <div className="card">
              <h3 className="text-sm font-semibold text-ink-200 uppercase tracking-wide mb-4">Bill of Quantities</h3>
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th><th>Description</th><th>Qty</th><th>Unit Rate</th><th>Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(est.predictions as any[]).map((item: any) => (
                      <tr key={item.item}>
                        <td className="font-mono">{item.item}</td>
                        <td>{item.description}</td>
                        <td className="font-mono">{item.qty}</td>
                        <td className="font-mono">₹{item.unit_rate?.toLocaleString()}</td>
                        <td className="font-mono text-teal">₹{item.amount?.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {est.metrics && (
                <div className="mt-4 flex gap-4 text-sm font-mono">
                  <span>Base: ₹{est.metrics.base_total?.toLocaleString()}</span>
                  <span className="text-gold">+ Contingency + Overhead</span>
                  <span className="text-teal font-bold">Grand Total: ₹{est.scenario_analysis?.base?.toLocaleString()}</span>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}
