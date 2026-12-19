import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Cpu,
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
  local_graph_aware: '#818cf8',
  cross_bank_graph_aware: '#38bdf8',
  isolation_forest: '#f59e0b',
}

export const EvaluationView: React.FC = () => {
  const [dataset, setDataset] = useState<string>('eval_heldout')
  const [threshold, setThreshold] = useState<number>(55)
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

  const activeBlock = data?.modes.find((m) => m.mode === selectedMode) || data?.modes[2]

  const barData =
    data?.modes.map((m) => ({
      name: m.label.replace(' (Experimental)', ' (Exp.)'),
      Precision: Number(((m.precision ?? 0) * 100).toFixed(1)),
      Recall: Number(((m.recall ?? 0) * 100).toFixed(1)),
      F1: Number(((m.f1 ?? 0) * 100).toFixed(1)),
    })) || []

  // Combine PR curve across threshold ticks
  const prData =
    data?.modes[2]?.pr_curve.map((pt, idx) => ({
      threshold: pt.threshold,
      'Shared Recall': Number((pt.recall * 100).toFixed(1)),
      'Shared Precision': Number((pt.precision * 100).toFixed(1)),
      'Local Recall': Number(((data.modes[1]?.pr_curve[idx]?.recall ?? 0) * 100).toFixed(1)),
    })) || []

  return (
    <div className="space-y-5 p-5">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-50">
            Evaluation Lab
          </h1>
          <p className="mt-0.5 text-[12.5px] text-slate-400">
            Measured account-level metrics on reproducible held-out synthetic scenarios with strictly isolated ground-truth labels.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px]">
            <FlaskConical className="h-3.5 w-3.5 text-sky-400" />
            <select
              value={dataset}
              onChange={(e) => setDataset(e.target.value)}
              className="bg-transparent font-medium text-slate-100 outline-none"
            >
              <option value="eval_heldout">Held-Out Set (seed 2026)</option>
              <option value="eval_heldout_b">Held-Out Set B (seed 777)</option>
              <option value="eval_dev">Development Set (seed 101)</option>
            </select>
          </div>

          <div className="flex items-center gap-2.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px]">
            <Sliders className="h-3.5 w-3.5 text-amber-400" />
            <span className="text-slate-400">Threshold:</span>
            <input
              type="range"
              min={25}
              max={85}
              step={5}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="timeline-slider w-24"
            />
            <span className="mono-num w-6 text-right font-bold text-sky-300">{threshold}</span>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">
          {error}
        </div>
      )}

      {loading && !data && (
        <div className="panel-card p-10 text-center text-[13px] text-slate-400">
          Running reproducible evaluation across all 4 detection modes...
        </div>
      )}

      {data && (
        <>
          {/* Dataset Meta + Scale Benchmark Strip */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="panel-card flex flex-wrap items-center justify-between gap-3 px-4 py-3 lg:col-span-8">
              <div className="flex items-center gap-3">
                <Layers className="h-5 w-5 text-sky-400" />
                <div>
                  <div className="text-[12.5px] font-semibold text-slate-100">
                    {data.dataset_id} · Seed {data.seed}
                  </div>
                  <div className="mono-num text-[11px] text-slate-400">
                    {data.account_count} accounts ({data.total_positives} planted mules, {data.total_negatives} legitimate, {data.merchant_count} merchants) · {data.transaction_count.toLocaleString('en-IN')} tx
                  </div>
                </div>
              </div>
              <div className="text-right text-[10.5px] text-slate-400">
                <div>Python {data.runtime_info.python} · {data.runtime_info.platform}</div>
                <div className="mono-num text-slate-300">API response: {data.api_response_ms.toFixed(0)} ms</div>
              </div>
            </div>

            {data.benchmark && (
              <div className="panel-card flex items-center justify-between gap-3 px-4 py-3 lg:col-span-4 border-emerald-500/30">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-300">
                    <Gauge className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="text-[11.5px] font-semibold text-slate-100">
                      1K-Account Scale Benchmark
                    </div>
                    <div className="mono-num text-[10.5px] text-slate-400">
                      {data.benchmark.account_count} accts · {data.benchmark.transaction_count.toLocaleString('en-IN')} tx
                    </div>
                  </div>
                </div>
                <div className="text-right">
                  <div className="mono-num text-[16px] font-bold text-emerald-300">
                    {data.benchmark.pipeline_compute_ms.toFixed(0)} ms
                  </div>
                  <div className="inline-flex items-center gap-1 text-[10px] font-semibold text-emerald-400">
                    <CheckCircle2 className="h-3 w-3" />
                    {data.benchmark.under_2s_target ? '< 2s target' : '> 2s target'}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* 4-Mode Comparison Cards */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
            {data.modes.map((m) => {
              const active = selectedMode === m.mode
              return (
                <button
                  key={m.mode}
                  onClick={() => setSelectedMode(m.mode)}
                  className={`panel-card p-4 text-left transition-all ${
                    active ? 'ring-2 ring-sky-400/70 bg-elevated/80' : 'hover:border-slate-500/60'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className="h-2.5 w-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: MODE_COLORS[m.mode] || '#94a3b8' }}
                    />
                    <span className="mono-num text-[10.5px] text-slate-400">
                      th={m.threshold} · {m.compute_latency_ms.toFixed(0)} ms
                    </span>
                  </div>
                  <div className="mt-2 text-[13.5px] font-bold text-slate-50">{m.label}</div>
                  <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                    <div className="rounded bg-surface/90 py-1.5 border border-line">
                      <div className="text-[9.5px] text-slate-400">Precision</div>
                      <div className="mono-num text-[13.5px] font-bold text-slate-100">
                        {formatPct(m.precision, 1)}
                      </div>
                    </div>
                    <div className="rounded bg-surface/90 py-1.5 border border-line">
                      <div className="text-[9.5px] text-slate-400">Recall</div>
                      <div className="mono-num text-[13.5px] font-bold text-sky-300">
                        {formatPct(m.recall, 1)}
                      </div>
                    </div>
                    <div className="rounded bg-surface/90 py-1.5 border border-line">
                      <div className="text-[9.5px] text-slate-400">F1</div>
                      <div className="mono-num text-[13.5px] font-bold text-indigo-300">
                        {formatPct(m.f1, 1)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-2.5 flex items-center justify-between text-[11px]">
                    <span className="text-slate-400">
                      FPR: <span className="mono-num text-slate-200">{formatPct(m.false_positive_rate, 1)}</span>
                    </span>
                    <span className={m.merchant_false_positives === 0 ? 'text-emerald-300 font-semibold' : 'text-amber-300 font-semibold'}>
                      Merch FP: {m.merchant_false_positives}/{m.merchant_total}
                    </span>
                  </div>
                  {m.matched_budget_k != null && (
                    <div className="mt-1.5 flex items-center justify-between border-t border-line/60 pt-1.5 text-[10px] text-slate-400">
                      <span>Matched Top-{m.matched_budget_k} Recall</span>
                      <span className="mono-num font-semibold text-slate-200">
                        {formatPct(m.matched_budget_recall, 1)}
                      </span>
                    </div>
                  )}
                </button>
              )
            })}
          </div>

          {/* Charts + Confusion Matrix Row */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            {/* Precision/Recall/F1 Bar Comparison */}
            <div className="panel-card p-4 xl:col-span-5">
              <h2 className="text-[14px] font-semibold text-slate-100">Mode Performance Comparison (%)</h2>
              <p className="mb-3 text-[11px] text-slate-400">
                Shared visibility captures multi-bank mule exit & relay accounts invisible to a single bank.
              </p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barData} margin={{ top: 8, right: 8, left: -16, bottom: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: '#94a3b8', fontSize: 9.5 }}
                      axisLine={{ stroke: '#1f2d47' }}
                      tickLine={false}
                      interval={0}
                      angle={-8}
                      textAnchor="end"
                    />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                    <Bar dataKey="Precision" fill="#818cf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Recall" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="F1" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Precision-Recall Threshold Sweep */}
            <div className="panel-card p-4 xl:col-span-4">
              <h2 className="text-[14px] font-semibold text-slate-100">Threshold Sweep: Local vs Shared (%)</h2>
              <p className="mb-3 text-[11px] text-slate-400">
                Recall advantage of cross-bank visibility across scoring thresholds
              </p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={prData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2d47" vertical={false} />
                    <XAxis dataKey="threshold" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={{ stroke: '#1f2d47' }} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f1729', border: '1px solid #2d4063', borderRadius: '8px', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="Shared Precision" stroke="#818cf8" strokeWidth={2} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="Shared Recall" stroke="#38bdf8" strokeWidth={2.2} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="Local Recall" stroke="#f59e0b" strokeWidth={1.8} strokeDasharray="4 4" dot={{ r: 2.5 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Interactive Confusion Matrix */}
            {activeBlock && (
              <div className="panel-card p-4 xl:col-span-3 flex flex-col justify-between">
                <div>
                  <h2 className="text-[14px] font-semibold text-slate-100">Confusion Matrix</h2>
                  <p className="text-[11px] text-slate-400">{activeBlock.label}</p>
                </div>
                <div className="my-3 grid grid-cols-2 gap-2.5 text-center">
                  <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/12 p-3">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-emerald-300">True Positive</div>
                    <div className="mono-num mt-1 text-2xl font-bold text-emerald-200">
                      {activeBlock.confusion_matrix.tp}
                    </div>
                  </div>
                  <div className="rounded-xl border border-amber-500/35 bg-amber-500/12 p-3">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-amber-300">False Positive</div>
                    <div className="mono-num mt-1 text-2xl font-bold text-amber-200">
                      {activeBlock.confusion_matrix.fp}
                    </div>
                  </div>
                  <div className="rounded-xl border border-red-500/35 bg-red-500/12 p-3">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-red-300">False Negative</div>
                    <div className="mono-num mt-1 text-2xl font-bold text-red-200">
                      {activeBlock.confusion_matrix.fn}
                    </div>
                  </div>
                  <div className="rounded-xl border border-line bg-surface p-3">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">True Negative</div>
                    <div className="mono-num mt-1 text-2xl font-bold text-slate-200">
                      {activeBlock.confusion_matrix.tn}
                    </div>
                  </div>
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>Flagged: <strong className="mono-num text-slate-200">{activeBlock.flagged_count}</strong></span>
                  <span className="inline-flex items-center gap-1">
                    <Cpu className="h-3 w-3 text-sky-400" />
                    <span className="mono-num text-slate-200">{activeBlock.compute_latency_ms.toFixed(1)} ms</span>
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Multi-Seed Generalization + Transparent Examples */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <div className="panel-card overflow-hidden xl:col-span-5">
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-[14px] font-semibold text-slate-100">Multi-Seed Generalization Summary</h2>
                <p className="text-[11px] text-slate-400">Independent synthetic seeds evaluated at threshold {threshold}</p>
              </div>
              <table className="w-full text-left text-[12px]">
                <thead className="bg-elevated/60 text-[10px] uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Dataset</th>
                    <th className="px-2 py-2 text-right">Local R</th>
                    <th className="px-2 py-2 text-right">Shared R</th>
                    <th className="px-2 py-2 text-right">Shared P</th>
                    <th className="px-3 py-2 text-right">Merch FP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {data.multi_seed_summary.map((row) => (
                    <tr key={row.dataset_id} className={row.dataset_id === data.dataset_id ? 'bg-sky-500/8' : ''}>
                      <td className="px-4 py-2.5">
                        <div className="font-mono text-[11px] font-semibold text-slate-100">{row.dataset_id}</div>
                        <div className="text-[10px] text-slate-500">seed {row.seed}</div>
                      </td>
                      <td className="px-2 py-2.5 mono-num text-right text-slate-300">{formatPct(row.local_recall, 1)}</td>
                      <td className="px-2 py-2.5 mono-num text-right font-semibold text-sky-300">{formatPct(row.shared_recall, 1)}</td>
                      <td className="px-2 py-2.5 mono-num text-right text-indigo-300">{formatPct(row.shared_precision, 1)}</td>
                      <td className="px-3 py-2.5 mono-num text-right font-semibold text-emerald-300">{row.merchant_fp_shared}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="border-t border-line bg-surface/50 px-4 py-2.5 text-[10.5px] text-slate-400">
                <ShieldCheck className="mr-1.5 inline h-3.5 w-3.5 text-emerald-400" />
                {data.disclaimer}
              </div>
            </div>

            {/* Concrete FP / FN / TP Case Transparency */}
            <div className="panel-card overflow-hidden xl:col-span-7">
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-[14px] font-semibold text-slate-100">
                  Transparent Error Analysis (Sample FP, FN & TP Cases)
                </h2>
                <p className="text-[11px] text-slate-400">
                  Cross-bank graph-aware outcomes illustrating why low-signal mules or one-off P2P bursts can be missed or over-flagged
                </p>
              </div>
              <div className="overflow-x-auto max-h-72 overflow-y-auto">
                <table className="w-full text-left text-[11.5px]">
                  <thead className="sticky top-0 bg-elevated text-[10px] uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="px-3 py-2">Outcome</th>
                      <th className="px-3 py-2">Account</th>
                      <th className="px-3 py-2">Pattern</th>
                      <th className="px-3 py-2 text-right">Score</th>
                      <th className="px-3 py-2">Reason Codes / Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {data.examples.map((ex) => (
                      <tr key={ex.account_id} className="hover:bg-slate-800/35">
                        <td className="px-3 py-2">
                          <span
                            className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                              ex.classification === 'FP'
                                ? 'bg-amber-500/20 text-amber-300'
                                : ex.classification === 'FN'
                                  ? 'bg-red-500/20 text-red-300'
                                  : 'bg-emerald-500/20 text-emerald-300'
                            }`}
                          >
                            {ex.classification}
                          </span>
                        </td>
                        <td className="px-3 py-2">
                          <div className="font-medium text-slate-100">{ex.display_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">{ex.account_id} ({ex.bank_id})</div>
                        </td>
                        <td className="px-3 py-2 font-mono text-[10.5px] text-slate-300">{ex.pattern_id}</td>
                        <td className="px-3 py-2 mono-num text-right font-semibold text-slate-100">{ex.score.toFixed(1)}</td>
                        <td className="px-3 py-2">
                          <div className="flex flex-wrap gap-1">
                            {ex.reason_codes.slice(0, 2).map((rc) => (
                              <span key={rc} className="rounded bg-surface px-1.5 py-0.5 text-[9.5px] text-slate-300 ring-1 ring-line">
                                {humanReason(rc)}
                              </span>
                            ))}
                            {ex.reason_codes.length === 0 && (
                              <span className="text-[10px] text-slate-500">Below trigger threshold</span>
                            )}
                          </div>
                        </td>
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
