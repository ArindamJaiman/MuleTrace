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
}) => {
  const demoScenarios = scenarios.filter((s) => !s.is_benchmark)

  return (
    <header className="glass-toolbar sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 px-5 py-2.5">
      {/* Left: Scenario & Simulation Banner */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5 rounded-full bg-amber-500/12 px-2.5 py-1 text-[10.5px] font-semibold tracking-wide text-amber-300 ring-1 ring-amber-500/30">
          <FlaskConical className="h-3.5 w-3.5" />
          <span>SYNTHETIC SIMULATION</span>
        </div>

        <select
          value={scenarioId}
          onChange={(e) => onScenarioChange(e.target.value)}
          aria-label="Select scenario"
          className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[12px] font-medium text-slate-100 outline-none focus:border-sky-500/60"
        >
          {demoScenarios.map((s) => (
            <option key={s.scenario_id} value={s.scenario_id}>
              {s.name} (seed {s.seed})
            </option>
          ))}
        </select>

        {scenarioId === 'demo_main' && (
          <button
            onClick={onJumpHero50k}
            className="hidden xl:inline-flex items-center gap-1.5 rounded-lg border border-sky-500/35 bg-sky-500/12 px-2.5 py-1.5 text-[11.5px] font-medium text-sky-300 hover:bg-sky-500/20 transition-colors"
            title="Jump to ₹50,000 cross-bank hero transfer and trace downstream hops"
          >
            <PlayCircle className="h-3.5 w-3.5" />
            <span>Replay ₹50k Transfer</span>
          </button>
        )}
      </div>

      {/* Right: Bank-Only vs Shared Cross-Bank Visibility Switcher */}
      <div className="flex items-center gap-2">
        <span className="hidden md:inline text-[11px] font-medium text-slate-400">Visibility:</span>
        <div className="flex items-center rounded-lg border border-line bg-[#0a101d] p-0.5">
          {banks.map((b) => {
            const active = scope === b.bank_id
            return (
              <button
                key={b.bank_id}
                onClick={() => onScopeChange(b.bank_id)}
                className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-medium transition-all ${
                  active
                    ? 'bg-slate-700/80 text-white shadow-sm ring-1 ring-slate-500/50'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
                title={`View only ${b.display_name} transactions and immediate counterparties`}
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: b.color }} />
                <span>{b.bank_id}</span>
              </button>
            )
          })}
          <button
            onClick={() => onScopeChange('shared')}
            className={`ml-0.5 flex items-center gap-1.5 rounded-md px-3 py-1 text-[11px] font-semibold transition-all ${
              scope === 'shared'
                ? 'bg-gradient-to-r from-sky-500/30 to-indigo-500/30 text-sky-200 ring-1 ring-sky-400/50'
                : 'text-slate-400 hover:text-sky-300'
            }`}
            title="Enable shared cross-bank visibility across all four fictional banks"
          >
            <Globe2 className="h-3.5 w-3.5" />
            <span>Shared View</span>
          </button>
        </div>

        {scope !== 'shared' && hiddenTxCount > 0 && (
          <div className="hidden lg:flex items-center gap-1 rounded-md bg-amber-500/12 px-2 py-1 text-[10.5px] font-medium text-amber-300 ring-1 ring-amber-500/30">
            <Building2 className="h-3 w-3" />
            <span className="mono-num">{hiddenTxCount}</span>
            <span>hidden</span>
          </div>
        )}
      </div>
    </header>
  )
}
