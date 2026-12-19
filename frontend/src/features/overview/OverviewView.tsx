import React from 'react'
import {
  Activity,
  AlertOctagon,
  ArrowUpRight,
  Building2,
  EyeOff,
  Globe2,
  Network,
  ShieldCheck,
  Store,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { SnapshotResponse } from '../../types'
import {
  BANK_COLOR_MAP,
  formatDwell,
  formatINR,
  formatIST,
  humanReason,
  riskColorHex,
} from '../../utils/format'
import { RiskBadge } from '../../components/RiskBadge'

interface Props {
  snapshot: SnapshotResponse
  scope: string
  onScopeChange: (scope: string) => void
  onInspectAccount: (accountId: string) => void
  onExploreNode: (accountId: string) => void
  onCompareAccounts: (left: string, right: string) => void
}

export const OverviewView: React.FC<Props> = ({
  snapshot,
  scope,
  onScopeChange,
  onInspectAccount,
  onExploreNode,
  onCompareAccounts,
}) => {
  const { metrics, score_distribution, activity_series, top_alerts, cases, hero_refs } = snapshot

  const heroMule = hero_refs.hero_account_id
  const heroMerch = hero_refs.hero_merchant_id

  return (
    <div className="space-y-5 p-5">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-50">
            Fraud Intelligence Overview
          </h1>
          <p className="mt-0.5 text-[12.5px] text-slate-400">
            Chronological risk posture under{' '}
            <span className={scope === 'shared' ? 'font-semibold text-sky-300' : 'font-semibold text-amber-300'}>
              {scope === 'shared' ? 'Shared Cross-Bank Visibility' : `${scope} Bank-Only Visibility`}
            </span>{' '}
            as of <span className="mono-num text-slate-300">{formatIST(snapshot.at)}</span>.
          </p>
        </div>
        {heroMule && heroMerch && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => onCompareAccounts(heroMule, heroMerch)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-teal-500/35 bg-teal-500/12 px-3 py-1.5 text-[12px] font-medium text-teal-200 hover:bg-teal-500/20 transition-colors"
            >
              <Store className="h-3.5 w-3.5" />
              <span>Compare Mule vs Merchant</span>
            </button>
            <button
              onClick={() => onExploreNode(heroMule)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/20 px-3 py-1.5 text-[12px] font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-sky-500/30 transition-colors"
            >
              <Network className="h-3.5 w-3.5" />
              <span>Open Hero Network</span>
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>

      {/* Bank-only blind spot banner */}
      {scope !== 'shared' && metrics.hidden_external_transactions > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500/20 text-amber-300">
              <EyeOff className="h-4 w-4" />
            </div>
            <div>
              <div className="text-[13px] font-semibold text-amber-200">
                Single-Bank Visibility Blind Spot Active ({scope})
              </div>
              <div className="text-[12px] text-amber-100/75">
                <span className="mono-num font-semibold text-amber-200">
                  {metrics.hidden_external_transactions.toLocaleString('en-IN')}
                </span>{' '}
                external-to-external transactions across other banks are hidden from {scope}. Multi-hop pass-through chains and cross-bank loops may appear fragmented.
              </div>
            </div>
          </div>
          <button
            onClick={() => onScopeChange('shared')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-[12px] font-semibold text-slate-950 hover:bg-sky-400 transition-colors"
          >
            <Globe2 className="h-3.5 w-3.5" />
            <span>Enable Shared View</span>
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="panel-card p-4">
          <div className="flex items-center justify-between text-[11.5px] font-medium text-slate-400">
            <span>Visible Transactions</span>
            <Activity className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="mono-num text-2xl font-bold text-slate-50">
              {metrics.visible_transactions.toLocaleString('en-IN')}
            </span>
            <span className="mono-num text-[11.5px] text-sky-300">
              {metrics.cross_bank_share_pct.toFixed(1)}% cross-bank
            </span>
          </div>
          <div className="mt-1.5 text-[11.5px] text-slate-400">
            Volume:{' '}
            <span className="mono-num font-medium text-slate-200">
              {formatINR(metrics.total_volume_paise, true)}
            </span>{' '}
            · {metrics.visible_accounts} accounts
          </div>
        </div>

        <div className="panel-card p-4">
          <div className="flex items-center justify-between text-[11.5px] font-medium text-slate-400">
            <span>High-Priority Accounts</span>
            <AlertOctagon className="h-4 w-4 text-red-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="mono-num text-2xl font-bold text-red-300">
              {metrics.high_risk_accounts}
            </span>
            <span className="mono-num text-[11.5px] text-amber-300">
              +{metrics.monitor_accounts} monitor
            </span>
          </div>
          <div className="mt-1.5 text-[11.5px] text-slate-400">
            Require ≥2 independent signal families to escalate
          </div>
        </div>

        <div className="panel-card p-4">
          <div className="flex items-center justify-between text-[11.5px] font-medium text-slate-400">
            <span>Active Incident Clusters</span>
            <Network className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="mono-num text-2xl font-bold text-slate-50">
              {metrics.active_cases}
            </span>
            <span className="text-[11.5px] text-indigo-300">
              connected components
            </span>
          </div>
          <div className="mt-1.5 text-[11.5px] text-slate-400">
            Grouped from monitor/high risk-evidence edges
          </div>
        </div>

        <div className="panel-card p-4">
          <div className="flex items-center justify-between text-[11.5px] font-medium text-slate-400">
            <span>Merchants Flagged High</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className={`mono-num text-2xl font-bold ${metrics.merchant_high_risk === 0 ? 'text-emerald-300' : 'text-amber-300'}`}>
              {metrics.merchant_high_risk}
            </span>
            <span className="mono-num text-[11.5px] text-slate-400">
              of {metrics.merchant_accounts} retail merchants
            </span>
          </div>
          <div className="mt-1.5 text-[11.5px] text-slate-400">
            Behavioral context offsets — never blind whitelisting
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="panel-card p-4 lg:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-[14px] font-semibold text-slate-100">
                Transaction Velocity & Cross-Bank Activity
              </h2>
              <p className="text-[11px] text-slate-400">
                Chronological counts visible in the selected bank scope across the 7-day simulation window
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="flex items-center gap-1.5 text-slate-300">
                <span className="h-2 w-2 rounded-full bg-sky-400" /> Total Tx
              </span>
              <span className="flex items-center gap-1.5 text-slate-300">
                <span className="h-2 w-2 rounded-full bg-indigo-400" /> Cross-Bank
              </span>
            </div>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={activity_series} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <defs>
                  <linearGradient id="txGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#38bdf8" stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id="cbGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#818cf8" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#818cf8" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fill: '#64748b', fontSize: 10 }}
                  axisLine={{ stroke: '#1f2d47' }}
                  tickLine={false}
                  interval={2}
                />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f1729',
                    border: '1px solid #2d4063',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="tx_count"
                  name="Total Tx"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  fill="url(#txGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="cross_bank_count"
                  name="Cross-Bank Tx"
                  stroke="#818cf8"
                  strokeWidth={1.75}
                  fill="url(#cbGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel-card p-4 lg:col-span-4">
          <div className="mb-3">
            <h2 className="text-[14px] font-semibold text-slate-100">Risk Score Distribution</h2>
            <p className="text-[11px] text-slate-400">
              Account count by explainable 0–100 risk index bucket
            </p>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={score_distribution} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                <XAxis
                  dataKey="bucket"
                  tick={{ fill: '#94a3b8', fontSize: 10 }}
                  axisLine={{ stroke: '#1f2d47' }}
                  tickLine={false}
                />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f1729',
                    border: '1px solid #2d4063',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" name="Accounts" radius={[5, 5, 0, 0]}>
                  {score_distribution.map((entry) => (
                    <Cell key={entry.bucket} fill={riskColorHex(entry.level)} fillOpacity={0.85} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Split: Investigation Queue & Active Clusters */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* Ranked Alert Queue */}
        <div className="panel-card overflow-hidden xl:col-span-8">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <div>
              <h2 className="text-[14px] font-semibold text-slate-100">
                Prioritized Investigation Queue
              </h2>
              <p className="text-[11px] text-slate-400">
                Ranked by risk index with transaction-backed reason codes. Click to inspect evidence.
              </p>
            </div>
            <span className="mono-num text-[11px] text-slate-400">
              Top {Math.min(top_alerts.length, 14)} alerts
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="bg-elevated/60 text-[10.5px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Account</th>
                  <th className="px-3 py-2.5 font-semibold">Bank</th>
                  <th className="px-3 py-2.5 font-semibold">Risk</th>
                  <th className="px-3 py-2.5 font-semibold">Outbound</th>
                  <th className="px-3 py-2.5 font-semibold">Dwell</th>
                  <th className="px-3 py-2.5 font-semibold">Top Signals</th>
                  <th className="px-3 py-2.5 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {top_alerts.slice(0, 14).map((a) => (
                  <tr
                    key={a.account_id}
                    onClick={() => onInspectAccount(a.account_id)}
                    className="cursor-pointer hover:bg-slate-800/45 transition-colors"
                  >
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-slate-100">{a.display_name}</div>
                      <div className="font-mono text-[10.5px] text-slate-400">
                        {a.account_id}
                        {a.account_type === 'merchant' && (
                          <span className="ml-1.5 rounded bg-teal-500/15 px-1 text-[9.5px] text-teal-300">
                            merchant
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2.5">
                      <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-slate-200">
                        <span
                          className="h-2 w-2 rounded-full"
                          style={{ backgroundColor: BANK_COLOR_MAP[a.bank_id] || '#94a3b8' }}
                        />
                        {a.bank_id}
                      </span>
                    </td>
                    <td className="px-3 py-2.5">
                      <RiskBadge level={a.level} score={a.score} compact />
                    </td>
                    <td className="px-3 py-2.5 mono-num text-slate-200">
                      {formatINR(a.out_amount_paise, true)}
                    </td>
                    <td className="px-3 py-2.5 mono-num text-slate-300">
                      {formatDwell(a.median_dwell_minutes)}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex flex-wrap gap-1 max-w-[240px]">
                        {a.reason_codes.slice(0, 2).map((rc) => (
                          <span
                            key={rc}
                            className="rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] text-slate-300 ring-1 ring-slate-700"
                          >
                            {humanReason(rc)}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          onExploreNode(a.account_id)
                        }}
                        className="rounded-md border border-line bg-elevated px-2 py-1 text-[10.5px] font-medium text-sky-300 hover:border-sky-500/45 hover:bg-sky-500/15 transition-colors"
                      >
                        Graph
                      </button>
                    </td>
                  </tr>
                ))}
                {top_alerts.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                      No accounts visible at this timestamp and scope.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Active Incident Clusters */}
        <div className="panel-card flex flex-col xl:col-span-4">
          <div className="border-b border-line px-4 py-3">
            <h2 className="text-[14px] font-semibold text-slate-100">Detected Network Clusters</h2>
            <p className="text-[11px] text-slate-400">
              Connected components linking elevated-risk accounts
            </p>
          </div>
          <div className="flex-1 space-y-2.5 p-3 overflow-y-auto max-h-[460px]">
            {cases.slice(0, 8).map((c) => (
              <div
                key={c.case_id}
                onClick={() => onExploreNode(c.primary_account_id)}
                className="cursor-pointer rounded-lg border border-line bg-surface/80 p-3 hover:border-sky-500/45 hover:bg-elevated/70 transition-all"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] font-semibold text-sky-300">
                      {c.case_id}
                    </span>
                    <RiskBadge level={c.level} score={c.max_score} compact />
                  </div>
                  <span className="mono-num text-[11px] text-slate-300">
                    {formatINR(c.total_amount_paise, true)}
                  </span>
                </div>
                <div className="mt-1.5 text-[12.5px] font-medium text-slate-100">
                  {c.primary_account_name}
                </div>
                <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                  <span>{c.member_account_ids.length} accounts · {c.tx_count} tx</span>
                  <div className="flex items-center gap-1">
                    {c.banks_involved.map((bid) => (
                      <span
                        key={bid}
                        className="inline-flex items-center gap-1 rounded bg-slate-800/90 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-300"
                      >
                        <Building2 className="h-2.5 w-2.5" style={{ color: BANK_COLOR_MAP[bid] }} />
                        {bid}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
            {cases.length === 0 && (
              <div className="py-8 text-center text-[12px] text-slate-400">
                No connected incident clusters at this timestamp.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
