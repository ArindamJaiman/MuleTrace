import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  FileJson,
  FileSpreadsheet,
  Info,
  Network,
  Package,
  RotateCcw,
  Save,
  Scale,
  Search,
  ShieldCheck,
  Store,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../../api/client'
import type {
  AccountDetailResponse,
  CompareResponse,
  DetectionTimelineResponse,
  EvidencePacketResponse,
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

export type CaseSubTab = 'detail' | 'timeline' | 'packet' | 'compare'

interface Props {
  scenario: ScenarioMeta
  snapshot: SnapshotResponse | null
  at: string
  scope: string
  accountId: string
  onSelectAccount: (id: string) => void
  compareRightId: string | null
  onCompareRightChange: (id: string | null) => void
  initialMode?: CaseSubTab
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
  const [subMode, setSubMode] = useState<CaseSubTab>(initialMode)
  const [detail, setDetail] = useState<AccountDetailResponse | null>(null)
  const [compareData, setCompareData] = useState<CompareResponse | null>(null)
  const [timeline, setTimeline] = useState<DetectionTimelineResponse | null>(null)
  const [packetResp, setPacketResp] = useState<EvidencePacketResponse | null>(null)

  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const [txFilter, setTxFilter] = useState<string>('')
  const [activeEvidenceTxs, setActiveEvidenceTxs] = useState<string[] | null>(null)

  // Session-isolated analyst notes
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>('open')
  const [reviewNote, setReviewNote] = useState<string>('')
  const [savingNote, setSavingNote] = useState<boolean>(false)
  const [noteSavedMsg, setNoteSavedMsg] = useState<string | null>(null)

  // Novelty D: Evidence packet field toggles
  const [pktRecipient, setPktRecipient] = useState<string>('SOVRN')
  const [pktAmounts, setPktAmounts] = useState<boolean>(false)
  const [pktExpanded, setPktExpanded] = useState<boolean>(false)
  const [pktTimestamps, setPktTimestamps] = useState<boolean>(true)
  const [pktReview, setPktReview] = useState<boolean>(true)
  const [copiedSha, setCopiedSha] = useState<boolean>(false)

  const effRightId =
    compareRightId ||
    scenario.hero_merchant_id ||
    snapshot?.top_alerts[snapshot.top_alerts.length - 1]?.account_id ||
    ''

  useEffect(() => {
    setSubMode(initialMode)
  }, [initialMode])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    if (subMode === 'detail') {
      api
        .getAccountDetail(accountId, scenario.scenario_id, at, scope, null, controller.signal)
        .then((res) => {
          setDetail(res)
          setReviewStatus(res.assessment.review_status)
          setReviewNote(res.assessment.review_note || '')
          setActiveEvidenceTxs(null)
          setLoading(false)
        })
        .catch((err) => {
          if (err?.name === 'AbortError') return
          setError(err instanceof Error ? err.message : 'Failed to load case')
          setDetail(null)
          setLoading(false)
        })
    } else if (subMode === 'compare' && effRightId) {
      api
        .compareAccounts(scenario.scenario_id, at, scope, accountId, effRightId)
        .then((res) => {
          if (controller.signal.aborted) return
          setCompareData(res)
          setLoading(false)
        })
        .catch((err) => {
          if (controller.signal.aborted) return
          setError(err instanceof Error ? err.message : 'Failed to compare accounts')
          setLoading(false)
        })
    } else if (subMode === 'timeline') {
      api
        .getDetectionTimeline(accountId, scenario.scenario_id, 6, at)
        .then((res) => {
          if (controller.signal.aborted) return
          setTimeline(res)
          setLoading(false)
        })
        .catch((err) => {
          if (controller.signal.aborted) return
          setError(err instanceof Error ? err.message : 'Failed to load detection timeline')
          setLoading(false)
        })
    } else if (subMode === 'packet') {
      api
        .createEvidencePacket(accountId, {
          source_scope: scope,
          recipient_bank: pktRecipient,
          include_amounts: pktAmounts,
          include_expanded_paths: pktExpanded,
          include_timestamps: pktTimestamps,
          include_review_status: pktReview,
          at,
          scenario: scenario.scenario_id,
        })
        .then((res) => {
          if (controller.signal.aborted) return
          setPacketResp(res)
          setLoading(false)
        })
        .catch((err) => {
          if (controller.signal.aborted) return
          setError(err instanceof Error ? err.message : 'Failed to build evidence packet')
          setPacketResp(null)
          setLoading(false)
        })
    }
    return () => controller.abort()
  }, [subMode, accountId, effRightId, scenario.scenario_id, at, scope, pktRecipient, pktAmounts, pktExpanded, pktTimestamps, pktReview])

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
    return fams.map((fam) => ({
      family: SIGNAL_FAMILY_LABELS[fam] || fam,
      [compareData.left.account_id]: Number((compareData.left.signals.find((s) => s.signal_family === fam)?.points ?? 0).toFixed(1)),
      [compareData.right.account_id]: Number((compareData.right.signals.find((s) => s.signal_family === fam)?.points ?? 0).toFixed(1)),
    }))
  }, [compareData])

  const handleSaveNote = async () => {
    setSavingNote(true)
    setNoteSavedMsg(null)
    try {
      await api.saveReviewNote(scenario.scenario_id, accountId, reviewStatus, reviewNote)
      setNoteSavedMsg('Saved to your session')
      onNoteSaved()
      setTimeout(() => setNoteSavedMsg(null), 3000)
    } catch (err) {
      setNoteSavedMsg(err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSavingNote(false)
    }
  }

  const handleResetNotes = async () => {
    await api.resetNotes(scenario.scenario_id)
    setReviewStatus('open')
    setReviewNote('')
    setNoteSavedMsg('Session notes cleared')
    onNoteSaved()
  }

  const handleDownloadPacket = () => {
    if (!packetResp) return
    const blob = new Blob([JSON.stringify(packetResp.packet, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${packetResp.packet.packet_id}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-4 p-5">
      {/* Header & Sub-Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-50">
            Case Investigation & Sharing
          </h1>
          <p className="mt-0.5 text-[12px] text-slate-400">
            Inspect <span className="font-mono text-sky-300">{accountId}</span> under{' '}
            <span className="font-mono text-slate-200">{scope}</span> scope — evidence waterfall, detection timeline, minimal packet & merchant comparison.
          </p>
        </div>

        <div className="flex flex-wrap rounded-lg border border-line bg-[#0a101d] p-0.5">
          {[
            { id: 'detail' as CaseSubTab, label: 'Case Evidence', icon: Info },
            { id: 'timeline' as CaseSubTab, label: 'Detection Timeline', icon: Clock },
            { id: 'packet' as CaseSubTab, label: 'Evidence Packet', icon: Package },
            { id: 'compare' as CaseSubTab, label: 'Merchant Compare', icon: Scale },
          ].map((t) => {
            const Icon = t.icon
            const active = subMode === t.id
            return (
              <button
                key={t.id}
                onClick={() => setSubMode(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[11.5px] font-medium transition-colors ${
                  active ? 'bg-sky-500/20 text-sky-200 ring-1 ring-sky-400/40' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{t.label}</span>
              </button>
            )
          })}
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* ── DETAIL TAB ── */}
      {subMode === 'detail' && detail && (
        <div className="space-y-4">
          <div className="panel-card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-md bg-elevated px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-200">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: BANK_COLOR_MAP[detail.assessment.bank_id] }} />
                  {detail.assessment.bank_name}
                </span>
                <RiskBadge level={detail.assessment.level} score={detail.assessment.score} />
                {detail.assessment.level_capped_single_family && (
                  <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-300 ring-1 ring-amber-500/30">
                    Capped at monitor (&lt;2 families)
                  </span>
                )}
                {detail.assessment.anomaly_score != null && (
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300 ring-1 ring-slate-700">
                    IF Anomaly: {detail.assessment.anomaly_score.toFixed(1)} (exp.)
                  </span>
                )}
              </div>
              <h2 className="text-lg font-bold text-slate-50">
                {detail.assessment.display_name}{' '}
                <span className="font-mono text-[13px] font-normal text-slate-400">({detail.assessment.account_id})</span>
              </h2>
              <div className="text-[11.5px] text-slate-400">
                Scope: <span className="font-mono text-sky-300">{detail.assessment.scope}</span> · Type:{' '}
                <span className="text-slate-200 capitalize">{detail.assessment.account_type}</span> · Opened{' '}
                <span className="mono-num text-slate-300">{detail.assessment.opened_at.slice(0, 10)}</span>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button onClick={() => onExploreNode(detail.assessment.account_id)} className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/35 bg-sky-500/15 px-3 py-1.5 text-[12px] font-medium text-sky-200 hover:bg-sky-500/25">
                <Network className="h-3.5 w-3.5" /> Graph
              </button>
              <a href={api.getExportUrl(detail.assessment.account_id, scenario.scenario_id, at, scope, 'json')} download className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] text-slate-200 hover:border-slate-500">
                <FileJson className="h-3.5 w-3.5 text-sky-400" /> JSON <Download className="h-3 w-3 opacity-60" />
              </a>
              <a href={api.getExportUrl(detail.assessment.account_id, scenario.scenario_id, at, scope, 'csv')} download className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] text-slate-200 hover:border-slate-500">
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" /> CSV <Download className="h-3 w-3 opacity-60" />
              </a>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            {/* Signal Waterfall */}
            <div className="panel-card p-4 xl:col-span-7 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-[13.5px] font-semibold text-slate-100">
                  Score Attribution ({detail.assessment.raw_score.toFixed(1)} raw − {detail.assessment.merchant_reduction.toFixed(1)} offset = {detail.assessment.score.toFixed(1)})
                </h3>
                {activeEvidenceTxs && (
                  <button onClick={() => setActiveEvidenceTxs(null)} className="text-[11px] text-sky-400 hover:underline">Clear filter</button>
                )}
              </div>
              {detail.assessment.signals.map((sig) => {
                const isOffset = sig.points < 0
                const pct = Math.min(100, (Math.abs(sig.points) / sig.max_points) * 100)
                return (
                  <div
                    key={sig.reason_code}
                    onClick={() => sig.evidence_tx_ids.length > 0 && setActiveEvidenceTxs(sig.evidence_tx_ids)}
                    className={`rounded-lg border p-2.5 ${sig.evidence_tx_ids.length > 0 ? 'cursor-pointer' : ''} ${
                      isOffset ? 'border-emerald-500/30 bg-emerald-500/8' : 'border-line bg-surface/80 hover:border-sky-500/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-[11.5px]">
                      <span className="font-semibold text-slate-100">{sig.label} <span className="font-mono text-[9.5px] text-slate-400">{sig.reason_code}</span></span>
                      <span className={`mono-num font-bold ${isOffset ? 'text-emerald-300' : 'text-amber-300'}`}>
                        {sig.points > 0 ? `+${sig.points.toFixed(1)}` : sig.points.toFixed(1)} / {sig.max_points}
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div className={`h-full rounded-full ${isOffset ? 'bg-emerald-400' : 'bg-gradient-to-r from-amber-400 to-red-500'}`} style={{ width: `${pct}%` }} />
                    </div>
                    <p className="mt-1 text-[10.5px] text-slate-400">{sig.description}</p>
                  </div>
                )
              })}
            </div>

            {/* Right: Stats + Session-Isolated Notes */}
            <div className="space-y-4 xl:col-span-5">
              <div className="panel-card p-4">
                <div className="text-[12px] font-semibold text-slate-100">Observed Behavioral Metrics ({scope})</div>
                <div className="mt-3 grid grid-cols-2 gap-2 text-[11.5px]">
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Inbound ({detail.assessment.in_count})</div>
                    <div className="mono-num font-semibold text-slate-100">{formatINR(detail.assessment.in_amount_paise)}</div>
                    <div className="text-[10px] text-slate-500">{detail.assessment.unique_senders} unique senders</div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Outbound ({detail.assessment.out_count})</div>
                    <div className="mono-num font-semibold text-slate-100">{formatINR(detail.assessment.out_amount_paise)}</div>
                    <div className="text-[10px] text-slate-500">{detail.assessment.unique_receivers} unique receivers</div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Pass-Through / Dwell</div>
                    <div className="mono-num font-semibold text-slate-100">{(detail.assessment.pass_through_ratio * 100).toFixed(0)}% · {formatDwell(detail.assessment.median_dwell_minutes)}</div>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 border border-line">
                    <div className="text-[10px] text-slate-400">Cross-Bank Reach</div>
                    <div className="mono-num font-semibold text-slate-100">{detail.assessment.distinct_banks_touched} banks · {detail.assessment.cross_bank_tx_count} tx</div>
                  </div>
                </div>
              </div>

              <div className="panel-card p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-semibold text-slate-100">Session-Isolated Review Note</span>
                  <button onClick={handleResetNotes} className="inline-flex items-center gap-1 text-[10px] text-slate-400 hover:text-white">
                    <RotateCcw className="h-3 w-3" /> Reset
                  </button>
                </div>
                <div className="grid grid-cols-3 gap-1.5">
                  {(['open', 'flagged', 'dismissed'] as ReviewStatus[]).map((st) => (
                    <button
                      key={st}
                      onClick={() => setReviewStatus(st)}
                      className={`rounded-lg border px-2 py-1.5 text-[11px] font-medium capitalize ${
                        reviewStatus === st
                          ? st === 'flagged'
                            ? 'border-red-500/60 bg-red-500/20 text-red-200'
                            : st === 'dismissed'
                              ? 'border-emerald-500/60 bg-emerald-500/20 text-emerald-200'
                              : 'border-sky-500/60 bg-sky-500/20 text-sky-200'
                          : 'border-line bg-surface text-slate-400'
                      }`}
                    >
                      {st === 'flagged' ? 'Flag Review' : st}
                    </button>
                  ))}
                </div>
                <textarea rows={2} value={reviewNote} onChange={(e) => setReviewNote(e.target.value)} placeholder="Private to your browser session (never alters ground truth)..." className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-[11.5px] text-slate-100 placeholder:text-slate-500 outline-none focus:border-sky-500/50" />
                <div className="flex items-center justify-between gap-2">
                  <button onClick={handleSaveNote} disabled={savingNote} className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/20 px-3 py-1.5 text-[11.5px] font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-sky-500/30">
                    <Save className="h-3.5 w-3.5" /> Save Note
                  </button>
                  {noteSavedMsg && <span className="text-[10.5px] text-emerald-300">{noteSavedMsg}</span>}
                </div>
              </div>
            </div>
          </div>

          {/* Globally Time-Ordered Flow Ledger with Exact Conservation */}
          {detail.flow_trace && detail.flow_trace.steps.length > 0 && (
            <div className="panel-card p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-[13.5px] font-semibold text-slate-100">
                    Chronological Money-Flow Ledger <span className="font-mono text-[11.5px] text-sky-300">({detail.flow_trace.root_transaction_id} · {detail.flow_trace.root_selection_mode})</span>
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Root: <span className="mono-num text-slate-200">{formatINR(detail.flow_trace.root_amount_paise)}</span> · Immediate Downstream (Hop 1):{' '}
                    <span className="mono-num text-amber-300">{formatINR(detail.flow_trace.total_immediate_downstream_paise)}</span> · Total Moved Across Hops:{' '}
                    <span className="mono-num text-sky-300">{formatINR(detail.flow_trace.total_value_moved_across_hops_paise)}</span>
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-1 text-[10px] font-semibold text-emerald-300 ring-1 ring-emerald-500/30">
                    <ShieldCheck className="h-3 w-3" /> Conserved (Δ={detail.flow_trace.conservation_delta_paise} paise)
                  </span>
                  <span className="rounded-md bg-amber-500/12 px-2 py-1 text-[10px] font-medium text-amber-200 ring-1 ring-amber-500/30">
                    Heuristic Estimate
                  </span>
                </div>
              </div>
              <div className="overflow-x-auto max-h-60 overflow-y-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="sticky top-0 bg-elevated text-[9.5px] uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="px-2.5 py-2">#</th>
                      <th className="px-2.5 py-2">Hop</th>
                      <th className="px-2.5 py-2">Tx ID</th>
                      <th className="px-2.5 py-2">Route</th>
                      <th className="px-2.5 py-2">Timestamp (IST)</th>
                      <th className="px-2.5 py-2">Dwell</th>
                      <th className="px-2.5 py-2 text-right">Tx Amt</th>
                      <th className="px-2.5 py-2 text-right">Est. Attrib</th>
                      <th className="px-2.5 py-2 text-right">Sender Bal After</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {detail.flow_trace.steps.map((st) => (
                      <tr key={`${st.event_order}-${st.transaction_id}`} className="hover:bg-slate-800/35">
                        <td className="px-2.5 py-1.5 mono-num text-slate-500">{st.event_order}</td>
                        <td className="px-2.5 py-1.5 font-mono text-sky-300">H{st.hop}</td>
                        <td className="px-2.5 py-1.5 font-mono text-slate-200">{st.transaction_id}</td>
                        <td className="px-2.5 py-1.5 font-mono">
                          <span style={{ color: BANK_COLOR_MAP[st.sender_bank] }}>{st.sender_id}</span>
                          <ArrowRight className="mx-1 inline h-3 w-3 text-slate-500" />
                          <span style={{ color: BANK_COLOR_MAP[st.receiver_bank] }}>{st.receiver_id}</span>
                        </td>
                        <td className="px-2.5 py-1.5 mono-num text-slate-300">{formatIST(st.timestamp)}</td>
                        <td className="px-2.5 py-1.5 mono-num text-slate-300">{formatDwell(st.dwell_minutes)}</td>
                        <td className="px-2.5 py-1.5 mono-num text-right text-slate-200">{formatINR(st.amount_paise)}</td>
                        <td className="px-2.5 py-1.5 mono-num text-right font-semibold text-amber-300">{formatINR(st.estimated_attributed_paise)}</td>
                        <td className="px-2.5 py-1.5 mono-num text-right text-slate-400">{formatINR(st.sender_balance_after_paise)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[10px] text-slate-500 italic">{detail.flow_trace.disclaimer}</p>
            </div>
          )}

          {/* Transaction Ledger */}
          <div className="panel-card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
              <h3 className="text-[13px] font-semibold text-slate-100">Observed Transactions ({filteredTxs.length})</h3>
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input value={txFilter} onChange={(e) => setTxFilter(e.target.value)} placeholder="Filter tx ID, peer, memo..." className="w-52 rounded-lg border border-line bg-surface pl-8 pr-2.5 py-1 text-[11px] text-slate-100 outline-none" />
              </div>
            </div>
            <div className="overflow-x-auto max-h-60 overflow-y-auto">
              <table className="w-full text-left text-[11px]">
                <thead className="sticky top-0 bg-elevated text-[9.5px] uppercase text-slate-400">
                  <tr><th className="px-3 py-2">Tx ID</th><th className="px-3 py-2">Dir</th><th className="px-3 py-2">Peer</th><th className="px-3 py-2">IST Time</th><th className="px-3 py-2">Channel</th><th className="px-3 py-2 text-right">Amount</th></tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {filteredTxs.map((tx) => {
                    const isOut = tx.sender_id === detail.assessment.account_id
                    const peer = isOut ? tx.receiver_id : tx.sender_id
                    return (
                      <tr key={tx.transaction_id} className="hover:bg-slate-800/35">
                        <td className="px-3 py-1.5 font-mono text-slate-200">{tx.transaction_id}</td>
                        <td className="px-3 py-1.5"><span className={`rounded px-1.5 py-0.5 text-[9.5px] font-semibold ${isOut ? 'bg-amber-500/15 text-amber-300' : 'bg-sky-500/15 text-sky-300'}`}>{isOut ? 'OUT' : 'IN'}</span></td>
                        <td className="px-3 py-1.5 font-mono"><button onClick={() => onSelectAccount(peer)} className="hover:underline text-sky-300">{peer}</button></td>
                        <td className="px-3 py-1.5 mono-num text-slate-300">{formatIST(tx.timestamp)}</td>
                        <td className="px-3 py-1.5 text-slate-400">{tx.channel}</td>
                        <td className="px-3 py-1.5 mono-num text-right text-slate-100">{formatINR(tx.amount_paise)}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ── NOVELTY B: EARLY DETECTION TIMELINE TAB ── */}
      {subMode === 'timeline' && timeline && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className="panel-card p-4">
              <div className="text-[10.5px] text-slate-400">Detection Outcome</div>
              <div className="mt-1.5 text-[15px] font-bold uppercase text-sky-300">{timeline.status.replace('_', ' ')}</div>
              <div className="mt-1 text-[10.5px] text-slate-500">Policy {timeline.policy_version} (≥{timeline.operational_threshold} + ≥2 fam)</div>
            </div>
            <div className="panel-card p-4">
              <div className="text-[10.5px] text-slate-400">Home Bank ({timeline.home_bank}) First Alert</div>
              <div className="mono-num mt-1.5 text-[13.5px] font-bold text-slate-100">
                {timeline.home_first_alert_at ? formatIST(timeline.home_first_alert_at) : 'Not detected by cutoff'}
              </div>
            </div>
            <div className="panel-card p-4">
              <div className="text-[10.5px] text-slate-400">Shared View First Alert</div>
              <div className="mono-num mt-1.5 text-[13.5px] font-bold text-teal-300">
                {timeline.shared_first_alert_at ? formatIST(timeline.shared_first_alert_at) : 'Not detected by cutoff'}
              </div>
            </div>
            <div className="panel-card p-4">
              <div className="text-[10.5px] text-slate-400">Shared Lead Time</div>
              <div className="mono-num mt-1.5 text-[18px] font-bold text-emerald-300">
                {timeline.lead_time_minutes !== null && timeline.lead_time_minutes !== undefined
                  ? `${timeline.lead_time_minutes} min`
                  : timeline.status === 'shared_only'
                    ? 'Shared only'
                    : '—'}
              </div>
              <div className="mt-0.5 text-[10px] text-slate-500">Sampling: {timeline.sampling_interval_hours}h grid</div>
            </div>
          </div>

          <div className="panel-card p-4">
            <h3 className="text-[14px] font-semibold text-slate-100">
              Chronological Score Trajectory: {timeline.home_bank} vs Shared Cross-Bank
            </h3>
            <p className="mb-3 text-[11px] text-slate-400">Observation cutoff: {formatIST(timeline.horizon_end)}. {timeline.disclaimer}</p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={timeline.points} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                  <XAxis dataKey="label_ist" tick={{ fill: '#64748b', fontSize: 10 }} interval={3} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
                  <Legend wrapperStyle={{ fontSize: '11.5px' }} />
                  <ReferenceLine y={timeline.operational_threshold} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'HIGH ≥65', fill: '#fca5a5', fontSize: 10, position: 'insideTopRight' }} />
                  <Line type="monotone" dataKey="home_score" name={`${timeline.home_bank} Local`} stroke="#f59e0b" strokeWidth={2.2} dot={{ r: 2.5 }} />
                  <Line type="monotone" dataKey="shared_score" name="Shared Cross-Bank" stroke="#38bdf8" strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* ── NOVELTY D: MINIMAL COLLABORATIVE EVIDENCE PACKET TAB ── */}
      {subMode === 'packet' && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          <div className="panel-card p-4 space-y-4 xl:col-span-5">
            <div>
              <h3 className="text-[14px] font-semibold text-slate-100">Data-Minimization Packet Builder</h3>
              <p className="text-[11px] text-slate-400">
                Allowlisted synthetic bank-to-bank summary. Names, analyst notes, and unrelated accounts are stripped automatically.
              </p>
            </div>

            <div className="space-y-2 text-[12px]">
              <label className="block text-slate-300">
                Recipient Institution
                <select value={pktRecipient} onChange={(e) => setPktRecipient(e.target.value)} className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-1.5 font-mono text-[12px] text-slate-100">
                  {scenario.banks.map((b) => (
                    <option key={b.bank_id} value={b.bank_id}>{b.display_name} ({b.bank_id})</option>
                  ))}
                </select>
              </label>

              <div className="space-y-1.5 pt-2">
                <div className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-400">Optional Fields (Off by Default for Sensitive Data)</div>
                {[
                  { label: 'Include exact transaction amounts (paise)', checked: pktAmounts, set: setPktAmounts },
                  { label: 'Include expanded downstream path refs', checked: pktExpanded, set: setPktExpanded },
                  { label: 'Include UTC event timestamps', checked: pktTimestamps, set: setPktTimestamps },
                  { label: 'Include review status flag', checked: pktReview, set: setPktReview },
                ].map((opt) => (
                  <label key={opt.label} className="flex items-center gap-2 rounded-lg border border-line bg-surface/70 px-3 py-2 cursor-pointer text-[11.5px] text-slate-200">
                    <input type="checkbox" checked={opt.checked} onChange={(e) => opt.set(e.target.checked)} className="accent-sky-400" />
                    <span>{opt.label}</span>
                  </label>
                ))}
              </div>
            </div>

            {packetResp && (
              <div className="rounded-lg border border-teal-500/35 bg-teal-500/10 p-3 space-y-1.5">
                <div className="text-[10.5px] font-bold uppercase tracking-wider text-teal-300">Recipient-Side Preview ({pktRecipient})</div>
                <p className="text-[11.5px] text-slate-200 leading-relaxed">{packetResp.recipient_summary}</p>
                <div className="text-[10px] text-slate-400">
                  Evidence completeness: <strong className="mono-num text-slate-200">{packetResp.packet.completeness_pct}%</strong> · Omitted:{' '}
                  <span className="font-mono">{packetResp.packet.omitted_fields.join(', ')}</span>
                </div>
              </div>
            )}

            <button onClick={handleDownloadPacket} disabled={!packetResp} className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 py-2 text-[12px] font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50">
              <Download className="h-4 w-4" /> Download Scoped Packet JSON
            </button>
          </div>

          <div className="panel-card p-4 space-y-3 xl:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-[13.5px] font-semibold text-slate-100">
                  Packet JSON Preview {packetResp && <span className="font-mono text-[11.5px] text-sky-300">({packetResp.packet.packet_id})</span>}
                </h3>
                {packetResp && (
                  <div className="mt-0.5 flex items-center gap-2 font-mono text-[10px] text-slate-400">
                    <span>SHA-256 checksum: {packetResp.packet.integrity_sha256.slice(0, 20)}...</span>
                    <button
                      onClick={() => {
                        navigator.clipboard?.writeText(packetResp.packet.integrity_sha256)
                        setCopiedSha(true)
                        setTimeout(() => setCopiedSha(false), 1500)
                      }}
                      className="inline-flex items-center gap-1 text-sky-400 hover:underline"
                    >
                      {copiedSha ? <CheckCircle2 className="h-3 w-3" /> : <Copy className="h-3 w-3" />} {copiedSha ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                )}
              </div>
              {packetResp?.packet.collaboration_derived && (
                <span className="rounded bg-indigo-500/20 px-2 py-0.5 text-[10px] font-semibold text-indigo-300 ring-1 ring-indigo-500/30">
                  Collaboration-Derived
                </span>
              )}
            </div>
            <pre className="max-h-[430px] overflow-auto rounded-lg border border-line bg-[#060911] p-3 font-mono text-[10.5px] leading-relaxed text-sky-200">
              {packetResp ? JSON.stringify(packetResp.packet, null, 2) : loading ? 'Generating allowlisted packet...' : 'Select an account visible in the active scope.'}
            </pre>
            {packetResp && <p className="text-[10px] text-slate-500 italic">{packetResp.packet.disclaimer}</p>}
          </div>
        </div>
      )}

      {/* ── MERCHANT COMPARE TAB ── */}
      {subMode === 'compare' && (
        <div className="space-y-4">
          <div className="panel-card flex flex-wrap items-center justify-between gap-3 p-3.5">
            <div className="flex flex-wrap items-center gap-3 text-[12px]">
              <div className="flex items-center gap-2">
                <span className="text-slate-400">Left:</span>
                <select value={accountId} onChange={(e) => onSelectAccount(e.target.value)} className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-[11px] text-slate-100">
                  {snapshot?.top_alerts.map((a) => (
                    <option key={a.account_id} value={a.account_id}>{a.account_id} — {a.display_name} ({a.score.toFixed(0)})</option>
                  ))}
                  {!snapshot?.top_alerts.some((a) => a.account_id === accountId) && <option value={accountId}>{accountId}</option>}
                </select>
              </div>
              <span className="text-slate-500 font-semibold">VS</span>
              <div className="flex items-center gap-2">
                <span className="text-slate-400">Right:</span>
                <select value={effRightId} onChange={(e) => onCompareRightChange(e.target.value)} className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-[11px] text-slate-100">
                  {scenario.hero_merchant_id && <option value={scenario.hero_merchant_id}>{scenario.hero_merchant_id} — Legitimate Retail Hub</option>}
                  {scenario.hero_flash_merchant_id && <option value={scenario.hero_flash_merchant_id}>{scenario.hero_flash_merchant_id} — Flash-Sale Stress Merchant</option>}
                  {snapshot?.top_alerts.map((a) => (
                    <option key={`r-${a.account_id}`} value={a.account_id}>{a.account_id} — {a.display_name} ({a.score.toFixed(0)})</option>
                  ))}
                </select>
              </div>
            </div>
            {scenario.hero_flash_merchant_id && (
              <button onClick={() => onCompareRightChange(scenario.hero_flash_merchant_id!)} className="inline-flex items-center gap-1.5 rounded-lg border border-teal-500/35 bg-teal-500/12 px-2.5 py-1.5 text-[11px] font-medium text-teal-200 hover:bg-teal-500/20">
                <Store className="h-3.5 w-3.5" /> Test Flash-Sale Merchant
              </button>
            )}
          </div>

          {compareData && (
            <>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
                {compareData.contrast_highlights.map((txt, idx) => (
                  <div key={idx} className="rounded-lg border border-line bg-surface/80 p-3 text-[11px] text-slate-300">{txt}</div>
                ))}
              </div>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {[compareData.left, compareData.right].map((item, idx) => (
                  <div key={item.account_id} className={`panel-card p-4 border-t-2 ${idx === 0 ? 'border-t-red-500/70' : 'border-t-emerald-500/70'}`}>
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-mono text-[10.5px] text-slate-400">{item.account_id} · {item.bank_id} · {item.account_type}</div>
                        <h3 className="text-[15.5px] font-bold text-slate-50">{item.display_name}</h3>
                      </div>
                      <RiskBadge level={item.level} score={item.score} />
                    </div>
                    <div className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
                      <div className="rounded-lg bg-surface p-2.5 border border-line"><div className="text-[9.5px] text-slate-400">Inbound</div><div className="mono-num font-semibold text-slate-100">{formatINR(item.in_amount_paise, true)}</div></div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line"><div className="text-[9.5px] text-slate-400">Unique Senders</div><div className="mono-num font-semibold text-slate-100">{item.unique_senders}</div></div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line"><div className="text-[9.5px] text-slate-400">Median Dwell</div><div className="mono-num font-semibold text-slate-100">{formatDwell(item.median_dwell_minutes)}</div></div>
                    </div>
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {item.reason_codes.map((rc) => (
                        <span key={rc} className="rounded bg-elevated px-2 py-0.5 text-[10px] text-slate-300">{humanReason(rc)}</span>
                      ))}
                      {item.merchant_reduction > 0 && (
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300">Offset −{item.merchant_reduction.toFixed(1)}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="panel-card p-4">
                <h3 className="mb-3 text-[13.5px] font-semibold text-slate-100">Signal Contribution Breakdown</h3>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={compareChartData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                      <XAxis dataKey="family" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={{ stroke: '#1f2d47' }} tickLine={false} />
                      <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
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
