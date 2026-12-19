import React, { useCallback, useEffect, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import { api } from './api/client'
import type { ScenarioMeta, SnapshotResponse } from './types'
import { formatIST } from './utils/format'
import { Sidebar, type NavTab } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { OverviewView } from './features/overview/OverviewView'
import { NetworkExplorerView } from './features/network/NetworkExplorerView'
import { CaseDetailView } from './features/cases/CaseDetailView'
import { EvaluationView } from './features/evaluation/EvaluationView'

export function App() {
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([])
  const [scenarioId, setScenarioId] = useState<string>('demo_main')
  const [at, setAt] = useState<string>('2026-12-16T18:00:00Z')
  const [scope, setScope] = useState<string>('shared')
  const [activeTab, setActiveTab] = useState<NavTab>('overview')

  const [snapshot, setSnapshot] = useState<SnapshotResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const [focusAccountId, setFocusAccountId] = useState<string | null>('MULE-IND-001')
  const [caseAccountId, setCaseAccountId] = useState<string>('MULE-IND-001')
  const [caseSubMode, setCaseSubMode] = useState<'detail' | 'compare'>('detail')
  const [compareRightId, setCompareRightId] = useState<string | null>('MERCH-KAV-001')
  const [refreshTick, setRefreshTick] = useState<number>(0)

  const activeScenario = scenarios.find((s) => s.scenario_id === scenarioId) || null

  // Initial scenario load
  useEffect(() => {
    api
      .getScenarios()
      .then((list) => {
        setScenarios(list)
        const demo = list.find((s) => s.scenario_id === 'demo_main') || list[0]
        if (demo) {
          setScenarioId(demo.scenario_id)
          setAt(demo.default_at)
          setFocusAccountId(demo.hero_account_id || null)
          setCaseAccountId(demo.hero_account_id || 'MULE-IND-001')
          setCompareRightId(demo.hero_merchant_id || null)
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Unable to connect to MuleTrace API')
        setLoading(false)
      })
  }, [])

  // Fetch snapshot whenever scenario, timestamp, or visibility scope updates
  useEffect(() => {
    if (!scenarioId || !at) return
    let cancelled = false
    api
      .getSnapshot(scenarioId, at, scope)
      .then((res) => {
        if (!cancelled) {
          setSnapshot(res)
          setError(null)
          setLoading(false)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load snapshot')
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [scenarioId, at, scope, refreshTick])

  const handleScenarioChange = useCallback(
    (id: string) => {
      const meta = scenarios.find((s) => s.scenario_id === id)
      setScenarioId(id)
      setScope('shared')
      if (meta) {
        setAt(meta.default_at)
        setFocusAccountId(meta.hero_account_id || null)
        if (meta.hero_account_id) setCaseAccountId(meta.hero_account_id)
        setCompareRightId(meta.hero_merchant_id || null)
      }
    },
    [scenarios]
  )

  const handleInspectAccount = useCallback((id: string) => {
    setCaseAccountId(id)
    setCaseSubMode('detail')
    setActiveTab('cases')
  }, [])

  const handleExploreNode = useCallback((id: string) => {
    setFocusAccountId(id)
    setActiveTab('network')
  }, [])

  const handleCompareAccounts = useCallback((left: string, right: string) => {
    setCaseAccountId(left)
    setCompareRightId(right)
    setCaseSubMode('compare')
    setActiveTab('cases')
  }, [])

  const handleOpenCompareQuick = useCallback(() => {
    const left = activeScenario?.hero_account_id || snapshot?.top_alerts[0]?.account_id || caseAccountId
    const right = activeScenario?.hero_merchant_id || compareRightId || snapshot?.top_alerts[snapshot.top_alerts.length - 1]?.account_id || ''
    if (left) setCaseAccountId(left)
    if (right) setCompareRightId(right)
    setCaseSubMode('compare')
    setActiveTab('cases')
  }, [activeScenario, snapshot, caseAccountId, compareRightId])

  const handleJumpHero50k = useCallback(() => {
    setScenarioId('demo_main')
    setScope('shared')
    setAt('2026-12-14T11:30:00Z')
    setFocusAccountId('MULE-IND-001')
    setActiveTab('network')
  }, [])

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-canvas text-slate-100">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={(t) => {
          if (t === 'cases' && activeTab !== 'cases') setCaseSubMode('detail')
          setActiveTab(t)
        }}
        onOpenCompare={handleOpenCompareQuick}
        highRiskCount={snapshot?.metrics.high_risk_accounts ?? 0}
        activeCasesCount={snapshot?.metrics.active_cases ?? 0}
        banks={snapshot?.banks ?? activeScenario?.banks ?? []}
        scope={scope}
        atIST={formatIST(at)}
      />

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <TopBar
          scenarios={scenarios}
          scenarioId={scenarioId}
          onScenarioChange={handleScenarioChange}
          banks={snapshot?.banks ?? activeScenario?.banks ?? []}
          scope={scope}
          onScopeChange={setScope}
          hiddenTxCount={snapshot?.metrics.hidden_external_transactions ?? 0}
          onJumpHero50k={handleJumpHero50k}
        />

        <main className="flex-1 overflow-y-auto">
          {error && (
            <div className="m-5 flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[13px] text-red-200">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {loading && !snapshot && !error && (
            <div className="flex h-full items-center justify-center text-[13px] text-slate-400">
              Initializing MuleTrace cross-bank workspace...
            </div>
          )}

          {activeTab === 'overview' && snapshot && (
            <OverviewView
              snapshot={snapshot}
              scope={scope}
              onScopeChange={setScope}
              onInspectAccount={handleInspectAccount}
              onExploreNode={handleExploreNode}
              onCompareAccounts={handleCompareAccounts}
            />
          )}

          {activeTab === 'network' && activeScenario && (
            <NetworkExplorerView
              scenario={activeScenario}
              at={at}
              onAtChange={setAt}
              scope={scope}
              onScopeChange={setScope}
              focusAccountId={focusAccountId}
              onFocusChange={setFocusAccountId}
              onOpenCase={handleInspectAccount}
              onCompareWithMerchant={(id) =>
                handleCompareAccounts(id, activeScenario.hero_merchant_id || 'MERCH-KAV-001')
              }
            />
          )}

          {activeTab === 'cases' && activeScenario && (
            <CaseDetailView
              scenario={activeScenario}
              snapshot={snapshot}
              at={at}
              scope={scope}
              accountId={caseAccountId}
              onSelectAccount={setCaseAccountId}
              compareRightId={compareRightId}
              onCompareRightChange={setCompareRightId}
              initialMode={caseSubMode}
              onExploreNode={handleExploreNode}
              onNoteSaved={() => setRefreshTick((t) => t + 1)}
            />
          )}

          {activeTab === 'evaluation' && <EvaluationView />}
        </main>
      </div>
    </div>
  )
}

export default App
