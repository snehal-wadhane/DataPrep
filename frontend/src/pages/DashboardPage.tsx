import { useQuery } from '@tanstack/react-query'
import { analyticsApi } from '../services/api'
import { formatDistanceToNow } from 'date-fns'
import {
  AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts'
import { Database, AlertTriangle, FileText, Clock, TrendingUp, Zap } from 'lucide-react'
import Spinner from '../components/Spinner'
import StatusBadge from '../components/StatusBadge'

const COLORS = ['#ff5c5c', '#f5c842', '#4f9cf9', '#00d4aa']

export default function DashboardPage() {
  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: analyticsApi.dashboard,
    refetchInterval: 30_000,
  })
  const { data: trend } = useQuery({
    queryKey: ['quality-trend'],
    queryFn: analyticsApi.qualityTrend,
  })

  if (statsLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Spinner className="w-8 h-8" />
      </div>
    )
  }

  const kpis = [
    { label: 'Total Datasets', value: stats?.total_datasets ?? 0, icon: Database, color: 'text-azure' },
    { label: 'Today', value: stats?.datasets_today ?? 0, icon: Zap, color: 'text-teal' },
    { label: 'Avg Quality', value: `${stats?.avg_quality_score ?? 0}`, icon: TrendingUp, color: 'text-teal', suffix: '/100' },
    { label: 'Anomalies', value: stats?.total_anomalies ?? 0, icon: AlertTriangle, color: 'text-crimson' },
    { label: 'Pending Review', value: stats?.pending_review ?? 0, icon: Clock, color: 'text-gold' },
    { label: 'Reports', value: stats?.total_reports ?? 0, icon: FileText, color: 'text-azure' },
  ]

  const trendData = trend?.trend ?? []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="section-title">Dashboard</h1>
        <p className="text-ink-300 text-sm">
          {stats?.hours_saved} analyst hours saved estimated
        </p>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {kpis.map(({ label, value, icon: Icon, color, suffix }) => (
          <div key={label} className="stat-card">
            <div className="flex items-center justify-between mb-1">
              <span className="stat-label">{label}</span>
              <Icon size={14} className={color} />
            </div>
            <div className="stat-value">
              <span className={color}>{value}</span>
              {suffix && <span className="text-ink-300 text-sm font-mono">{suffix}</span>}
            </div>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Quality Trend */}
        <div className="card">
          <h3 className="text-sm font-semibold text-ink-200 mb-4 uppercase tracking-wide">Quality Score Trend</h3>
          {trendData.length === 0 ? (
            <div className="h-40 flex items-center justify-center text-ink-300 text-sm">
              No data yet — upload datasets to see trends
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={trendData}>
                <defs>
                  <linearGradient id="qGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#00d4aa" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#00d4aa" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2535" />
                <XAxis dataKey="name" tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: '#9ea3b0', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#1f2535', border: '1px solid #4f9cf9', borderRadius: 4 }}
                  labelStyle={{ color: '#fff' }}
                  itemStyle={{ color: '#00d4aa' }}
                />
                <Area type="monotone" dataKey="quality_score" stroke="#00d4aa" fill="url(#qGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Anomaly Breakdown */}
        <div className="card">
          <h3 className="text-sm font-semibold text-ink-200 mb-4 uppercase tracking-wide">Anomaly Breakdown</h3>
          {!stats?.anomaly_breakdown?.length ? (
            <div className="h-40 flex items-center justify-center text-ink-300 text-sm">
              No anomalies detected yet
            </div>
          ) : (
            <div className="flex gap-4 items-center">
              <ResponsiveContainer width="50%" height={160}>
                <PieChart>
                  <Pie
                    data={stats.anomaly_breakdown}
                    dataKey="count"
                    nameKey="type"
                    cx="50%"
                    cy="50%"
                    outerRadius={60}
                    strokeWidth={0}
                  >
                    {stats.anomaly_breakdown.map((_, i) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ background: '#1f2535', border: '1px solid #4f9cf9', borderRadius: 4 }}
                    itemStyle={{ color: '#fff' }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="flex-1 space-y-1.5">
                {stats.anomaly_breakdown.slice(0, 4).map((item, i) => (
                  <div key={item.type} className="flex items-center gap-2 text-xs">
                    <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                    <span className="text-ink-200 font-mono truncate">{item.type}</span>
                    <span className="ml-auto text-white font-mono">{item.count}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="card">
        <h3 className="text-sm font-semibold text-ink-200 mb-4 uppercase tracking-wide">Recent Activity</h3>
        {!stats?.recent_activity?.length ? (
          <p className="text-ink-300 text-sm">No activity yet.</p>
        ) : (
          <div className="space-y-0">
            {stats.recent_activity.map((item, i) => (
              <div key={i} className="flex items-center gap-4 py-2.5 border-b border-ink-700 last:border-0">
                <div className="w-8 h-8 rounded bg-ink-600 flex items-center justify-center flex-shrink-0">
                  <Database size={12} className="text-azure" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{item.dataset_name}</p>
                  <StatusBadge status={item.action} />
                </div>
                <span className="text-xs text-ink-300 font-mono flex-shrink-0">
                  {formatDistanceToNow(new Date(item.timestamp), { addSuffix: true })}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
