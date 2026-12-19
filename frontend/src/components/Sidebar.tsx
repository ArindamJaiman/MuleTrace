import React from 'react'
import {
  LayoutDashboard,
  Network,
  FileSearch,
  BarChart3,
  ShieldAlert,
  Clock,
  Scale,
  EyeOff,
} from 'lucide-react'
import type { Bank } from '../types'

export type NavTab = 'overview' | 'network' | 'cases' | 'challenge' | 'evaluation'

interface Props {
  activeTab: NavTab
  onSelectTab: (tab: NavTab) => void
  onOpenCompare: () => void
  highRiskCount: number
  activeCasesCount: number
  banks: Bank[]
  scope: string
  atIST: string
}

export const Sidebar: React.FC<Props> = ({
  activeTab,
  onSelectTab,
  onOpenCompare,
  highRiskCount,
  activeCasesCount,
  banks,
  scope,
  atIST,
}) => {
  const scopeBanks = scope === 'shared' ? banks.map((b) => b.bank_id) : scope.split(',')

  const items: Array<{ id: NavTab; label: string; sub: string; icon: React.FC<{ className?: string }>; badge?: number }> = [
    { id: 'overview', label: 'Overview', sub: 'Posture & queue', icon: LayoutDashboard },
    { id: 'network', label: 'Network Explorer', sub: 'Reveal & swimlanes', icon: Network, badge: activeCasesCount },
    { id: 'cases', label: 'Case Detail', sub: 'Trace, timeline, pkt', icon: FileSearch, badge: highRiskCount },
    { id: 'challenge', label: 'Merchant Lab', sub: 'Blind challenge', icon: EyeOff },
    { id: 'evaluation', label: 'Evaluation Lab', sub: 'Policy & ablations', icon: BarChart3 },
  ]

  return (
    <aside className="flex h-screen w-56 shrink-0 flex-col border-r border-line bg-[#0a101d] select-none max-md:w-16">
      {/* Brand header */}
      <div className="flex items-center gap-3 border-b border-line px-3.5 py-4">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-sky-500/25 to-indigo-500/25 ring-1 ring-sky-400/35">
          <ShieldAlert className="h-5 w-5 text-sky-400" />
        </div>
        <div className="max-md:hidden">
          <div className="flex items-center gap-1.5">
            <span className="text-[15px] font-bold tracking-tight text-slate-50">MuleTrace</span>
            <span className="rounded bg-sky-500/15 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-sky-300 ring-1 ring-sky-500/30">
              V2
            </span>
          </div>
          <p className="text-[10.5px] text-slate-400">FIN06 · Cross-Bank</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 p-2.5 overflow-y-auto">
        <div className="px-2 pb-1 pt-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500 max-md:hidden">
          Workspace
        </div>
        {items.map((item) => {
          const Icon = item.icon
          const active = activeTab === item.id
          return (
            <button
              key={item.id}
              onClick={() => onSelectTab(item.id)}
              title={item.label}
              className={`group flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-all ${
                active
                  ? 'bg-sky-500/12 text-sky-200 ring-1 ring-sky-500/30'
                  : 'text-slate-300 hover:bg-slate-800/60 hover:text-slate-100'
              }`}
            >
              <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-sky-400' : 'text-slate-400 group-hover:text-slate-200'}`} />
              <div className="min-w-0 flex-1 max-md:hidden">
                <div className="text-[12.5px] font-medium leading-tight">{item.label}</div>
                <div className="text-[10px] text-slate-500">{item.sub}</div>
              </div>
              {item.badge !== undefined && item.badge > 0 && (
                <span
                  className={`mono-num rounded-full px-1.5 py-0.5 text-[10px] font-semibold max-md:hidden ${
                    item.id === 'cases' ? 'bg-red-500/20 text-red-300' : 'bg-slate-800 text-slate-300'
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          )
        })}

        <div className="mt-3 pt-3 border-t border-line/70 max-md:hidden">
          <div className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Quick Jump
          </div>
          <button
            onClick={onOpenCompare}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[12px] text-teal-300 hover:bg-teal-500/10 transition-colors"
          >
            <Scale className="h-3.5 w-3.5 text-teal-400" />
            <span>Compare Merchant</span>
          </button>
        </div>

        {/* Participating banks legend */}
        <div className="mt-4 rounded-lg border border-line bg-surface/60 p-2.5 max-md:hidden">
          <div className="mb-1.5 text-[9.5px] font-semibold uppercase tracking-wider text-slate-400">
            Active Visibility Scope
          </div>
          <div className="space-y-1.5">
            {banks.map((b) => {
              const isSelected = scopeBanks.includes(b.bank_id)
              return (
                <div key={b.bank_id} className={`flex items-center justify-between text-[11px] ${isSelected ? 'opacity-100' : 'opacity-35'}`}>
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: b.color }} />
                    <span className="text-slate-200">{b.short_name}</span>
                  </div>
                  <span className="font-mono text-[9.5px] text-slate-500">{isSelected ? 'ON' : 'OFF'}</span>
                </div>
              )
            })}
          </div>
        </div>
      </nav>

      {/* Footer status */}
      <div className="border-t border-line p-2.5 text-[10.5px] text-slate-400 max-md:hidden">
        <div className="flex items-center gap-1.5 text-slate-300">
          <Clock className="h-3 w-3 text-sky-400" />
          <span className="mono-num text-[10px]">{atIST}</span>
        </div>
        <div className="mt-1 flex items-center justify-between text-[9.5px] text-slate-500">
          <span>Synthetic · Session-scoped</span>
          <span className={scope === 'shared' ? 'text-sky-400 font-semibold' : 'text-amber-400 font-semibold'}>
            {scope === 'shared' ? 'SHARED' : `${scopeBanks.length}B`}
          </span>
        </div>
      </div>
    </aside>
  )
}
