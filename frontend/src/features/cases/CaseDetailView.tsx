import React, { useEffect, useMemo, useState } from 'react'
import {
  ArrowRight,
  Download,
  FileJson,
  FileSpreadsheet,
  Info,
  Network,
  Save,
  Scale,
  Search,
  CheckCircle2,
  AlertCircle,
  Store,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../../api/client'
import type {
  AccountDetailResponse,
  CompareResponse,
  ReviewStatus,
  ScenarioMeta,
  SnapshotResponse,
} from '../../types'
import {
  BANK_COLOR_MAP,
  formatDwell,
  formatINR,
  formatIST,
  humanReason,
} from '../../utils/format'
import { RiskBadge } from '../../components/RiskBadge'

interface Props {
  scenario: ScenarioMeta
  snapshot: SnapshotResponse | null
  at: string
  scope: string
  accountId: string
  onSelectAccount: (id: string) => void
  compareRightId: string | null
  onCompareRightChange: (id: string | null) => void
  initialMode?: 'detail' | 'compare'
  onExploreNode: (accountId: string) => void
  onNoteSaved: () => void
}

const SIGNAL_FAMILY_LABELS: Record<string, string> = {
  pass_through: 'Pass-Through (30)',
  network_structure: 'Network (25)',
  concentration: 'Concentration (20)',
  velocity: 'Velocity (15)',
  cross_bank: 'Cross-Bank (10)',
  merchant_context: 'Retail Offset (-20)',
}

export const CaseDetailView: React.FC<Props> = ({
  scenario,
  snapshot,
  at,
  scope,
  accountId,
  onSelectAccount,
  compareRightId,
  onCompareRightChange,
  initialMode = 'detail',
  onExploreNode,
  onNoteSaved,
}) => {
  const [subMode, setSubMode] = useState<'detail' | 'compare'>(initialMode)
  const [detail, setDetail] = useState<AccountDetailResponse | null>(null)
  const [compareData, setCompareData] = useState<CompareResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const [txFilter, setTxFilter] = useState<string>('')
  const [activeEvidenceTxs, setActiveEvidenceTxs] = useState<string[] | null>(null)

  // Persistent analyst review note state
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>('open')
  const [reviewNote, setReviewNote] = useState<string>('')
  const [savingNote, setSavingNote] = useState<boolean>(false)
  const [noteSavedMsg, setNoteSavedMsg] = useState<string | null>(null)

  const effRightId = compareRightId || scenario.hero_merchant_id || snapshot?.top_alerts[snapshot.top_alerts.length - 1]?.account_id || ''

  useEffect(() => {
    setSubMode(initialMode)
  }, [initialMode])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    if (subMode === 'detail') {
      api
        .getAccountDetail(accountId, scenario.scenario_id, at, scope)
        .then((res) => {
          if (!cancelled) {
            setDetail(res)
            setReviewStatus(res.assessment.review_status)
            setReviewNote(res.assessment.review_note || '')
            setActiveEvidenceTxs(null)
            setLoading(false)
          }
        })
        .catch((err) => {
          if (!cancelled) {
            setError(err instanceof Error ? err.message : 'Failed to load case')
            setLoading(false)
          }
        })
    } else if (effRightId) {
      api
        .compareAccounts(scenario.scenario_id, at, scope, accountId, effRightId)
        .then((res) => {
          if (!cancelled) {
            setCompareData(res)
            setLoading(false)
          }
        })
        .catch((err) => {
          if (!cancelled) {
            setError(err instanceof Error ? err.message : 'Failed to compare accounts')
            setLoading(false)
          }
        })
    }
    return () => {
      cancelled = true
    }
  }, [subMode, accountId, effRightId, scenario.scenario_id, at, scope])

  const filteredTxs = useMemo(() => {
    if (!detail) return []
    const q = txFilter.trim().toLowerCase()
    return detail.transactions.filter((tx) => {
      if (activeEvidenceTxs && !activeEvidenceTxs.includes(tx.transaction_id)) return false
      if (!q) return true
      return (
        tx.transaction_id.toLowerCase().includes(q) ||
        tx.sender_id.toLowerCase().includes(q) ||
        tx.receiver_id.toLowerCase().includes(q) ||
        (tx.memo || '').toLowerCase().includes(q)
      )
    })
  }, [detail, txFilter, activeEvidenceTxs])

  const compareChartData = useMemo(() => {
    if (!compareData) return []
    const fams = ['pass_through', 'network_structure', 'concentration', 'velocity', 'cross_bank', 'merchant_context']
    return fams.map((fam) => {
      const lPts = compareData.left.signals.find((s) => s.signal_family === fam)?.points ?? 0
      const rPts = compareData.right.signals.find((s) => s.signal_family === fam)?.points ?? 0
      return {
        family: SIGNAL_FAMILY_LABELS[fam] || fam,
        [compareData.left.account_id]: Number(lPts.toFixed(1)),
        [compareData.right.account_id]: Number(rPts.toFixed(1)),
      }
    })
  }, [compareData])

  const handleSaveNote = async () => {
    setSavingNote(true)
    setNoteSavedMsg(null)
    try {
      await api.saveReviewNote(scenario.scenario_id, accountId, reviewStatus, reviewNote)
      setNoteSavedMsg('Saved locally to SQLite')
      onNoteSaved()
      setTimeout(() => setNoteSavedMsg(null), 3000)
    } catch (err) {
      setNoteSavedMsg(err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSavingNote(false)
    }
  }

  return (
    <div className="space-y-5 p-5">
      {/* Top Header & Mode Switch */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-50">
            {subMode === 'detail' ? 'Case Investigation & Evidence' : 'Legitimate Merchant Comparison'}
          </h1>
          <p className="mt-0.5 text-[12px] text-slate-400">
            Inspect score contributions, heuristic money-flow chains, analyst notes, or compare side by side.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex rounded-lg border border-line bg-[#0a101d] p-0.5">
            <button
              onClick={() => setSubMode('detail')}
              className={`rounded-md px-3 py-1.5 text-[12px] font-medium transition-colors ${
                subMode === 'detail' ? 'bg-sky-500/20 text-sky-200 ring-1 ring-sky-400/40' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Case Evidence
            </button>
            <button
              onClick={() => setSubMode('compare')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[12px] font-medium transition-colors ${
                subMode === 'compare' ? 'bg-teal-500/20 text-teal-200 ring-1 ring-teal-400/40' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Scale className="h-3.5 w-3.5" />
              <span>Merchant Compare</span>
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !detail && !compareData && (
        <div className="panel-card p-10 text-center text-[13px] text-slate-400">Loading investigation data...</div>
      )}

      {/* DETAIL MODE */}
      {subMode === 'detail' && detail && (
        <div className="space-y-4">
          {/* Account Hero Strip */}
          <div className="panel-card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-md bg-elevated px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-200">
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: BANK_COLOR_MAP[detail.assessment.bank_id] }}
                  />
                  {detail.assessment.bank_name}
                </span>
                <RiskBadge level={detail.assessment.level} score={detail.assessment.score} />
                {detail.assessment.level_capped_single_family && (
                  <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-300 ring-1 ring-amber-500/30">
                    Capped at monitor (&lt;2 signal families)
                  </span>
                )}
                {detail.assessment.anomaly_score !== null && detail.assessment.anomaly_score !== undefined && (
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300 ring-1 ring-slate-700" title="Experimental unsupervised Isolation Forest score trained on eval_dev">
                    IF Anomaly: {detail.assessment.anomaly_score.toFixed(1)} (exp.)
                  </span>
                )}
              </div>
              <h2 className="text-lg font-bold text-slate-50">
                {detail.assessment.display_name}{' '}
                <span className="font-mono text-[13px] font-normal text-slate-400">
                  ({detail.assessment.account_id})
                </span>
              </h2>
              <div className="text-[11.5px] text-slate-400">
                Type: <span className="text-slate-200 capitalize">{detail.assessment.account_type}</span>
                {detail.assessment.category && <> · {detail.assessment.category}</>} · Opened{' '}
                <span className="mono-num text-slate-300">{detail.assessment.opened_at.slice(0, 10)}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={() => onExploreNode(detail.assessment.account_id)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/35 bg-sky-500/15 px-3 py-1.5 text-[12px] font-medium text-sky-200 hover:bg-sky-500/25"
              >
                <Network className="h-3.5 w-3.5" />
                <span>View in Graph</span>
              </button>
              <a
                href={api.getExportUrl(detail.assessment.account_id, scenario.scenario_id, at, scope, 'json')}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-slate-200 hover:border-slate-500"
              >
                <FileJson className="h-3.5 w-3.5 text-sky-400" />
                <span>JSON</span>
                <Download className="h-3 w-3 opacity-60" />
              </a>
              <a
                href={api.getExportUrl(detail.assessment.account_id, scenario.scenario_id, at, scope, 'csv')}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-slate-200 hover:border-slate-500"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" />
                <span>CSV</span>
                <Download className="h-3 w-3 opacity-60" />
              </a>
            </div>
          </div>

          {/* 3-Column Metrics + Scope Lift + Signal Breakdown */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            {/* Signal Contribution Waterfall */}
            <div className="panel-card p-4 xl:col-span-7 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-[14px] font-semibold text-slate-100">
                    Explainable Score Attribution ({detail.assessment.raw_score.toFixed(1)} raw − {detail.assessment.merchant_reduction.toFixed(1)} offset = {detail.assessment.score.toFixed(1)})
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Click any signal card to filter the transaction ledger to its supporting evidence IDs.
                  </p>
                </div>
                {activeEvidenceTxs && (
                  <button
                    onClick={() => setActiveEvidenceTxs(null)}
                    className="text-[11px] text-sky-400 hover:underline"
                  >
                    Clear tx filter
                  </button>
                )}
              </div>

              <div className="space-y-2.5">
                {detail.assessment.signals.map((sig) => {
                  const isOffset = sig.points < 0
                  const pct = Math.min(100, (Math.abs(sig.points) / sig.max_points) * 100)
                  const isActive = activeEvidenceTxs && sig.evidence_tx_ids.length > 0 && activeEvidenceTxs.join() === sig.evidence_tx_ids.join()
                  return (
                    <div
                      key={sig.reason_code}
                      onClick={() => sig.evidence_tx_ids.length > 0 && setActiveEvidenceTxs(isActive ? null : sig.evidence_tx_ids)}
                      className={`rounded-lg border p-3 transition-all ${
                        sig.evidence_tx_ids.length > 0 ? 'cursor-pointer' : ''
                      } ${
                        isActive
                          ? 'border-amber-400/70 bg-amber-500/12'
                          : isOffset
                            ? 'border-emerald-500/30 bg-emerald-500/8'
                            : 'border-line bg-surface/80 hover:border-sky-500/40'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-[12px]">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-100">{sig.label}</span>
                          <span className="font-mono text-[10px] text-slate-400">{sig.reason_code}</span>
                        </div>
                        <span className={`mono-num font-bold ${isOffset ? 'text-emerald-300' : 'text-amber-300'}`}>
                          {sig.points > 0 ? `+${sig.points.toFixed(1)}` : sig.points.toFixed(1)} / {sig.max_points}
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className={`h-full rounded-full ${isOffset ? 'bg-emerald-400' : 'bg-gradient-to-r from-amber-400 to-red-500'}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      <p className="mt-1.5 text-[11px] text-slate-400">{sig.description}</p>
                      {sig.evidence_tx_ids.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {sig.evidence_tx_ids.slice(0, 6).map((tid) => (
                            <span key={tid} className="rounded bg-elevated px-1.5 py-0.5 font-mono text-[9.5px] text-sky-300">
                              {tid}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })}
                {detail.assessment.signals.length === 0 && (
                  <div className="rounded-lg border border-line bg-surface p-4 text-[12px] text-slate-400">
                    No risk signals triggered above minimum threshold for this account.
                  </div>
                )}
              </div>
            </div>

            {/* Right Column: Visibility Lift + Behavioral Stats + Analyst Review */}
            <div className="space-y-4 xl:col-span-5">
              {detail.scope_comparison && (
                <div className="panel-card p-4">
                  <div className="text-[12px] font-semibold text-slate-100">
                    Single-Bank vs Shared Cross-Bank Score
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-2.5 text-center">
                    <div className="rounded-lg border border-line bg-surface p-2.5">
                      <div className="text-[10px] text-slate-400">Home ({detail.assessment.bank_id})</div>
                      <div className="mono-num mt-0.5 text-lg font-bold text-slate-200">
                        {detail.scope_comparison.home_bank.toFixed(1)}
                      </div>
                    </div>
                    <div className="rounded-lg border border-sky-500/35 bg-sky-500/10 p-2.5">
                      <div className="text-[10px] text-sky-300">Shared View</div>
                      <div className="mono-num mt-0.5 text-lg font-bold text-sky-200">
                        {detail.scope_comparison.shared.toFixed(1)}
                      </div>
                    </div>
                    <div className="rounded-lg border border-line bg-surface p-2.5">
                      <div className="text-[10px] text-slate-400">Visibility Gain</div>
                      <div className={`mono-num mt-0.5 text-lg font-bold ${detail.scope_comparison.delta > 0 ? 'text-red-300' : 'text-slate-400'}`}>
                        {detail.scope_comparison.delta > 0 ? '+' : ''}
                        {detail.scope_comparison.delta.toFixed(1)}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              <div className="panel-card p-4">
                <div className="text-[12px] font-semibold text-slate-100">Account Behavioral Summary</div>
                <div className="mt-3 grid grid-cols-2 gap-2.5 text-[11.5px]">
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Inbound Volume</div>
                    <div className="mono-num font-semibold text-slate-100">{formatINR(detail.assessment.in_amount_paise)}</div>
                    <div className="text-[10px] text-slate-500">{detail.assessment.in_count} tx · {detail.assessment.unique_senders} unique</div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Outbound Volume</div>
                    <div className="mono-num font-semibold text-slate-100">{formatINR(detail.assessment.out_amount_paise)}</div>
                    <div className="text-[10px] text-slate-500">{detail.assessment.out_count} tx · {detail.assessment.unique_receivers} unique</div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Pass-Through / Dwell</div>
                    <div className="mono-num font-semibold text-slate-100">
                      {(detail.assessment.pass_through_ratio * 100).toFixed(0)}% · {formatDwell(detail.assessment.median_dwell_minutes)}
                    </div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Cross-Bank Reach</div>
                    <div className="mono-num font-semibold text-slate-100">
                      {detail.assessment.distinct_banks_touched} banks · {detail.assessment.cross_bank_tx_count} tx
                    </div>
                  </div>
                </div>
              </div>

              {/* Analyst Review & Local SQLite Persistence (P1) */}
              <div className="panel-card p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-semibold text-slate-100">Analyst Review Decision</span>
                  {noteSavedMsg && (
                    <span className="inline-flex items-center gap-1 text-[10.5px] text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" /> {noteSavedMsg}
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-3 gap-1.5">
                  {(['open', 'flagged', 'dismissed'] as ReviewStatus[]).map((st) => (
                    <button
                      key={st}
                      onClick={() => setReviewStatus(st)}
                      className={`rounded-lg border px-2 py-1.5 text-[11.5px] font-medium capitalize transition-colors ${
                        reviewStatus === st
                          ? st === 'flagged'
                            ? 'border-red-500/60 bg-red-500/20 text-red-200'
                            : st === 'dismissed'
                              ? 'border-emerald-500/60 bg-emerald-500/20 text-emerald-200'
                              : 'border-sky-500/60 bg-sky-500/20 text-sky-200'
                          : 'border-line bg-surface text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {st === 'flagged' ? 'Flag Review' : st}
                    </button>
                  ))}
                </div>
                <textarea
                  rows={3}
                  value={reviewNote}
                  onChange={(e) => setReviewNote(e.target.value)}
                  placeholder="Record analyst rationale (saved locally in SQLite)..."
                  className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-[12px] text-slate-100 placeholder:text-slate-500 outline-none focus:border-sky-500/50"
                />
                <button
                  onClick={handleSaveNote}
                  disabled={savingNote}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-sky-500/20 px-3 py-1.5 text-[12px] font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-sky-500/30 disabled:opacity-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  <span>{savingNote ? 'Saving...' : 'Save Review Note'}</span>
                </button>
              </div>
            </div>
          </div>

          {/* Heuristic Money-Flow Evidence Path */}
          {detail.flow_trace && detail.flow_trace.steps.length > 0 && (
            <div className="panel-card p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-[14px] font-semibold text-slate-100">
                    Time-Ordered Downstream Flow Trace{' '}
                    {detail.flow_trace.root_transaction_id && (
                      <span className="font-mono text-[12px] text-sky-300">
                        ({detail.flow_trace.root_transaction_id})
                      </span>
                    )}
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Root amount <span className="mono-num text-slate-200">{formatINR(detail.flow_trace.root_amount_paise)}</span> ·{' '}
                    Reached <span className="text-sky-300">{detail.flow_trace.banks_reached.join(', ')}</span> ({detail.flow_trace.accounts_reached.length} accounts within {detail.flow_trace.time_window_hours}h window)
                  </p>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-amber-500/12 px-2.5 py-1 text-[10.5px] font-medium text-amber-200 ring-1 ring-amber-500/30">
                  <Info className="h-3.5 w-3.5" /> Heuristic Running-Balance Estimate
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-[11.5px]">
                  <thead className="bg-elevated/60 text-[10px] uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="px-3 py-2">Hop</th>
                      <th className="px-3 py-2">Tx ID</th>
                      <th className="px-3 py-2">Route (Cross-Bank)</th>
                      <th className="px-3 py-2">Timestamp (IST)</th>
                      <th className="px-3 py-2">Dwell</th>
                      <th className="px-3 py-2 text-right">Tx Amount</th>
                      <th className="px-3 py-2 text-right">Est. Attributed</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {detail.flow_trace.steps.map((st) => (
                      <tr key={`${st.hop}-${st.transaction_id}`} className="hover:bg-slate-800/35">
                        <td className="px-3 py-2 font-mono text-sky-300">#{st.hop}</td>
                        <td className="px-3 py-2 font-mono text-slate-200">{st.transaction_id}</td>
                        <td className="px-3 py-2">
                          <span className="inline-flex items-center gap-1.5 font-mono text-[11px]">
                            <span style={{ color: BANK_COLOR_MAP[st.sender_bank] }}>{st.sender_id}</span>
                            <ArrowRight className="h-3 w-3 text-slate-500" />
                            <span style={{ color: BANK_COLOR_MAP[st.receiver_bank] }}>{st.receiver_id}</span>
                            {st.is_cross_bank && (
                              <span className="rounded bg-indigo-500/20 px-1 text-[9px] text-indigo-300">X-BANK</span>
                            )}
                          </span>
                        </td>
                        <td className="px-3 py-2 mono-num text-slate-300">{formatIST(st.timestamp)}</td>
                        <td className="px-3 py-2 mono-num text-slate-300">{formatDwell(st.dwell_minutes)}</td>
                        <td className="px-3 py-2 mono-num text-right text-slate-200">{formatINR(st.amount_paise)}</td>
                        <td className="px-3 py-2 mono-num text-right font-semibold text-amber-300">
                          {formatINR(st.estimated_attributed_paise)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[10.5px] text-slate-500 italic">{detail.flow_trace.disclaimer}</p>
            </div>
          )}

          {/* Transaction Ledger */}
          <div className="panel-card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
              <div>
                <h3 className="text-[14px] font-semibold text-slate-100">
                  Observed Transactions ({filteredTxs.length} of {detail.total_transactions})
                </h3>
              </div>
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  value={txFilter}
                  onChange={(e) => setTxFilter(e.target.value)}
                  placeholder="Filter tx ID, peer, memo..."
                  className="w-56 rounded-lg border border-line bg-surface pl-8 pr-2.5 py-1 text-[11.5px] text-slate-100 placeholder:text-slate-500 outline-none focus:border-sky-500/50"
                />
              </div>
            </div>
            <div className="overflow-x-auto max-h-80 overflow-y-auto">
              <table className="w-full text-left text-[11.5px]">
                <thead className="sticky top-0 bg-elevated text-[10px] uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Tx ID</th>
                    <th className="px-3 py-2">Direction</th>
                    <th className="px-3 py-2">Counterparty</th>
                    <th className="px-3 py-2">Timestamp (IST)</th>
                    <th className="px-3 py-2">Channel</th>
                    <th className="px-3 py-2">Memo</th>
                    <th className="px-4 py-2 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {filteredTxs.map((tx) => {
                    const isOut = tx.sender_id === detail.assessment.account_id
                    const peer = isOut ? tx.receiver_id : tx.sender_id
                    const peerBank = isOut ? tx.receiver_bank : tx.sender_bank
                    return (
                      <tr key={tx.transaction_id} className="hover:bg-slate-800/35">
                        <td className="px-4 py-2 font-mono text-slate-200">{tx.transaction_id}</td>
                        <td className="px-3 py-2">
                          <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${isOut ? 'bg-amber-500/15 text-amber-300' : 'bg-sky-500/15 text-sky-300'}`}>
                            {isOut ? 'OUT' : 'IN'}
                          </span>
                        </td>
                        <td className="px-3 py-2">
                          <button
                            onClick={() => onSelectAccount(peer)}
                            className="font-mono text-[11px] hover:underline"
                            style={{ color: BANK_COLOR_MAP[peerBank] }}
                          >
                            {peer} ({peerBank})
                          </button>
                        </td>
                        <td className="px-3 py-2 mono-num text-slate-300">{formatIST(tx.timestamp)}</td>
                        <td className="px-3 py-2 text-slate-400">{tx.channel}</td>
                        <td className="px-3 py-2 text-slate-400">{tx.memo || '—'}</td>
                        <td className="px-4 py-2 mono-num text-right font-medium text-slate-100">
                          {formatINR(tx.amount_paise)}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* SIDE-BY-SIDE MERCHANT COMPARISON MODE */}
      {subMode === 'compare' && (
        <div className="space-y-4">
          {/* Quick Selector Strip */}
          <div className="panel-card flex flex-wrap items-center justify-between gap-3 p-3.5">
            <div className="flex flex-wrap items-center gap-3 text-[12px]">
              <div className="flex items-center gap-2">
                <span className="text-slate-400">Left:</span>
                <select
                  value={accountId}
                  onChange={(e) => onSelectAccount(e.target.value)}
                  className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-[11.5px] text-slate-100 outline-none"
                >
                  {snapshot?.top_alerts.map((a) => (
                    <option key={a.account_id} value={a.account_id}>
                      {a.account_id} — {a.display_name} ({a.score.toFixed(0)})
                    </option>
                  ))}
                  {!snapshot?.top_alerts.some((a) => a.account_id === accountId) && (
                    <option value={accountId}>{accountId}</option>
                  )}
                </select>
              </div>
              <span className="text-slate-500 font-semibold">VS</span>
              <div className="flex items-center gap-2">
                <span className="text-slate-400">Right:</span>
                <select
                  value={effRightId}
                  onChange={(e) => onCompareRightChange(e.target.value)}
                  className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-[11.5px] text-slate-100 outline-none"
                >
                  {scenario.hero_merchant_id && (
                    <option value={scenario.hero_merchant_id}>
                      {scenario.hero_merchant_id} — BazaarMart Retail Hub (Merchant)
                    </option>
                  )}
                  {scenario.hero_flash_merchant_id && (
                    <option value={scenario.hero_flash_merchant_id}>
                      {scenario.hero_flash_merchant_id} — Solstice Flash Apparel (Flash Sale Stress)
                    </option>
                  )}
                  {snapshot?.top_alerts.map((a) => (
                    <option key={`r-${a.account_id}`} value={a.account_id}>
                      {a.account_id} — {a.display_name} ({a.score.toFixed(0)})
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {scenario.hero_flash_merchant_id && (
              <button
                onClick={() => onCompareRightChange(scenario.hero_flash_merchant_id!)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-teal-500/35 bg-teal-500/12 px-2.5 py-1.5 text-[11px] font-medium text-teal-200 hover:bg-teal-500/20"
              >
                <Store className="h-3.5 w-3.5" />
                <span>Test Flash-Sale Merchant</span>
              </button>
            )}
          </div>

          {compareData && (
            <>
              {/* Contrast Highlights */}
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
                {compareData.contrast_highlights.map((txt, idx) => (
                  <div key={idx} className="rounded-lg border border-line bg-surface/80 p-3 text-[11.5px] leading-relaxed text-slate-300">
                    {txt}
                  </div>
                ))}
              </div>

              {/* Parallel Cards */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {[compareData.left, compareData.right].map((item, idx) => (
                  <div
                    key={item.account_id}
                    className={`panel-card p-4 border-t-2 ${
                      idx === 0 ? 'border-t-red-500/70' : 'border-t-emerald-500/70'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="font-mono text-[11px] text-slate-400">
                          {item.account_id} · {item.bank_id} · {item.account_type}
                        </div>
                        <h3 className="text-[16px] font-bold text-slate-50">{item.display_name}</h3>
                      </div>
                      <RiskBadge level={item.level} score={item.score} />
                    </div>
                    <div className="mt-4 grid grid-cols-3 gap-2 text-[11.5px]">
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[10px] text-slate-400">Inbound Volume</div>
                        <div className="mono-num font-semibold text-slate-100">{formatINR(item.in_amount_paise, true)}</div>
                        <div className="text-[10px] text-slate-500">{item.in_count} tx</div>
                      </div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[10px] text-slate-400">Unique Senders</div>
                        <div className="mono-num font-semibold text-slate-100">{item.unique_senders}</div>
                        <div className="text-[10px] text-slate-500">{item.unique_receivers} recv</div>
                      </div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[10px] text-slate-400">Median Dwell</div>
                        <div className="mono-num font-semibold text-slate-100">{formatDwell(item.median_dwell_minutes)}</div>
                        <div className="text-[10px] text-slate-500">{(item.pass_through_ratio * 100).toFixed(0)}% pass</div>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {item.reason_codes.map((rc) => (
                        <span key={rc} className="rounded bg-elevated px-2 py-0.5 text-[10.5px] text-slate-300 ring-1 ring-line">
                          {humanReason(rc)}
                        </span>
                      ))}
                      {item.merchant_reduction > 0 && (
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10.5px] font-medium text-emerald-300 ring-1 ring-emerald-500/30">
                          Context offset −{item.merchant_reduction.toFixed(1)} pts
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {/* Signal Contributions Comparison Chart */}
              <div className="panel-card p-4">
                <h3 className="text-[14px] font-semibold text-slate-100">
                  Score Contribution Breakdown ({compareData.left.account_id} vs {compareData.right.account_id})
                </h3>
                <p className="mb-3 text-[11px] text-slate-400">
                  Notice how merchant status alone never clears an alert: offsets are earned only from diverse retail payers, tenure, and batched settlement cadence.
                </p>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={compareChartData} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                      <XAxis dataKey="family" tick={{ fill: '#94a3b8', fontSize: 10.5 }} axisLine={{ stroke: '#1f2d47' }} tickLine={false} />
                      <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }}
                      />
                      <Legend wrapperStyle={{ fontSize: '11.5px' }} />
                      <Bar dataKey={compareData.left.account_id} fill="#ef4444" radius={[4, 4, 0, 0]} />
                      <Bar dataKey={compareData.right.account_id} fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}
