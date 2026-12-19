import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import { api } from './api/client'
import type { ScenarioMeta, SnapshotResponse } from './types'
import { formatIST } from './utils/format'
import { Sidebar, type NavTab } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { OverviewView } from './features/overview/OverviewView'
import type { CaseSubTab } from './features/cases/CaseDetailView'

// Code-split heavy graph, chart, and lab bundles for faster initial load
const NetworkExplorerView = lazy(() =>
  import('./features/network/NetworkExplorerView').then((m) => ({ default: m.NetworkExplorerView }))
)
const CaseDetailView = lazy(() =>
  import('./features/cases/CaseDetailView').then((m) => ({ default: m.CaseDetailView }))
)
const BlindChallengeView = lazy(() =>
  import('./features/challenge/BlindChallengeView').then((m) => ({ default: m.BlindChallengeView }))
)
const EvaluationView = lazy(() =>
  import('./features/evaluation/EvaluationView').then((m) => ({ default: m.EvaluationView }))
)

export function App() {
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([])
  const [scenarioId, setScenarioId] = useState<string>('demo_main')
  const [at, setAt] = useState<string>('')
  const [scope, setScope] = useState<string>('INDUS')
  const [activeTab, setActiveTab] = useState<NavTab>('overview')

  const [snapshot, setSnapshot] = useState<SnapshotResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const [focusAccountId, setFocusAccountId] = useState<string | null>(null)
  const [caseAccountId, setCaseAccountId] = useState<string>('')
  const [caseSubMode, setCaseSubMode] = useState<CaseSubTab>('detail')
  const [compareRightId, setCompareRightId] = useState<string | null>(null)
  const [refreshTick, setRefreshTick] = useState<number>(0)

  const activeScenario = scenarios.find((s) => s.scenario_id === scenarioId) || null

  // Load scenario metadata dynamically (ZERO hardcoded role-coded account IDs!)
  useEffect(() => {
    api
      .getScenarios()
      .then((list) => {
        setScenarios(list)
        const demo = list.find((s) => s.scenario_id === 'demo_main') || list[0]
        if (demo) {
          setScenarioId(demo.scenario_id)
          setAt(demo.default_at)
          setScope(demo.hero_scope_demo || 'INDUS')
          setFocusAccountId(demo.hero_account_id || null)
          setCaseAccountId(demo.hero_account_id || '')
          setCompareRightId(demo.hero_merchant_id || null)
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Unable to connect to MuleTrace API')
        setLoading(false)
      })
  }, [])

  // Fetch snapshot with AbortController to prevent stale async overwrites
  useEffect(() => {
    if (!scenarioId || !at) return
    const controller = new AbortController()
    api
      .getSnapshot(scenarioId, at, scope, controller.signal)
      .then((res) => {
        setSnapshot(res)
        if (!caseAccountId && res.top_alerts.length > 0) {
          setCaseAccountId(res.top_alerts[0].account_id)
        }
        setError(null)
        setLoading(false)
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setError(err instanceof Error ? err.message : 'Failed to load snapshot')
        setLoading(false)
      })
    return () => controller.abort()
  }, [scenarioId, at, scope, refreshTick])

  const handleScenarioChange = useCallback(
    (id: string) => {
      const meta = scenarios.find((s) => s.scenario_id === id)
      setScenarioId(id)
      if (meta) {
        setAt(meta.default_at)
        setScope(meta.hero_scope_demo || 'shared')
        setFocusAccountId(meta.hero_account_id || null)
        setCaseAccountId(meta.hero_account_id || '')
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
    const right = activeScenario?.hero_merchant_id || compareRightId || ''
    if (left) setCaseAccountId(left)
    if (right) setCompareRightId(right)
    setScope('shared')
    setCaseSubMode('compare')
    setActiveTab('cases')
  }, [activeScenario, snapshot, caseAccountId, compareRightId])

  const handleJumpHero50k = useCallback(() => {
    const demo = scenarios.find((s) => s.scenario_id === 'demo_main')
    if (!demo) return
    setScenarioId(demo.scenario_id)
    setScope('shared')
    setAt(demo.hero_tx_at || demo.default_at)
    setFocusAccountId(demo.hero_account_id || null)
    setActiveTab('network')
  }, [scenarios])

  const fallbackLoader = (
    <div className="flex h-64 items-center justify-center text-[13px] text-slate-400">
      Loading module...
    </div>
  )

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
          hasHeroTx={Boolean(activeScenario?.hero_tx_id)}
        />

        <main className="flex-1 overflow-y-auto">
          {error && (
            <div className="m-4 flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-500/12 px-4 py-3 text-[12.5px] text-red-200">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {loading && !snapshot && !error && (
            <div className="flex h-full items-center justify-center text-[13px] text-slate-400">
              Initializing MuleTrace V2 workspace...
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

          <Suspense fallback={fallbackLoader}>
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
                  handleCompareAccounts(id, activeScenario.hero_merchant_id || compareRightId || '')
                }
              />
            )}

            {activeTab === 'cases' && activeScenario && caseAccountId && (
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

            {activeTab === 'challenge' && <BlindChallengeView />}
            {activeTab === 'evaluation' && <EvaluationView />}
          </Suspense>
        </main>
      </div>
    </div>
  )
}

export default App
