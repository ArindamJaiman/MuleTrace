import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Clock,
  FlaskConical,
  Gauge,
  Layers,
  ShieldCheck,
  Sliders,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../../api/client'
import type { EvaluationResponse } from '../../types'
import { formatPct, humanReason } from '../../utils/format'

const MODE_COLORS: Record<string, string> = {
  local_rules_baseline: '#64748b',
  local_behavioral_baseline: '#94a3b8',
  local_graph_aware: '#818cf8',
  cross_bank_graph_aware: '#38bdf8',
  isolation_forest: '#f59e0b',
}

export const EvaluationView: React.FC = () => {
  const [dataset, setDataset] = useState<string>('eval_heldout')
  const [threshold, setThreshold] = useState<number>(55)
  const [policyView, setPolicyView] = useState<'operational' | 'score'>('operational')
  const [selectedMode, setSelectedMode] = useState<string>('cross_bank_graph_aware')
  const [data, setData] = useState<EvaluationResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getEvaluation(dataset, threshold)
      .then((res) => {
        if (!cancelled) {
          setData(res)
          setLoading(false)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to run evaluation')
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [dataset, threshold])

  const shownModes = data ? (policyView === 'operational' ? data.operational_modes : data.modes) : []
  const activeBlock = shownModes.find((m) => m.mode === selectedMode) || shownModes[shownModes.length - 1]

  const barData = shownModes.map((m) => ({
    name: m.label.replace(' (Experimental)', ' (Exp.)').replace(' Baseline', ''),
    Precision: Number(((m.precision ?? 0) * 100).toFixed(1)),
    Recall: Number(((m.recall ?? 0) * 100).toFixed(1)),
    F1: Number(((m.f1 ?? 0) * 100).toFixed(1)),
  }))

  const cbSweepSource = shownModes.find((m) => m.mode === 'cross_bank_graph_aware')
  const locSweepSource = shownModes.find((m) => m.mode === 'local_graph_aware')
  const prData =
    cbSweepSource?.pr_curve.map((pt, idx) => ({
      threshold: pt.threshold,
      'Shared Precision': Number((pt.precision * 100).toFixed(1)),
      'Shared Recall': Number((pt.recall * 100).toFixed(1)),
      'Local Recall': Number(((locSweepSource?.pr_curve[idx]?.recall ?? 0) * 100).toFixed(1)),
    })) || []

  return (
    <div className="space-y-4 p-5">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-50">Evaluation Lab (V2)</h1>
          <p className="mt-0.5 text-[12px] text-slate-400">
            Deterministically verified operational alerts, score-cutoff experiments, stronger behavioral baselines, feature ablations & detection lead times.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Policy Toggle */}
          <div className="flex rounded-lg border border-line bg-[#0a101d] p-0.5 text-[11px]">
            <button
              onClick={() => setPolicyView('operational')}
              className={`rounded-md px-2.5 py-1 font-semibold transition-colors ${
                policyView === 'operational' ? 'bg-sky-500/25 text-sky-200 ring-1 ring-sky-400/40' : 'text-slate-400'
              }`}
            >
              Operational (≥65 + ≥2 fam)
            </button>
            <button
              onClick={() => setPolicyView('score')}
              className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                policyView === 'score' ? 'bg-amber-500/20 text-amber-200 ring-1 ring-amber-400/40' : 'text-slate-400'
              }`}
            >
              Score Cutoff ({threshold})
            </button>
          </div>

          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1 text-[11.5px]">
            <FlaskConical className="h-3.5 w-3.5 text-sky-400" />
            <select value={dataset} onChange={(e) => setDataset(e.target.value)} aria-label="Select evaluation dataset" className="bg-transparent font-medium text-slate-100 outline-none">
              <option value="eval_heldout">Held-Out (seed 2026)</option>
              <option value="eval_heldout_b">Held-Out B (seed 777)</option>
              <option value="challenge_blind">Blind Challenge (seed 314159)</option>
              <option value="eval_dev">Development (seed 101)</option>
            </select>
          </div>

          {policyView === 'score' && (
            <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1 text-[11.5px]">
              <Sliders className="h-3.5 w-3.5 text-amber-400" />
              <input type="range" min={25} max={85} step={5} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} className="timeline-slider w-20" />
              <span className="mono-num w-6 text-right font-bold text-amber-300">{threshold}</span>
            </div>
          )}
        </div>
      </div>

      {error && <div className="rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">{error}</div>}
      {loading && !data && <div className="panel-card p-10 text-center text-[13px] text-slate-400">Running multi-seed evaluation, ablations & detection timeline...</div>}

      {data && (
        <>
          {/* Meta + 10K-tx Benchmark + Pooled Held-Out Banner */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="panel-card flex flex-wrap items-center justify-between gap-2 px-4 py-3 lg:col-span-5">
              <div className="flex items-center gap-2.5">
                <Layers className="h-4 w-4 text-sky-400" />
                <div>
                  <div className="text-[12px] font-semibold text-slate-100">{data.dataset_id} · seed {data.seed}</div>
                  <div className="mono-num text-[10.5px] text-slate-400">{data.account_count} accts (+{data.total_positives}/−{data.total_negatives}, {data.merchant_count} merch) · {data.transaction_count.toLocaleString('en-IN')} tx</div>
                </div>
              </div>
              <div className="mono-num text-[10px] text-slate-400">Policy {data.policy_version}</div>
            </div>

            {data.pooled_summary && (
              <div className="panel-card flex items-center justify-between px-4 py-3 lg:col-span-4 border-sky-500/30">
                <div>
                  <div className="text-[11px] font-semibold text-sky-300">Pooled Held-Out + Blind (Operational)</div>
                  <div className="mono-num text-[10px] text-slate-400">TP={data.pooled_summary.tp} FP={data.pooled_summary.fp} FN={data.pooled_summary.fn} · mFP={data.pooled_summary.merchant_fp}/{data.pooled_summary.merchant_total}</div>
                </div>
                <div className="mono-num text-right text-[13px] font-bold text-slate-50">
                  F1 {formatPct(data.pooled_summary.f1 as number | null, 1)}
                </div>
              </div>
            )}

            {data.benchmark && (
              <div className="panel-card flex items-center justify-between gap-2 px-4 py-3 lg:col-span-3 border-emerald-500/30">
                <div className="flex items-center gap-2">
                  <Gauge className="h-4 w-4 text-emerald-300" />
                  <div>
                    <div className="text-[11px] font-semibold text-slate-100">Scale Benchmark (3 trials)</div>
                    <div className="mono-num text-[10px] text-slate-400">{data.benchmark.account_count} accts · {data.benchmark.transaction_count.toLocaleString('en-IN')} tx</div>
                  </div>
                </div>
                <div className="text-right">
                  <div className="mono-num text-[15px] font-bold text-emerald-300">{data.benchmark.pipeline_compute_ms.toFixed(0)} ms</div>
                  <div className="text-[9.5px] text-emerald-400 inline-flex items-center gap-0.5"><CheckCircle2 className="h-2.5 w-2.5" /> p95 {data.benchmark.p95_compute_ms.toFixed(0)}ms</div>
                </div>
              </div>
            )}
          </div>

          {/* Mode Cards */}
          <div className={`grid grid-cols-1 gap-3 md:grid-cols-2 ${shownModes.length >= 5 ? 'xl:grid-cols-5' : 'xl:grid-cols-3'}`}>
            {shownModes.map((m) => {
              const active = selectedMode === m.mode
              return (
                <button
                  key={m.mode}
                  onClick={() => setSelectedMode(m.mode)}
                  className={`panel-card p-3.5 text-left transition-all ${active ? 'ring-2 ring-sky-400/70 bg-elevated/80' : 'hover:border-slate-500/60'}`}
                >
                  <div className="flex items-center justify-between text-[10px] text-slate-400">
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: MODE_COLORS[m.mode] || '#94a3b8' }} />
                    <span className="mono-num">th={m.threshold}{m.family_gate_applied ? '+2f' : ''} · {m.compute_latency_ms.toFixed(0)}ms</span>
                  </div>
                  <div className="mt-1.5 text-[12.5px] font-bold text-slate-50">{m.label}</div>
                  <div className="mt-2.5 grid grid-cols-3 gap-1.5 text-center">
                    <div className="rounded bg-surface py-1 border border-line"><div className="text-[9px] text-slate-400">P</div><div className="mono-num text-[12.5px] font-bold text-slate-100">{formatPct(m.precision, 1)}</div></div>
                    <div className="rounded bg-surface py-1 border border-line"><div className="text-[9px] text-slate-400">R</div><div className="mono-num text-[12.5px] font-bold text-sky-300">{formatPct(m.recall, 1)}</div></div>
                    <div className="rounded bg-surface py-1 border border-line"><div className="text-[9px] text-slate-400">F1</div><div className="mono-num text-[12.5px] font-bold text-indigo-300">{formatPct(m.f1, 1)}</div></div>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[10.5px]">
                    <span className="text-slate-400">Alerts: <span className="mono-num text-slate-200">{m.flagged_count}</span></span>
                    <span className={m.merchant_false_positives === 0 ? 'text-emerald-300 font-semibold' : 'text-amber-300 font-semibold'}>
                      mFP {m.merchant_false_positives}/{m.merchant_total}
                    </span>
                  </div>
                  {m.matched_budget_k != null && (
                    <div className="mt-1 flex items-center justify-between border-t border-line/60 pt-1 text-[9.5px] text-slate-400">
                      <span>Top-{m.matched_budget_k} R</span>
                      <span className="mono-num text-slate-200 font-semibold">{formatPct(m.matched_budget_recall, 1)}</span>
                    </div>
                  )}
                </button>
              )
            })}
          </div>

          {/* Charts + Confusion Matrix */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <div className="panel-card p-4 xl:col-span-5">
              <h2 className="text-[13.5px] font-semibold text-slate-100">Mode Comparison (%)</h2>
              <div className="mt-2 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barData} margin={{ top: 6, right: 6, left: -18, bottom: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 9.2 }} axisLine={{ stroke: '#1f2d47' }} tickLine={false} interval={0} angle={-8} textAnchor="end" />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '10.5px' }} />
                    <Bar dataKey="Precision" fill="#818cf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Recall" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="F1" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="panel-card p-4 xl:col-span-4">
              <h2 className="text-[13.5px] font-semibold text-slate-100">Threshold Sweep (%)</h2>
              <div className="mt-2 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={prData} margin={{ top: 6, right: 6, left: -18, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                    <XAxis dataKey="threshold" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '10.5px' }} />
                    <Line type="monotone" dataKey="Shared Precision" stroke="#818cf8" strokeWidth={2} dot={{ r: 2.5 }} />
                    <Line type="monotone" dataKey="Shared Recall" stroke="#38bdf8" strokeWidth={2.2} dot={{ r: 2.5 }} />
                    <Line type="monotone" dataKey="Local Recall" stroke="#f59e0b" strokeWidth={1.8} strokeDasharray="4 4" dot={{ r: 2 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {activeBlock && (
              <div className="panel-card p-4 xl:col-span-3 flex flex-col justify-between">
                <div>
                  <h2 className="text-[13.5px] font-semibold text-slate-100">Confusion Matrix</h2>
                  <p className="text-[10.5px] text-slate-400">{activeBlock.label}</p>
                </div>
                <div className="my-2 grid grid-cols-2 gap-2 text-center">
                  <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/12 p-2.5"><div className="text-[9.5px] text-emerald-300 font-semibold">TP</div><div className="mono-num text-xl font-bold text-emerald-200">{activeBlock.confusion_matrix.tp}</div></div>
                  <div className="rounded-lg border border-amber-500/35 bg-amber-500/12 p-2.5"><div className="text-[9.5px] text-amber-300 font-semibold">FP</div><div className="mono-num text-xl font-bold text-amber-200">{activeBlock.confusion_matrix.fp}</div></div>
                  <div className="rounded-lg border border-red-500/35 bg-red-500/12 p-2.5"><div className="text-[9.5px] text-red-300 font-semibold">FN</div><div className="mono-num text-xl font-bold text-red-200">{activeBlock.confusion_matrix.fn}</div></div>
                  <div className="rounded-lg border border-line bg-surface p-2.5"><div className="text-[9.5px] text-slate-400 font-semibold">TN</div><div className="mono-num text-xl font-bold text-slate-200">{activeBlock.confusion_matrix.tn}</div></div>
                </div>
                <div className="text-[10px] text-slate-500">Tie policy: {activeBlock.tie_policy}</div>
              </div>
            )}
          </div>

          {/* Ablations + Detection Timeline Aggregate */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <div className="panel-card overflow-hidden xl:col-span-7">
              <div className="border-b border-line px-4 py-2.5">
                <h2 className="text-[13.5px] font-semibold text-slate-100">Feature-Family Ablations (Frozen Operational Policy, No Recalibration)</h2>
              </div>
              <table className="w-full text-left text-[11.5px]">
                <thead className="bg-elevated/60 text-[9.5px] uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Removed Family</th>
                    <th className="px-2 py-2 text-right">Prec.</th>
                    <th className="px-2 py-2 text-right">Recall</th>
                    <th className="px-2 py-2 text-right">F1</th>
                    <th className="px-2 py-2 text-right">Δ F1</th>
                    <th className="px-3 py-2 text-right">Merch FP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {data.ablations.map((ab) => (
                    <tr key={ab.ablation_id}>
                      <td className="px-4 py-2 font-medium text-slate-200">{ab.label}</td>
                      <td className="px-2 py-2 mono-num text-right text-slate-300">{formatPct(ab.precision, 1)}</td>
                      <td className="px-2 py-2 mono-num text-right text-sky-300">{formatPct(ab.recall, 1)}</td>
                      <td className="px-2 py-2 mono-num text-right font-semibold text-slate-100">{formatPct(ab.f1, 1)}</td>
                      <td className={`px-2 py-2 mono-num text-right font-semibold ${(ab.delta_f1_vs_full ?? 0) < 0 ? 'text-red-300' : 'text-emerald-300'}`}>
                        {ab.delta_f1_vs_full != null ? `${ab.delta_f1_vs_full > 0 ? '+' : ''}${(ab.delta_f1_vs_full * 100).toFixed(1)}pp` : '—'}
                      </td>
                      <td className="px-3 py-2 mono-num text-right text-slate-200">{ab.merchant_false_positives}/{ab.merchant_total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {data.detection_timeline_summary && (
              <div className="panel-card p-4 space-y-3 xl:col-span-5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-teal-400" />
                    <h2 className="text-[13.5px] font-semibold text-slate-100">Cohort Detection Timing ({data.detection_timeline_summary.sampling_interval_hours}h grid)</h2>
                  </div>
                  <span className="mono-num text-[10px] text-slate-400">n={data.detection_timeline_summary.total_planted_mules} mules</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-center">
                  <div className="rounded-lg border border-sky-500/35 bg-sky-500/12 p-2.5"><div className="text-[9.5px] text-sky-300">Both Detected</div><div className="mono-num text-xl font-bold text-slate-50">{data.detection_timeline_summary.both_detected}</div></div>
                  <div className="rounded-lg border border-teal-500/35 bg-teal-500/12 p-2.5"><div className="text-[9.5px] text-teal-300">Shared-Only Detected</div><div className="mono-num text-xl font-bold text-teal-200">{data.detection_timeline_summary.shared_only}</div></div>
                  <div className="rounded-lg border border-line bg-surface p-2.5"><div className="text-[9.5px] text-slate-400">Local-Only</div><div className="mono-num text-xl font-bold text-slate-300">{data.detection_timeline_summary.local_only}</div></div>
                  <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-2.5"><div className="text-[9.5px] text-red-300">Neither (Censored)</div><div className="mono-num text-xl font-bold text-red-200">{data.detection_timeline_summary.neither_detected}</div></div>
                </div>
                <div className="text-[11px] text-slate-400">
                  Joint median lead: <strong className="mono-num text-slate-200">{data.detection_timeline_summary.median_lead_time_minutes ?? '—'}m</strong> · p90:{' '}
                  <strong className="mono-num text-slate-200">{data.detection_timeline_summary.p90_lead_time_minutes ?? '—'}m</strong> · Undetected cases are never coerced to finite lead times.
                </div>
              </div>
            )}
          </div>

          {/* Multi-Seed + Error Transparency */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <div className="panel-card overflow-hidden xl:col-span-5">
              <div className="border-b border-line px-4 py-2.5">
                <h2 className="text-[13.5px] font-semibold text-slate-100">Multi-Seed & Blind Cohort Summary (Operational)</h2>
              </div>
              <table className="w-full text-left text-[11px]">
                <thead className="bg-elevated/60 text-[9.5px] uppercase text-slate-400">
                  <tr><th className="px-3 py-2">Dataset</th><th className="px-2 py-2 text-right">Loc R</th><th className="px-2 py-2 text-right">Sh P</th><th className="px-2 py-2 text-right">Sh R</th><th className="px-2 py-2 text-right">mFP</th></tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {data.multi_seed_summary.map((row) => (
                    <tr key={String(row.dataset_id)} className={row.dataset_id === data.dataset_id ? 'bg-sky-500/8' : ''}>
                      <td className="px-3 py-2"><div className="font-mono font-semibold text-slate-100">{row.dataset_id}</div><div className="text-[9.5px] text-slate-500">{row.split} · seed {row.seed}</div></td>
                      <td className="px-2 py-2 mono-num text-right text-slate-300">{formatPct(row.local_op_recall as number | null, 1)}</td>
                      <td className="px-2 py-2 mono-num text-right text-indigo-300">{formatPct(row.shared_op_precision as number | null, 1)}</td>
                      <td className="px-2 py-2 mono-num text-right font-semibold text-sky-300">{formatPct(row.shared_op_recall as number | null, 1)}</td>
                      <td className="px-2 py-2 mono-num text-right text-emerald-300">{row.merchant_fp_shared_op}/{row.merchant_total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="border-t border-line bg-surface/50 px-3 py-2 text-[10px] text-slate-400">
                <ShieldCheck className="mr-1 inline h-3 w-3 text-emerald-400" /> {data.disclaimer}
              </div>
            </div>

            <div className="panel-card overflow-hidden xl:col-span-7">
              <div className="border-b border-line px-4 py-2.5">
                <h2 className="text-[13.5px] font-semibold text-slate-100">Sample Error Analysis (Operational Policy)</h2>
              </div>
              <div className="overflow-x-auto max-h-60 overflow-y-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="sticky top-0 bg-elevated text-[9.5px] uppercase text-slate-400">
                    <tr><th className="px-3 py-2">Class</th><th className="px-3 py-2">Account</th><th className="px-3 py-2">Pattern</th><th className="px-2 py-2 text-right">Score</th><th className="px-3 py-2">Reasons</th></tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {data.examples.map((ex) => (
                      <tr key={ex.account_id} className="hover:bg-slate-800/35">
                        <td className="px-3 py-1.5"><span className={`rounded px-1.5 py-0.5 font-mono text-[9.5px] font-bold ${ex.classification === 'FP' ? 'bg-amber-500/20 text-amber-300' : ex.classification === 'FN' ? 'bg-red-500/20 text-red-300' : 'bg-emerald-500/20 text-emerald-300'}`}>{ex.classification}</span></td>
                        <td className="px-3 py-1.5 font-mono text-slate-200">{ex.account_id} <span className="text-slate-500">({ex.bank_id})</span></td>
                        <td className="px-3 py-1.5 font-mono text-slate-300">{ex.pattern_id}</td>
                        <td className="px-2 py-1.5 mono-num text-right font-semibold text-slate-100">{ex.score.toFixed(1)}</td>
                        <td className="px-3 py-1.5"><div className="flex flex-wrap gap-1">{ex.reason_codes.slice(0, 2).map((rc) => <span key={rc} className="rounded bg-surface px-1.5 py-0.5 text-[9.5px] text-slate-300">{humanReason(rc)}</span>)}</div></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
