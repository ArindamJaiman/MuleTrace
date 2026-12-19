import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Eye,
  EyeOff,
  RotateCcw,
  ShieldAlert,
  Store,
  XCircle,
  ToggleLeft,
  ToggleRight,
} from 'lucide-react'
import { api } from '../../api/client'
import type { ChallengePairDetail, ChallengePairSummary, ChallengeRevealResult } from '../../types'
import { formatDwell, formatINR, humanReason } from '../../utils/format'
import { RiskBadge } from '../../components/RiskBadge'

export const BlindChallengeView: React.FC = () => {
  const [pairs, setPairs] = useState<ChallengePairSummary[]>([])
  const [activePairId, setActivePairId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ChallengePairDetail | null>(null)
  const [revealResult, setRevealResult] = useState<ChallengeRevealResult | null>(null)
  const [disableMerchantContext, setDisableMerchantContext] = useState<boolean>(false)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const loadPairs = () => {
    setLoading(true)
    api
      .getChallengePairs()
      .then((list) => {
        setPairs(list)
        if (!activePairId && list.length > 0) setActivePairId(list[0].pair_id)
        setLoading(false)
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Failed to load blind challenge pairs')
        setLoading(false)
      })
  }

  useEffect(() => {
    loadPairs()
  }, [])

  useEffect(() => {
    if (!activePairId) return
    setRevealResult(null)
    setError(null)
    api
      .getChallengePairDetail(activePairId)
      .then((res) => setDetail(res))
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load pair detail'))
  }, [activePairId])

  const handleChoose = async (chosenId: string) => {
    if (!activePairId) return
    try {
      const res = await api.revealChallengePair(activePairId, chosenId)
      setRevealResult(res)
      loadPairs()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reveal failed')
    }
  }

  const handleReset = async () => {
    await api.resetChallenge()
    setRevealResult(null)
    loadPairs()
  }

  return (
    <div className="space-y-5 p-5">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-50">
              Blind Merchant Challenge Lab
            </h1>
            <span className="rounded-full bg-teal-500/15 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-teal-300 ring-1 ring-teal-500/30">
              seed 314159 · independent cohort
            </span>
          </div>
          <p className="mt-0.5 text-[12.5px] text-slate-400">
            Compare volume-matched neutral accounts with labels, names, and account types concealed. Choose which account to prioritize for review, then reveal synthetic ground truth.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setDisableMerchantContext((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-[11.5px] font-medium transition-colors ${
              disableMerchantContext
                ? 'border-amber-500/50 bg-amber-500/15 text-amber-200'
                : 'border-line bg-surface text-slate-200 hover:border-teal-500/45'
            }`}
            title="Controlled ablation: recompute score with merchant context offset disabled"
          >
            {disableMerchantContext ? <ToggleRight className="h-4 w-4 text-amber-300" /> : <ToggleLeft className="h-4 w-4 text-slate-400" />}
            <span>Merchant Context: {disableMerchantContext ? 'DISABLED (Ablation)' : 'ENABLED'}</span>
          </button>

          <button
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[11.5px] font-medium text-slate-300 hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset My Choices</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">
          {error}
        </div>
      )}

      {/* Pair Selector Pills */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {pairs.map((p) => {
          const active = activePairId === p.pair_id
          return (
            <button
              key={p.pair_id}
              onClick={() => setActivePairId(p.pair_id)}
              className={`panel-card p-3.5 text-left transition-all ${
                active ? 'ring-2 ring-teal-400/70 bg-elevated/80' : 'hover:border-slate-500/60'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10.5px] font-semibold text-teal-300">{p.pair_id}</span>
                {p.revealed ? (
                  <span className="inline-flex items-center gap-1 text-[10px] font-medium text-emerald-300">
                    <Eye className="h-3 w-3" /> Reviewed
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[10px] text-slate-400">
                    <EyeOff className="h-3 w-3" /> Blind
                  </span>
                )}
              </div>
              <div className="mt-1.5 text-[12.5px] font-semibold text-slate-100 leading-snug">{p.title}</div>
              <div className="mt-1.5 mono-num text-[10.5px] text-slate-400">
                {formatINR(p.left_volume_paise, true)} vs {formatINR(p.right_volume_paise, true)}
              </div>
            </button>
          )
        })}
      </div>

      {loading && !detail && (
        <div className="panel-card p-10 text-center text-[13px] text-slate-400">Loading blind challenge pairs...</div>
      )}

      {/* Active Blind Pair Comparison */}
      {detail && (
        <div className="space-y-4">
          {revealResult && (
            <div
              className={`rounded-xl border px-4 py-3.5 ${
                revealResult.correct_choice
                  ? 'border-emerald-500/40 bg-emerald-500/10'
                  : 'border-amber-500/40 bg-amber-500/10'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-[13.5px] font-bold text-slate-50">
                  {revealResult.correct_choice ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                  ) : (
                    <XCircle className="h-5 w-5 text-amber-400" />
                  )}
                  <span>
                    {revealResult.correct_choice
                      ? 'Your judgment matched the planted mule account!'
                      : 'Surprise! The chosen account was actually a legitimate business.'}
                  </span>
                </div>
                <span className="rounded bg-slate-900/70 px-2.5 py-1 text-[11px] font-medium text-sky-300 ring-1 ring-sky-500/30">
                  Model {revealResult.model_agreed_with_truth ? 'agreed' : 'disagreed'} with truth
                </span>
              </div>
              <p className="mt-1.5 text-[12px] text-slate-300">{revealResult.explanation}</p>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {[
              { side: 'A', data: detail.left, isMule: revealResult?.left_is_planted_mule, pat: revealResult?.left_pattern_id, name: revealResult?.left_display_name, type: revealResult?.left_account_type },
              { side: 'B', data: detail.right, isMule: revealResult?.right_is_planted_mule, pat: revealResult?.right_pattern_id, name: revealResult?.right_display_name, type: revealResult?.right_account_type },
            ].map(({ side, data, isMule, pat, name, type }) => {
              const displayedScore = disableMerchantContext ? data.score_without_merchant_context : data.score
              const dispLevel = displayedScore >= 65 ? 'high' : displayedScore >= 35 ? 'monitor' : 'low'
              return (
                <div
                  key={data.account_id}
                  className={`panel-card flex flex-col justify-between p-4 border-t-2 ${
                    revealResult
                      ? isMule
                        ? 'border-t-red-500'
                        : 'border-t-emerald-500'
                      : 'border-t-slate-600'
                  }`}
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-elevated px-2 py-0.5 font-mono text-[10.5px] font-bold text-slate-200">
                            Account {side}
                          </span>
                          <span className="font-mono text-[11px] text-sky-300">{data.account_id}</span>
                          <span className="font-mono text-[10.5px] text-slate-400">({data.bank_id})</span>
                        </div>
                        <div className="mt-1.5 text-[14px] font-bold text-slate-100">
                          {revealResult ? (
                            <span className="inline-flex items-center gap-1.5">
                              {isMule ? <ShieldAlert className="h-4 w-4 text-red-400" /> : <Store className="h-4 w-4 text-emerald-400" />}
                              {name}
                              <span className="font-mono text-[10.5px] font-normal text-slate-400">
                                ({type} · {pat})
                              </span>
                            </span>
                          ) : (
                            <span className="text-slate-400 italic">Name & type concealed until decision</span>
                          )}
                        </div>
                      </div>
                      <RiskBadge level={dispLevel} score={displayedScore} />
                    </div>

                    {disableMerchantContext && data.merchant_reduction > 0 && (
                      <div className="rounded bg-amber-500/12 px-2.5 py-1.5 text-[11px] text-amber-200 ring-1 ring-amber-500/30">
                        Ablation active: without retail offset (−{data.merchant_reduction.toFixed(1)} pts), score shifts from{' '}
                        <strong className="mono-num">{data.score.toFixed(1)}</strong> →{' '}
                        <strong className="mono-num">{data.score_without_merchant_context.toFixed(1)}</strong>.
                      </div>
                    )}

                    <div className="grid grid-cols-3 gap-2 text-[11px]">
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[9.5px] text-slate-400">Inbound / Outbound</div>
                        <div className="mono-num font-semibold text-slate-100">
                          {formatINR(data.in_amount_paise, true)} / {formatINR(data.out_amount_paise, true)}
                        </div>
                      </div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[9.5px] text-slate-400">Unique Senders</div>
                        <div className="mono-num font-semibold text-slate-100">{data.unique_senders} in / {data.unique_receivers} out</div>
                      </div>
                      <div className="rounded-lg bg-surface p-2.5 border border-line">
                        <div className="text-[9.5px] text-slate-400">Pass-Through / Dwell</div>
                        <div className="mono-num font-semibold text-slate-100">
                          {(data.pass_through_ratio * 100).toFixed(0)}% · {formatDwell(data.median_dwell_minutes)}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      {data.signals
                        .filter((s) => !(disableMerchantContext && s.signal_family === 'merchant_context'))
                        .map((sig) => (
                          <div key={sig.reason_code} className="flex items-center justify-between rounded bg-surface/80 px-2.5 py-1.5 text-[11px] border border-line/70">
                            <span className="text-slate-200">{humanReason(sig.reason_code)}</span>
                            <span className={`mono-num font-semibold ${sig.points < 0 ? 'text-emerald-300' : 'text-amber-300'}`}>
                              {sig.points > 0 ? `+${sig.points.toFixed(1)}` : sig.points.toFixed(1)}
                            </span>
                          </div>
                        ))}
                    </div>

                    <div className="text-[10.5px] text-slate-400">
                      Account opened <span className="mono-num text-slate-300">{data.opened_at.slice(0, 10)}</span> · Cross-bank tx:{' '}
                      <span className="mono-num text-slate-200">{data.cross_bank_tx_count}</span>
                    </div>
                  </div>

                  {!revealResult && (
                    <button
                      onClick={() => handleChoose(data.account_id)}
                      className="mt-4 w-full rounded-lg bg-sky-500/20 py-2 text-[12.5px] font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-sky-500/30 transition-colors"
                    >
                      Prioritize Account {side} ({data.account_id}) for Investigation
                    </button>
                  )}
                </div>
              )
            })}
          </div>
          <p className="text-[11px] text-slate-500 italic">{detail.disclaimer}</p>
        </div>
      )}
    </div>
  )
}
