import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape'
import {
  ArrowRight,
  Crosshair,
  EyeOff,
  FileSearch,
  Filter,
  Globe2,
  Layers,
  Maximize2,
  Pause,
  Play,
  RotateCcw,
  Scale,
  Search,
  SkipBack,
  SkipForward,
  Sparkles,
  ZoomIn,
  ZoomOut,
  X,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  AccountDetailResponse,
  GraphEdge,
  GraphNode,
  GraphResponse,
  RevealResponse,
  ScenarioMeta,
  SearchHit,
} from '../../types'
import {
  formatDwell,
  formatINR,
  formatIST,
  humanReason,
  riskColorHex,
} from '../../utils/format'
import { RiskBadge } from '../../components/RiskBadge'

interface Props {
  scenario: ScenarioMeta
  at: string
  onAtChange: (iso: string) => void
  scope: string
  onScopeChange: (scope: string) => void
  focusAccountId: string | null
  onFocusChange: (id: string | null) => void
  onOpenCase: (accountId: string) => void
  onCompareWithMerchant: (accountId: string) => void
}

const BANK_LANE_Y: Record<string, number> = {
  INDUS: 0,
  SOVRN: 170,
  KAVRI: 340,
  ARAV: 510,
}

export const NetworkExplorerView: React.FC<Props> = ({
  scenario,
  at,
  onAtChange,
  scope,
  onScopeChange,
  focusAccountId,
  onFocusChange,
  onOpenCase,
  onCompareWithMerchant,
}) => {
  const cyContainerRef = useRef<HTMLDivElement | null>(null)
  const cyRef = useRef<Core | null>(null)
  const positionsRef = useRef<Record<string, { x: number; y: number }>>({})
  const lastLayoutKeyRef = useRef<string>('')

  const [graph, setGraph] = useState<GraphResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  // Filters & Layout mode
  const [bankFilter, setBankFilter] = useState<string>('ALL')
  const [minScore, setMinScore] = useState<number>(0)
  const [maxNodes, setMaxNodes] = useState<number>(40)
  const [layoutMode, setLayoutMode] = useState<'force' | 'swimlane'>('force')
  const [highlightHeroPath, setHighlightHeroPath] = useState<boolean>(true)
  const [activeReasonCode, setActiveReasonCode] = useState<string | null>(null)

  // Full-snapshot off-screen account search
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [searchResults, setSearchResults] = useState<SearchHit[]>([])
  const [showSearchDrop, setShowSearchDrop] = useState<boolean>(false)

  // Selection & explicit Evidence Reveal state (Novelty A)
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null)
  const [selectedDetail, setSelectedDetail] = useState<AccountDetailResponse | null>(null)
  const [revealData, setRevealData] = useState<RevealResponse | null>(null)
  const [revealLoading, setRevealLoading] = useState<boolean>(false)

  // Replay clock
  const [isPlaying, setIsPlaying] = useState<boolean>(false)
  const [speedHours, setSpeedHours] = useState<number>(4)

  const startMs = useMemo(() => new Date(scenario.start_time).getTime(), [scenario.start_time])
  const endMs = useMemo(() => new Date(scenario.end_time).getTime(), [scenario.end_time])
  const currentMs = useMemo(() => Math.min(Math.max(new Date(at).getTime(), startMs), endMs), [at, startMs, endMs])
  const revealContext = `${scenario.scenario_id}|${at}|${scope}|${selectedNode?.id ?? ''}`
  const revealContextRef = useRef(revealContext)
  revealContextRef.current = revealContext

  // Clear stale reveal when switching back to a single bank view or scenario/time changes
  useEffect(() => {
    setRevealData(null)
  }, [scenario.scenario_id, at, selectedNode?.id])

  useEffect(() => {
    if (scope !== 'shared') setRevealData(null)
  }, [scope])

  // Fetch graph with AbortController to prevent stale async overwrites
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    api
      .getGraph(
        {
          scenario: scenario.scenario_id,
          at,
          scope,
          focus: focusAccountId,
          maxNodes,
          maxHops: 3,
          minScore,
          bank: bankFilter,
          includeFocusContext: true,
        },
        controller.signal
      )
      .then((res) => {
        setGraph(res)
        setLoading(false)
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setError(err instanceof Error ? err.message : 'Failed to load graph')
        setLoading(false)
      })
    return () => controller.abort()
  }, [scenario.scenario_id, at, scope, focusAccountId, maxNodes, minScore, bankFilter])

  // Fetch selected node detail strictly under current scope (no shared leak!)
  useEffect(() => {
    if (!selectedNode) {
      setSelectedDetail(null)
      return
    }
    const controller = new AbortController()
    api
      .getAccountDetail(selectedNode.id, scenario.scenario_id, at, scope, null, controller.signal)
      .then((res) => setSelectedDetail(res))
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setSelectedDetail(null)
      })
    return () => controller.abort()
  }, [selectedNode?.id, scenario.scenario_id, at, scope])

  // Off-screen account search
  useEffect(() => {
    const q = searchQuery.trim()
    if (!q) {
      setSearchResults([])
      return
    }
    const timer = window.setTimeout(() => {
      api
        .searchAccounts(q, scenario.scenario_id, at, scope)
        .then((hits) => {
          setSearchResults(hits)
          setShowSearchDrop(true)
        })
        .catch(() => setSearchResults([]))
    }, 220)
    return () => window.clearTimeout(timer)
  }, [searchQuery, scenario.scenario_id, at, scope])

  // Sync selected node with updated graph
  useEffect(() => {
    if (!graph) return
    if (focusAccountId) {
      const found = graph.nodes.find((n) => n.id === focusAccountId)
      if (found) {
        setSelectedNode(found)
        setSelectedEdge(null)
        return
      }
    }
    if (selectedNode) {
      const updated = graph.nodes.find((n) => n.id === selectedNode.id)
      if (updated) setSelectedNode(updated)
      else setSelectedNode(null)
    } else if (graph.nodes.length > 0) {
      const top = [...graph.nodes].sort((a, b) => b.score - a.score)[0]
      setSelectedNode(top)
    }
  }, [graph, focusAccountId])

  // Replay timer
  useEffect(() => {
    if (!isPlaying) return
    const timer = window.setInterval(() => {
      const nextMs = currentMs + speedHours * 3600 * 1000
      if (nextMs >= endMs) {
        onAtChange(new Date(endMs).toISOString().replace('.000Z', 'Z'))
        setIsPlaying(false)
      } else {
        onAtChange(new Date(nextMs).toISOString().replace('.000Z', 'Z'))
      }
    }, 900)
    return () => window.clearInterval(timer)
  }, [isPlaying, currentMs, endMs, speedHours, onAtChange])

  // Explicit Cross-Bank Evidence Reveal (Novelty A)
  const handleRevealEvidence = async () => {
    if (!selectedNode) return
    setRevealLoading(true)
    setError(null)
    try {
      const res = await api.revealEvidence(selectedNode.id, scenario.scenario_id, at, scope, 'shared')
      if (revealContextRef.current !== revealContext) return
      setRevealData(res)
      // Switch graph to shared scope so newly visible edges animate directly into view!
      if (scope !== 'shared') onScopeChange('shared')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evidence reveal failed')
    } finally {
      setRevealLoading(false)
    }
  }

  // Compute deterministic swimlane positions grouped by bank horizontal lane
  const computeSwimlanePositions = useCallback((nodes: GraphNode[]) => {
    const byBank: Record<string, GraphNode[]> = { INDUS: [], SOVRN: [], KAVRI: [], ARAV: [] }
    nodes.forEach((n) => {
      ;(byBank[n.bank_id] ||= []).push(n)
    })
    const pos: Record<string, { x: number; y: number }> = {}
    Object.entries(byBank).forEach(([bid, list]) => {
      const sorted = [...list].sort((a, b) => a.hop_distance - b.hop_distance || b.score - a.score || a.id.localeCompare(b.id))
      const laneY = BANK_LANE_Y[bid] ?? 0
      sorted.forEach((n, idx) => {
        pos[n.id] = { x: idx * 145, y: laneY + ((idx % 2 === 0 ? -18 : 18)) }
      })
    })
    return pos
  }, [])

  // Reset positions when scenario, focus, or layoutMode changes
  useEffect(() => {
    const key = `${scenario.scenario_id}:${focusAccountId || 'auto'}:${layoutMode}`
    if (lastLayoutKeyRef.current !== key) {
      positionsRef.current = {}
      lastLayoutKeyRef.current = key
      setActiveReasonCode(null)
    }
  }, [scenario.scenario_id, focusAccountId, layoutMode])

  // Render Cytoscape
  useEffect(() => {
    if (!cyContainerRef.current || !graph) return

    const activeSignal =
      activeReasonCode && selectedDetail
        ? selectedDetail.assessment.signals.find((s) => s.reason_code === activeReasonCode)
        : null
    const hlAccounts = new Set<string>(
      activeSignal ? [selectedDetail!.assessment.account_id, ...activeSignal.evidence_account_ids] : []
    )
    const hlTxs = new Set<string>(activeSignal ? activeSignal.evidence_tx_ids : [])
    const newRevealTxs = new Set<string>(revealData ? revealData.newly_visible_tx_ids : [])

    if (layoutMode === 'swimlane') {
      positionsRef.current = computeSwimlanePositions(graph.nodes)
    }

    const elements: ElementDefinition[] = [
      ...graph.nodes.map((n) => {
        const size = n.is_focus
          ? 44
          : n.account_type === 'merchant'
            ? 34
            : Math.max(22, Math.min(40, 20 + n.score * 0.2))
        const shape =
          n.account_type === 'merchant'
            ? 'round-rectangle'
            : n.account_type === 'settlement_hub'
              ? 'diamond'
              : 'ellipse'
        const dimmed = activeReasonCode !== null && !hlAccounts.has(n.id)
        const isKeyNode = n.is_focus || n.level !== 'low' || n.account_type !== 'personal' || selectedNode?.id === n.id
        const shortLabel = n.is_context_only ? `[ctx] ${n.id}` : isKeyNode ? n.id : ''
        return {
          data: {
            id: n.id,
            label: shortLabel,
            bankColor: n.is_context_only ? '#334155' : n.bank_color,
            riskColor: n.is_context_only ? '#64748b' : riskColorHex(n.level),
            borderWidth: n.level === 'high' ? 4 : n.level === 'monitor' ? 3 : 2,
            borderStyle: n.is_external || n.is_context_only ? 'dashed' : 'solid',
            size,
            shape,
            isSelected: selectedNode?.id === n.id ? 'yes' : 'no',
            dimmed: dimmed ? 'yes' : 'no',
            nodeData: n,
          },
          position: positionsRef.current[n.id],
        }
      }),
      ...graph.edges.map((e) => {
        const isReasonHit = activeReasonCode !== null && e.tx_ids.some((t) => hlTxs.has(t))
        const isNewlyRevealed = newRevealTxs.size > 0 && e.tx_ids.some((t) => newRevealTxs.has(t))
        const isHero = highlightHeroPath && e.is_hero_path
        const width = Math.max(1.4, Math.min(5.2, 1.1 + Math.log10(Math.max(e.amount_paise / 100, 100)) * 0.7))
        const dimmed = activeReasonCode !== null && !isReasonHit
        return {
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            width: isHero || isReasonHit || isNewlyRevealed ? Math.max(width, 3.2) : width,
            lineColor: isReasonHit
              ? '#fbbf24'
              : isNewlyRevealed
                ? '#2dd4bf'
                : isHero
                  ? '#38bdf8'
                  : e.is_evidence
                    ? '#ef4444'
                    : e.is_cross_bank
                      ? '#818cf8'
                      : '#475569',
            lineStyle: isNewlyRevealed ? 'dashed' : e.is_context_edge ? 'dotted' : 'solid',
            opacity: dimmed ? 0.12 : isHero || isReasonHit || isNewlyRevealed ? 0.96 : e.is_evidence ? 0.85 : 0.42,
            edgeLabel: isHero || isReasonHit || isNewlyRevealed ? formatINR(e.amount_paise, true) : '',
            edgeData: e,
          },
        }
      }),
    ]

    const needLayoutNodes = layoutMode === 'force' && graph.nodes.some((n) => !positionsRef.current[n.id])

    if (!cyRef.current) {
      cyRef.current = cytoscape({
        container: cyContainerRef.current,
        elements,
        minZoom: 0.22,
        maxZoom: 3.0,
        wheelSensitivity: 0.22,
        style: [
          {
            selector: 'node',
            style: {
              width: 'data(size)',
              height: 'data(size)',
              shape: 'data(shape)',
              'background-color': 'data(bankColor)',
              'background-opacity': 0.92,
              'border-width': 'data(borderWidth)',
              'border-color': 'data(riskColor)',
              'border-style': 'data(borderStyle)',
              label: 'data(label)',
              color: '#e2e8f0',
              'font-size': 9.2,
              'font-family': 'ui-monospace, SFMono-Regular, monospace',
              'text-valign': 'bottom',
              'text-margin-y': 5,
              'text-background-color': '#070b14',
              'text-background-opacity': 0.84,
              'text-background-padding': '2px',
              'text-background-shape': 'roundrectangle',
            } as any,
          },
          {
            selector: 'node[isSelected = "yes"]',
            style: {
              'border-color': '#ffffff',
              'border-width': 4,
              'overlay-color': '#38bdf8',
              'overlay-opacity': 0.2,
              'overlay-padding': 6,
            } as any,
          },
          { selector: 'node[dimmed = "yes"]', style: { opacity: 0.16 } },
          {
            selector: 'edge',
            style: {
              width: 'data(width)',
              'line-color': 'data(lineColor)',
              'line-style': 'data(lineStyle)',
              'target-arrow-color': 'data(lineColor)',
              'target-arrow-shape': 'triangle',
              'arrow-scale': 0.85,
              'curve-style': 'bezier',
              opacity: 'data(opacity)',
              label: 'data(edgeLabel)',
              'font-size': 8.8,
              'font-family': 'ui-monospace, SFMono-Regular, monospace',
              color: '#bae6fd',
              'text-background-color': '#070b14',
              'text-background-opacity': 0.85,
              'text-background-padding': '1.5px',
              'text-rotation': 'autorotate',
            } as any,
          },
        ],
      })

      cyRef.current.on('tap', 'node', (evt) => {
        const nd = evt.target.data('nodeData') as GraphNode
        setSelectedNode(nd)
        setSelectedEdge(null)
        setActiveReasonCode(null)
      })
      cyRef.current.on('tap', 'edge', (evt) => {
        setSelectedEdge(evt.target.data('edgeData') as GraphEdge)
      })
      cyRef.current.on('dragfree', 'node', (evt) => {
        const p = evt.target.position()
        positionsRef.current[evt.target.id()] = { x: p.x, y: p.y }
      })
    } else {
      const cy = cyRef.current
      cy.batch(() => {
        cy.elements().remove()
        cy.add(elements)
      })
    }

    const cy = cyRef.current
    if (layoutMode === 'swimlane') {
      cy.layout({ name: 'preset', fit: true, padding: 64 }).run()
    } else if (needLayoutNodes) {
      const layout = cy.layout({
        name: 'cose',
        animate: false,
        fit: true,
        padding: 64,
        nodeRepulsion: () => 22000,
        idealEdgeLength: () => 135,
        randomize: Object.keys(positionsRef.current).length === 0,
        componentSpacing: 110,
      })
      layout.on('layoutstop', () => {
        cy.nodes().forEach((n) => {
          const p = n.position()
          positionsRef.current[n.id()] = { x: p.x, y: p.y }
        })
      })
      layout.run()
    }
  }, [graph, selectedNode?.id, activeReasonCode, selectedDetail, highlightHeroPath, layoutMode, revealData, computeSwimlanePositions])

  useEffect(() => {
    return () => {
      if (cyRef.current) {
        cyRef.current.destroy()
        cyRef.current = null
      }
    }
  }, [])

  const handleZoom = useCallback((factor: number) => {
    const cy = cyRef.current
    if (!cy) return
    cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  }, [])

  const handleJumpHero = () => {
    setIsPlaying(false)
    if (scenario.hero_account_id) onFocusChange(scenario.hero_account_id)
    if (scenario.hero_tx_at) onAtChange(scenario.hero_tx_at)
    setHighlightHeroPath(true)
  }

  return (
    <div className="flex h-[calc(100vh-52px)] flex-col overflow-hidden">
      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        <div className="relative flex-1 bg-[radial-gradient(circle_at_50%_40%,#0f1a30_0%,#070b14_70%)]">
          {/* Top Graph Filter Bar */}
          <div className="absolute left-3 right-3 top-3 z-10 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-[#0a1120]/92 px-3 py-2 backdrop-blur-md">
            <div className="flex flex-wrap items-center gap-2">
              {/* Full-snapshot search */}
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onFocus={() => searchResults.length > 0 && setShowSearchDrop(true)}
                  placeholder="Search full scope (ID / name)..."
                  className="w-48 rounded-lg border border-line bg-surface pl-8 pr-2.5 py-1 text-[11.5px] text-slate-100 placeholder:text-slate-500 outline-none focus:border-sky-500/50"
                />
                {showSearchDrop && searchResults.length > 0 && (
                  <div className="absolute left-0 top-full mt-1 w-64 rounded-lg border border-line bg-[#0f1729] p-1 shadow-xl z-30 max-h-56 overflow-y-auto">
                    {searchResults.map((hit) => (
                      <button
                        key={hit.account_id}
                        onClick={() => {
                          onFocusChange(hit.account_id)
                          setShowSearchDrop(false)
                          setSearchQuery('')
                        }}
                        className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-[11px] hover:bg-slate-800"
                      >
                        <div>
                          <div className="font-medium text-slate-100">{hit.display_name}</div>
                          <div className="font-mono text-[9.5px] text-slate-400">{hit.account_id} ({hit.bank_id})</div>
                        </div>
                        <span className="mono-num text-[10.5px] font-semibold text-sky-300">{hit.score.toFixed(0)}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px]">
                <Filter className="h-3 w-3 text-slate-400" />
                <select value={bankFilter} onChange={(e) => setBankFilter(e.target.value)} aria-label="Filter by bank" className="bg-transparent text-slate-200 outline-none">
                  <option value="ALL">All banks</option>
                  {scenario.banks.map((b) => (
                    <option key={b.bank_id} value={b.bank_id}>{b.bank_id}</option>
                  ))}
                </select>
              </div>

              <select value={minScore} onChange={(e) => setMinScore(Number(e.target.value))} aria-label="Minimum risk score" className="rounded-lg border border-line bg-surface px-2 py-1 font-mono text-[11px] text-slate-100 outline-none">
                <option value={0}>Score 0+</option>
                <option value={35}>Score 35+</option>
                <option value={65}>Score 65+</option>
              </select>

              <select value={maxNodes} onChange={(e) => setMaxNodes(Number(e.target.value))} aria-label="Graph node cap" className="rounded-lg border border-line bg-surface px-2 py-1 font-mono text-[11px] text-slate-100 outline-none">
                <option value={32}>32 nodes</option>
                <option value={40}>40 nodes</option>
                <option value={58}>58 nodes</option>
                <option value={80}>80 nodes</option>
              </select>

              <button
                onClick={() => setLayoutMode((m) => (m === 'force' ? 'swimlane' : 'force'))}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  layoutMode === 'swimlane' ? 'bg-indigo-500/25 text-indigo-200 ring-1 ring-indigo-400/50' : 'border border-line bg-surface text-slate-300 hover:text-white'
                }`}
              >
                <Layers className="h-3 w-3" />
                <span>{layoutMode === 'swimlane' ? 'Bank Swimlanes' : 'Swimlane View'}</span>
              </button>

              {scenario.hero_tx_id && (
                <button
                  onClick={() => setHighlightHeroPath((v) => !v)}
                  className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                    highlightHeroPath ? 'bg-sky-500/20 text-sky-300 ring-1 ring-sky-400/40' : 'border border-line bg-surface text-slate-400'
                  }`}
                >
                  <Sparkles className="h-3 w-3" />
                  <span>₹50k Path</span>
                </button>
              )}
            </div>

            <div className="flex items-center gap-1">
              <button onClick={() => handleZoom(1.25)} title="Zoom in" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><ZoomIn className="h-3.5 w-3.5" /></button>
              <button onClick={() => handleZoom(0.8)} title="Zoom out" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><ZoomOut className="h-3.5 w-3.5" /></button>
              <button onClick={() => cyRef.current?.fit(undefined, 60)} title="Fit graph" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><Maximize2 className="h-3.5 w-3.5" /></button>
            </div>
          </div>

          {/* Bank-only blind spot warning */}
          {scope !== 'shared' && graph && graph.hidden_cross_bank_edges > 0 && (
            <div className="absolute left-3 top-16 z-10 flex items-center gap-2 rounded-lg border border-amber-500/35 bg-amber-500/12 px-3 py-1.5 text-[11.5px] text-amber-200 backdrop-blur-md">
              <EyeOff className="h-3.5 w-3.5 text-amber-300" />
              <span>
                <strong>{scope} Scope</strong> — {graph.hidden_cross_bank_edges} external tx hidden.
              </span>
              {selectedNode && (
                <button
                  onClick={handleRevealEvidence}
                  className="ml-1 inline-flex items-center gap-1 rounded bg-teal-400 px-2 py-0.5 text-[10.5px] font-semibold text-slate-950 hover:bg-teal-300"
                >
                  <Globe2 className="h-3 w-3" /> Reveal Evidence
                </button>
              )}
            </div>
          )}

          {/* Accurate empty state when strict filter matches 0 nodes */}
          {graph && graph.matched_node_count === 0 && !loading && (
            <div className="absolute inset-0 z-10 flex items-center justify-center pointer-events-none">
              <div className="rounded-xl border border-line bg-[#0a1120]/95 px-5 py-4 text-center shadow-xl">
                <div className="text-[13px] font-semibold text-slate-100">No Matching Accounts</div>
                <p className="mt-1 text-[11.5px] text-slate-400">
                  Zero visible accounts match bank={bankFilter}, minScore={minScore}.
                </p>
              </div>
            </div>
          )}

          {/* Legend */}
          <div className="absolute bottom-3 left-3 z-10 flex flex-wrap items-center gap-3 rounded-lg border border-line bg-[#0a1120]/88 px-3 py-1.5 text-[10px] text-slate-300 backdrop-blur-md">
            <span className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full border-2 border-red-500 bg-slate-600" /> High</span>
            <span className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full border-2 border-amber-500 bg-slate-600" /> Monitor</span>
            <span className="flex items-center gap-1"><span className="h-0.5 w-4 bg-sky-400" /> ₹50k Flow</span>
            <span className="flex items-center gap-1"><span className="h-0.5 w-4 border-t-2 border-dashed border-teal-400" /> Newly Revealed</span>
            <span className="flex items-center gap-1"><span className="h-0.5 w-4 bg-red-500" /> Evidence</span>
            {graph && (
              <span className="mono-num text-slate-400 border-l border-line pl-2.5">
                {graph.matched_node_count} match{graph.context_node_count > 0 ? ` +${graph.context_node_count} ctx` : ''} / {graph.total_graph_nodes} · {graph.edge_count} edges
              </span>
            )}
          </div>

          {error && (
            <div className="absolute left-3 right-3 bottom-12 z-20 rounded-lg border border-red-500/40 bg-red-500/15 px-3 py-2 text-[11.5px] text-red-200">
              {error}
            </div>
          )}

          <div ref={cyContainerRef} className="h-full w-full" />
        </div>

        {/* Right Live Inspector Drawer */}
        <aside className="flex w-[345px] shrink-0 flex-col border-l border-line bg-[#0b1220] overflow-y-auto">
          {selectedEdge ? (
            <div className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-sky-400">Selected Edge</span>
                <button onClick={() => setSelectedEdge(null)} className="text-[11px] text-slate-400 hover:text-white">Back</button>
              </div>
              <div className="rounded-lg border border-line bg-surface p-3 space-y-2">
                <div className="flex items-center justify-between font-mono text-[11.5px] text-slate-100">
                  <span>{selectedEdge.source}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-sky-400" />
                  <span>{selectedEdge.target}</span>
                </div>
                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-line/70 text-[11px]">
                  <div><div className="text-[9.5px] text-slate-400">Amount</div><div className="mono-num font-semibold text-slate-50">{formatINR(selectedEdge.amount_paise)}</div></div>
                  <div><div className="text-[9.5px] text-slate-400">Transfers</div><div className="mono-num font-semibold text-slate-50">{selectedEdge.tx_count}</div></div>
                </div>
                <div className="flex flex-wrap gap-1 pt-1">
                  {selectedEdge.tx_ids.map((tid) => (
                    <span key={tid} className="rounded bg-elevated px-1.5 py-0.5 font-mono text-[9.5px] text-slate-300">{tid}</span>
                  ))}
                </div>
              </div>
            </div>
          ) : selectedNode ? (
            <div className="p-3.5 space-y-3">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-mono text-[10.5px] font-semibold text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: selectedNode.bank_color }} />
                    {selectedNode.bank_id} · {scope}
                  </span>
                  <RiskBadge level={selectedNode.level} score={selectedNode.score} compact />
                </div>
                <h3 className="mt-1 text-[14.5px] font-bold text-slate-50 leading-snug">{selectedNode.label}</h3>
                <div className="mt-0.5 flex items-center gap-2 font-mono text-[10.5px] text-slate-400">
                  <span>{selectedNode.id}</span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] uppercase text-slate-300">{selectedNode.account_type}</span>
                  {selectedNode.is_context_only && <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[9px] text-amber-300">context only</span>}
                </div>
              </div>

              {/* Explicit Cross-Bank Evidence Reveal (Novelty A) — NEVER leaked before click! */}
              {!revealData && scope !== 'shared' && (
                <button
                  onClick={handleRevealEvidence}
                  disabled={revealLoading}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-teal-500 to-sky-500 px-3 py-2 text-[12px] font-bold text-slate-950 hover:opacity-95 transition-opacity disabled:opacity-60"
                >
                  <Globe2 className="h-4 w-4" />
                  <span>{revealLoading ? 'Revealing...' : 'Reveal Cross-Bank Evidence'}</span>
                </button>
              )}

              {revealData && (
                <div className="rounded-lg border border-teal-500/45 bg-teal-500/10 p-2.5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-teal-300">
                      Evidence Reveal ({revealData.from_scope} → {revealData.to_scope})
                    </span>
                    <button onClick={() => setRevealData(null)} className="text-slate-400 hover:text-white"><X className="h-3 w-3" /></button>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 text-center">
                    <div className="rounded bg-canvas/70 p-1.5">
                      <div className="text-[9px] text-slate-400">Before</div>
                      <div className="mono-num text-[13px] font-bold text-slate-200">{revealData.from_assessment.score.toFixed(1)}</div>
                    </div>
                    <div className="rounded bg-canvas/70 p-1.5">
                      <div className="text-[9px] text-teal-300">After</div>
                      <div className="mono-num text-[13px] font-bold text-sky-200">{revealData.to_assessment.score.toFixed(1)}</div>
                    </div>
                    <div className="rounded bg-canvas/70 p-1.5">
                      <div className="text-[9px] text-slate-400">Delta</div>
                      <div className={`mono-num text-[13px] font-bold ${revealData.score_delta > 0 ? 'text-red-300' : 'text-emerald-300'}`}>
                        {revealData.score_delta > 0 ? '+' : ''}{revealData.score_delta.toFixed(1)}
                      </div>
                    </div>
                  </div>
                  <div className="text-[10px] text-slate-300">
                    +{revealData.newly_visible_tx_count} tx · +{revealData.newly_visible_account_count} accts · clip adj: {revealData.clipping_adjustment.toFixed(2)} (err {revealData.reconciliation_error})
                  </div>
                  <div className="space-y-1">
                    {revealData.family_deltas.filter((d) => Math.abs(d.delta) > 0.01).map((d) => (
                      <div key={d.signal_family} className="flex items-center justify-between text-[10px]">
                        <span className="text-slate-300">{d.label}</span>
                        <span className={`mono-num font-semibold ${d.delta > 0 ? 'text-amber-300' : 'text-emerald-300'}`}>
                          {d.delta > 0 ? '+' : ''}{d.delta.toFixed(1)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Quick Stats */}
              <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                <div className="rounded-lg border border-line bg-surface/70 p-2">
                  <div className="text-[9.5px] text-slate-400">In ({selectedNode.in_count}) / Out ({selectedNode.out_count})</div>
                  <div className="mono-num font-semibold text-slate-100">
                    {formatINR(selectedNode.in_amount_paise, true)} / {formatINR(selectedNode.out_amount_paise, true)}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-surface/70 p-2">
                  <div className="text-[9.5px] text-slate-400">Pass-Through / Dwell</div>
                  <div className="mono-num font-semibold text-slate-100">
                    {selectedDetail ? `${(selectedDetail.assessment.pass_through_ratio * 100).toFixed(0)}% · ${formatDwell(selectedDetail.assessment.median_dwell_minutes)}` : '—'}
                  </div>
                </div>
              </div>

              {/* Clickable Signal Evidence */}
              <div className="space-y-1.5">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Signals (Click to highlight graph)
                </div>
                {selectedDetail?.assessment.signals.map((sig) => {
                  const isOffset = sig.points < 0
                  const active = activeReasonCode === sig.reason_code
                  return (
                    <button
                      key={sig.reason_code}
                      onClick={() => !isOffset && setActiveReasonCode(active ? null : sig.reason_code)}
                      className={`w-full rounded-lg border p-2 text-left transition-all ${
                        active
                          ? 'border-amber-400/70 bg-amber-500/15'
                          : isOffset
                            ? 'border-emerald-500/30 bg-emerald-500/10'
                            : 'border-line bg-surface/80 hover:border-sky-500/45'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold text-slate-100">{sig.label}</span>
                        <span className={`mono-num text-[10.5px] font-bold ${isOffset ? 'text-emerald-300' : 'text-amber-300'}`}>
                          {sig.points > 0 ? `+${sig.points.toFixed(1)}` : sig.points.toFixed(1)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[9.5px] leading-snug text-slate-400">{sig.description}</p>
                    </button>
                  )
                })}
              </div>

              <div className="space-y-1.5 pt-2 border-t border-line">
                <button
                  onClick={() => onOpenCase(selectedNode.id)}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-3 py-2 text-[12px] font-semibold text-slate-950 hover:bg-sky-400"
                >
                  <FileSearch className="h-4 w-4" />
                  <span>Open Case, Timeline & Packet</span>
                </button>
                <div className="grid grid-cols-2 gap-1.5">
                  <button onClick={() => onFocusChange(selectedNode.id)} className="flex items-center justify-center gap-1 rounded-lg border border-line bg-surface py-1.5 text-[11px] text-slate-200 hover:border-sky-500/45">
                    <Crosshair className="h-3 w-3 text-sky-400" /> Center
                  </button>
                  <button onClick={() => onCompareWithMerchant(selectedNode.id)} className="flex items-center justify-center gap-1 rounded-lg border border-line bg-surface py-1.5 text-[11px] text-teal-200 hover:border-teal-500/45">
                    <Scale className="h-3 w-3 text-teal-400" /> Compare
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-1 items-center justify-center p-6 text-center text-[12px] text-slate-400">
              Select a node or edge to inspect evidence and trigger Cross-Bank Evidence Reveal.
            </div>
          )}
        </aside>
      </div>

      {/* Bottom Timeline Replay Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-[#0a101d] px-4 py-2">
        <div className="flex items-center gap-1.5">
          <button onClick={() => { setIsPlaying(false); onAtChange(scenario.start_time) }} title="Restart" className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><RotateCcw className="h-3.5 w-3.5" /></button>
          <button onClick={() => onAtChange(new Date(Math.max(currentMs - 6 * 3600000, startMs)).toISOString().replace('.000Z', 'Z'))} title="Step back 6h" className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><SkipBack className="h-3.5 w-3.5" /></button>
          <button
            onClick={() => setIsPlaying((p) => !p)}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1 text-[11.5px] font-semibold ${isPlaying ? 'bg-amber-500 text-slate-950' : 'bg-sky-500 text-slate-950'}`}
          >
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            <span>{isPlaying ? 'Pause' : 'Play'}</span>
          </button>
          <button onClick={() => onAtChange(new Date(Math.min(currentMs + 6 * 3600000, endMs)).toISOString().replace('.000Z', 'Z'))} title="Step forward 6h" className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"><SkipForward className="h-3.5 w-3.5" /></button>
          <select value={speedHours} onChange={(e) => setSpeedHours(Number(e.target.value))} aria-label="Replay speed" className="rounded-lg border border-line bg-surface px-1.5 py-1 font-mono text-[10.5px] text-slate-200 outline-none">
            <option value={1}>0.5×</option>
            <option value={4}>1×</option>
            <option value={8}>2×</option>
            <option value={16}>4×</option>
          </select>
        </div>

        <div className="flex min-w-[240px] flex-1 items-center gap-3 px-2">
          <span className="mono-num text-[10px] text-slate-500 whitespace-nowrap">{formatIST(scenario.start_time)}</span>
          <input
            type="range"
            min={startMs}
            max={endMs}
            step={1800 * 1000}
            value={currentMs}
            onChange={(e) => { setIsPlaying(false); onAtChange(new Date(Number(e.target.value)).toISOString().replace('.000Z', 'Z')) }}
            className="timeline-slider flex-1"
            aria-label="Simulation timeline scrubber"
          />
          <span className="mono-num text-[10.5px] font-semibold text-sky-300 whitespace-nowrap">{formatIST(at)}</span>
        </div>

        {scenario.hero_tx_id && (
          <button onClick={handleJumpHero} className="rounded-lg border border-sky-500/35 bg-sky-500/12 px-2.5 py-1 text-[10.5px] font-medium text-sky-300 hover:bg-sky-500/20">
            Jump: ₹50k Event
          </button>
        )}
      </div>
    </div>
  )
}
