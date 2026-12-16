import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  ArrowUpRight,
  Clock,
  Flame,
  MailCheck,
  ShieldAlert,
  Sparkles,
  Users,
} from 'lucide-react';
import { api } from '../services/api';
import type { OverviewResponse, PageKey } from '../types/api';
import {
  AlertBanner,
  Card,
  ScoreBadge,
  SkeletonBlock,
  SourceBadge,
  StatusBadge,
} from '../components/Badges';

const DIST_COLORS: Record<string, string> = {
  HOT: '#e11d48',
  WARM: '#d97706',
  COLD: '#64748b',
};

const SOURCE_COLORS = ['#db2777', '#4f46e5'];

export function OverviewPage({
  onSelectLead,
  onNavigate,
}: {
  onSelectLead: (leadId: string) => void;
  onNavigate: (page: PageKey) => void;
}) {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [sourceFilter, setSourceFilter] = useState('all');
  const [daysFilter, setDaysFilter] = useState(30);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getOverview({ source: sourceFilter, days: daysFilter })
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load overview');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sourceFilter, daysFilter]);

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonBlock key={i} className="h-28" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <SkeletonBlock className="h-72" />
          <SkeletonBlock className="h-72" />
        </div>
      </div>
    );
  }

  if (error) return <AlertBanner title="Overview unavailable" message={error} />;
  if (!data) return null;

  const { metrics } = data;

  const kpis = [
    {
      label: 'Total Leads',
      value: metrics.total_leads,
      sub: `${metrics.qualification_completeness_pct}% avg completeness`,
      icon: Users,
      accent: 'text-indigo-600 dark:text-indigo-400',
    },
    {
      label: 'Hot Leads',
      value: metrics.hot_leads,
      sub: `${metrics.warm_leads} Warm · ${metrics.cold_leads} Cold`,
      icon: Flame,
      accent: 'text-rose-600 dark:text-rose-400',
    },
    {
      label: 'Pending Human Reviews',
      value: metrics.pending_human_reviews,
      sub: `${metrics.open_failures} open error queue`,
      icon: ShieldAlert,
      accent: 'text-amber-600 dark:text-amber-400',
    },
    {
      label: 'Follow-ups Sent',
      value: metrics.followups_sent,
      sub: `Avg ${metrics.avg_workflow_latency_ms} ms pipeline latency`,
      icon: MailCheck,
      accent: 'text-emerald-600 dark:text-emerald-400',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Lead Intelligence Overview
          </h1>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            {data.synthetic_demo_notice}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="overview-source" className="visually-hidden">
            Filter by source
          </label>
          <select
            id="overview-source"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <option value="all">All Sources</option>
            <option value="instagram">Instagram</option>
            <option value="website">Website Form</option>
          </select>

          <label htmlFor="overview-days" className="visually-hidden">
            Filter by date range
          </label>
          <select
            id="overview-days"
            value={daysFilter}
            onChange={(e) => setDaysFilter(Number(e.target.value))}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>

          <button
            type="button"
            onClick={() => onNavigate('qualification')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Simulate Lead
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label} className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{kpi.label}</span>
                <Icon className={`h-4 w-4 ${kpi.accent}`} aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-slate-900 dark:text-slate-100">
                {kpi.value}
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{kpi.sub}</p>
            </Card>
          );
        })}
      </div>

      {/* Charts + Workflow Health */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Lead Score Distribution
          </h2>
          <p className="text-xs text-slate-500">Deterministic Hot / Warm / Cold split</p>
          <div className="mt-4 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.distribution} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {data.distribution.map((entry) => (
                    <Cell key={entry.category} fill={DIST_COLORS[entry.category] || '#64748b'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Lead Source Breakdown
          </h2>
          <p className="text-xs text-slate-500">Canonical ingestion across channels</p>
          <div className="mt-4 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.source_breakdown}
                  dataKey="count"
                  nameKey="source"
                  innerRadius={45}
                  outerRadius={72}
                  paddingAngle={4}
                >
                  {data.source_breakdown.map((entry, idx) => (
                    <Cell key={entry.source} fill={SOURCE_COLORS[idx % SOURCE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex justify-center gap-5 text-xs text-slate-600 dark:text-slate-300">
            {data.source_breakdown.map((s, idx) => (
              <span key={s.source} className="inline-flex items-center gap-1.5">
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: SOURCE_COLORS[idx % SOURCE_COLORS.length] }}
                />
                {s.source}: <strong className="tabular-nums">{s.count}</strong>
              </span>
            ))}
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              AI Qualification & Workflow Health
            </h2>
            <p className="text-xs text-slate-500">Real execution telemetry from backend runs</p>
            <div className="mt-4 space-y-3 text-xs">
              {[
                ['Completed Runs', data.workflow_health.completed, 'bg-emerald-500'],
                ['Handed Over to Human', data.workflow_health.handed_over, 'bg-amber-500'],
                ['Idempotent Skipped', data.workflow_health.duplicate_skipped, 'bg-indigo-500'],
                ['Failed / Error Queue', data.workflow_health.failed, 'bg-rose-500'],
              ].map(([label, val, dot]) => (
                <div key={String(label)} className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 text-slate-600 dark:text-slate-300">
                    <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
                    {label}
                  </span>
                  <span className="font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                    {val}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-4 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
            <div className="flex items-center justify-between text-slate-500">
              <span>Avg Calibrated Confidence</span>
              <span className="font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                {Math.round(metrics.avg_confidence * 100)}%
              </span>
            </div>
            <div className="mt-1 flex items-center justify-between text-slate-500">
              <span>Opted-out Protected</span>
              <span className="font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                {metrics.opted_out_leads}
              </span>
            </div>
          </div>
        </Card>
      </div>

      {/* Recent Leads & Activity */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Card className="overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Recent Leads</h2>
            <button
              type="button"
              onClick={() => onNavigate('leads')}
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
            >
              View all CRM leads <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <caption className="visually-hidden">Recent incoming leads</caption>
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:bg-slate-900">
                <tr>
                  <th scope="col" className="px-4 py-2.5">Lead</th>
                  <th scope="col" className="px-4 py-2.5">Source</th>
                  <th scope="col" className="px-4 py-2.5">Score</th>
                  <th scope="col" className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.recent_leads.map((lead) => (
                  <tr
                    key={lead.id}
                    className="cursor-pointer hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    onClick={() => onSelectLead(lead.id)}
                  >
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectLead(lead.id);
                        }}
                        className="text-left font-medium text-slate-900 hover:text-indigo-600 dark:text-slate-100"
                      >
                        {lead.name || lead.username || 'Unnamed Lead'}
                      </button>
                      <p className="text-[11px] text-slate-500">{lead.company || lead.email || '—'}</p>
                    </td>
                    <td className="px-4 py-3">
                      <SourceBadge source={lead.source} eventType={lead.source_event_type} />
                    </td>
                    <td className="px-4 py-3">
                      <ScoreBadge category={lead.score_category} score={lead.numerical_score} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={lead.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Recent Activity Timeline
            </h2>
            <Activity className="h-4 w-4 text-slate-400" aria-hidden="true" />
          </div>
          <div className="mt-4 space-y-3">
            {data.recent_activity.slice(0, 6).map((act) => (
              <div key={act.id} className="flex items-start gap-2.5 text-xs">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-slate-800 dark:text-slate-200">{act.event_type}</p>
                  <p className="truncate text-[11px] text-slate-500">
                    actor: {act.actor} · prompt {act.prompt_version}
                  </p>
                </div>
                <span className="inline-flex shrink-0 items-center gap-1 text-[11px] text-slate-400">
                  <Clock className="h-3 w-3" aria-hidden="true" />
                  {new Date(act.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
