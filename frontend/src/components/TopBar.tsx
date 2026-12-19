import React from 'react'
import { Building2, Globe2, FlaskConical, PlayCircle } from 'lucide-react'
import type { Bank, ScenarioMeta } from '../types'

interface Props {
  scenarios: ScenarioMeta[]
  scenarioId: string
  onScenarioChange: (id: string) => void
  banks: Bank[]
  scope: string
  onScopeChange: (scope: string) => void
  hiddenTxCount: number
  onJumpHero50k: () => void
  hasHeroTx: boolean
}

export const TopBar: React.FC<Props> = ({
  scenarios,
  scenarioId,
  onScenarioChange,
  banks,
  scope,
  onScopeChange,
  hiddenTxCount,
  onJumpHero50k,
  hasHeroTx,
}) => {
  const selectable = scenarios.filter((s) => !s.is_benchmark)
  const enabledBanks =
    scope === 'shared' ? banks.map((b) => b.bank_id) : scope.split(',').filter(Boolean)

  const toggleBank = (bankId: string, shiftKey: boolean) => {
    if (shiftKey) {
      // Shift+click toggles bank into/out of partial collaboration subset
      const set = new Set(enabledBanks)
      if (set.has(bankId)) {
        if (set.size > 1) set.delete(bankId)
      } else {
        set.add(bankId)
      }
      const next = Array.from(set).sort()
      onScopeChange(next.length === banks.length ? 'shared' : next.join(','))
    } else {
      // Normal click selects single bank-only view
      onScopeChange(bankId)
    }
  }

  return (
    <header className="glass-toolbar sticky top-0 z-20 flex flex-wrap items-center justify-between gap-2 px-4 py-2">
      {/* Left: Scenario & Simulation Banner */}
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 rounded-full bg-amber-500/12 px-2.5 py-1 text-[10px] font-semibold tracking-wide text-amber-300 ring-1 ring-amber-500/30">
          <FlaskConical className="h-3 w-3" />
          <span>SYNTHETIC SIMULATION</span>
        </div>

        <select
          value={scenarioId}
          onChange={(e) => onScenarioChange(e.target.value)}
          aria-label="Select scenario"
          className="rounded-lg border border-line bg-surface px-2.5 py-1 text-[11.5px] font-medium text-slate-100 outline-none focus:border-sky-500/60"
        >
          {selectable.map((s) => (
            <option key={s.scenario_id} value={s.scenario_id}>
              {s.name} (seed {s.seed})
            </option>
          ))}
        </select>

        {hasHeroTx && (
          <button
            onClick={onJumpHero50k}
            className="hidden xl:inline-flex items-center gap-1.5 rounded-lg border border-sky-500/35 bg-sky-500/12 px-2.5 py-1 text-[11px] font-medium text-sky-300 hover:bg-sky-500/20 transition-colors"
            title="Jump to ₹50,000 cross-bank transfer and trace downstream hops"
          >
            <PlayCircle className="h-3.5 w-3.5" />
            <span>Replay ₹50k Transfer</span>
          </button>
        )}
      </div>

      {/* Right: Bank-Only / Partial Subset / Shared Visibility Switcher */}
      <div className="flex items-center gap-2">
        <span className="hidden lg:inline text-[10.5px] text-slate-400" title="Click a bank for bank-only view; Shift+Click to combine partial bank subsets">
          Visibility (Shift+Click subset):
        </span>
        <div className="flex items-center rounded-lg border border-line bg-[#0a101d] p-0.5">
          {banks.map((b) => {
            const isActive = enabledBanks.includes(b.bank_id) && scope !== 'shared'
            return (
              <button
                key={b.bank_id}
                onClick={(e) => toggleBank(b.bank_id, e.shiftKey)}
                className={`flex items-center gap-1 rounded-md px-2 py-1 text-[10.5px] font-medium transition-all ${
                  isActive
                    ? 'bg-slate-700/85 text-white shadow-sm ring-1 ring-slate-400/50'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
                title={`Click: ${b.display_name} only · Shift+Click: toggle in collaboration subset`}
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: b.color }} />
                <span>{b.bank_id}</span>
              </button>
            )
          })}
          <button
            onClick={() => onScopeChange('shared')}
            className={`ml-0.5 flex items-center gap-1 rounded-md px-2.5 py-1 text-[10.5px] font-semibold transition-all ${
              scope === 'shared'
                ? 'bg-gradient-to-r from-sky-500/30 to-indigo-500/30 text-sky-200 ring-1 ring-sky-400/50'
                : 'text-slate-400 hover:text-sky-300'
            }`}
            title="Enable full shared cross-bank visibility across all four fictional banks"
          >
            <Globe2 className="h-3 w-3" />
            <span>Shared View</span>
          </button>
        </div>

        {scope !== 'shared' && hiddenTxCount > 0 && (
          <div className="hidden xl:flex items-center gap-1 rounded-md bg-amber-500/12 px-2 py-1 text-[10px] font-medium text-amber-300 ring-1 ring-amber-500/30">
            <Building2 className="h-3 w-3" />
            <span className="mono-num">{hiddenTxCount}</span>
            <span>hidden</span>
          </div>
        )}
      </div>
    </header>
  )
}
