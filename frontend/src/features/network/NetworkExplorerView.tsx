import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape'
import {
  ArrowRight,
  Crosshair,
  EyeOff,
  FileSearch,
  Filter,
  Globe2,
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
  Maximize2,
} from 'lucide-react'
import { api } from '../../api/client'
import type { AccountDetailResponse, GraphEdge, GraphNode, GraphResponse, ScenarioMeta } from '../../types'
import {
  BANK_COLOR_MAP,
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
  // Persist stable node coordinates across timeline replay steps
  const positionsRef = useRef<Record<string, { x: number; y: number }>>({})
  const lastScenarioFocusRef = useRef<string>('')

  const [graph, setGraph] = useState<GraphResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  // Filters
  const [bankFilter, setBankFilter] = useState<string>('ALL')
  const [minScore, setMinScore] = useState<number>(0)
  const [maxNodes, setMaxNodes] = useState<number>(40)
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [highlightHeroPath, setHighlightHeroPath] = useState<boolean>(true)
  const [activeReasonCode, setActiveReasonCode] = useState<string | null>(null)

  // Selection state
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null)
  const [selectedDetail, setSelectedDetail] = useState<AccountDetailResponse | null>(null)

  // Replay clock state
  const [isPlaying, setIsPlaying] = useState<boolean>(false)
  const [speedHours, setSpeedHours] = useState<number>(4)

  const startMs = useMemo(() => new Date(scenario.start_time).getTime(), [scenario.start_time])
  const endMs = useMemo(() => new Date(scenario.end_time).getTime(), [scenario.end_time])
  const currentMs = useMemo(() => Math.min(Math.max(new Date(at).getTime(), startMs), endMs), [at, startMs, endMs])

  // Fetch graph whenever parameters change
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getGraph({
        scenario: scenario.scenario_id,
        at,
        scope,
        focus: focusAccountId,
        maxNodes,
        maxHops: 3,
        minScore,
        bank: bankFilter,
      })
      .then((res) => {
        if (!cancelled) {
          setGraph(res)
          setLoading(false)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load graph')
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [scenario.scenario_id, at, scope, focusAccountId, maxNodes, minScore, bankFilter])

  // Load selected account detail for inspector panel
  useEffect(() => {
    if (!selectedNode) {
      setSelectedDetail(null)
      return
    }
    let cancelled = false
    api
      .getAccountDetail(selectedNode.id, scenario.scenario_id, at, scope)
      .then((res) => {
        if (!cancelled) setSelectedDetail(res)
      })
      .catch(() => {
        if (!cancelled) setSelectedDetail(null)
      })
    return () => {
      cancelled = true
    }
  }, [selectedNode?.id, scenario.scenario_id, at, scope])

  // Auto-select focus node on initial load or focus change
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
    if (!selectedNode && graph.nodes.length > 0) {
      const top = [...graph.nodes].sort((a, b) => b.score - a.score)[0]
      setSelectedNode(top)
    } else if (selectedNode) {
      const updated = graph.nodes.find((n) => n.id === selectedNode.id)
      if (updated) setSelectedNode(updated)
    }
  }, [graph, focusAccountId])

  // Replay timer advancing simulated time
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

  // Reset stored positions if scenario changes
  useEffect(() => {
    const key = `${scenario.scenario_id}:${focusAccountId || 'auto'}`
    if (lastScenarioFocusRef.current !== key) {
      positionsRef.current = {}
      lastScenarioFocusRef.current = key
      setActiveReasonCode(null)
    }
  }, [scenario.scenario_id, focusAccountId])

  // Initialize and update Cytoscape graph with stable coordinates
  useEffect(() => {
    if (!cyContainerRef.current || !graph) return

    const activeSignal = activeReasonCode && selectedDetail
      ? selectedDetail.assessment.signals.find((s) => s.reason_code === activeReasonCode)
      : null
    const hlAccounts = new Set<string>(
      activeSignal ? [selectedDetail!.assessment.account_id, ...activeSignal.evidence_account_ids] : []
    )
    const hlTxs = new Set<string>(activeSignal ? activeSignal.evidence_tx_ids : [])
    const q = searchQuery.trim().toLowerCase()

    const elements: ElementDefinition[] = [
      ...graph.nodes.map((n) => {
        const size = n.is_focus
          ? 46
          : n.account_type === 'merchant'
            ? 36
            : Math.max(24, Math.min(42, 22 + n.score * 0.22))
        const shape =
          n.account_type === 'merchant'
            ? 'round-rectangle'
            : n.account_type === 'settlement_hub'
              ? 'diamond'
              : 'ellipse'
        const isSearchMatch = q.length > 0 && (n.id.toLowerCase().includes(q) || n.label.toLowerCase().includes(q))
        const dimmed =
          (activeReasonCode !== null && !hlAccounts.has(n.id)) ||
          (q.length > 0 && !isSearchMatch)
        const isKeyNode = n.is_focus || n.level !== 'low' || n.account_type !== 'personal' || selectedNode?.id === n.id || isSearchMatch
        const shortLabel = isKeyNode ? n.id.replace(/^(MULE|MERCH|ACC|HUB)-/, '') : ''
        return {
          data: {
            id: n.id,
            label: shortLabel,
            fullLabel: n.label,
            bankColor: n.bank_color,
            riskColor: riskColorHex(n.level),
            borderWidth: n.level === 'high' ? 4 : n.level === 'monitor' ? 3 : 2,
            borderStyle: n.is_external ? 'dashed' : 'solid',
            size,
            shape,
            level: n.level,
            isSelected: selectedNode?.id === n.id || isSearchMatch ? 'yes' : 'no',
            dimmed: dimmed ? 'yes' : 'no',
            nodeData: n,
          },
          position: positionsRef.current[n.id],
        }
      }),
      ...graph.edges.map((e) => {
        const isReasonHit = activeReasonCode !== null && e.tx_ids.some((t) => hlTxs.has(t))
        const isHero = highlightHeroPath && e.is_hero_path
        const width = Math.max(1.4, Math.min(5.5, 1.1 + Math.log10(Math.max(e.amount_paise / 100, 100)) * 0.72))
        const dimmed = activeReasonCode !== null && !isReasonHit
        return {
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            width: isHero || isReasonHit ? Math.max(width, 3.2) : width,
            lineColor: isReasonHit
              ? '#fbbf24'
              : isHero
                ? '#38bdf8'
                : e.is_evidence
                  ? '#ef4444'
                  : e.is_cross_bank
                    ? '#818cf8'
                    : '#475569',
            lineStyle: e.is_cross_bank ? 'solid' : 'solid',
            opacity: dimmed ? 0.12 : isHero || isReasonHit ? 0.96 : e.is_evidence ? 0.85 : 0.45,
            edgeLabel: isHero || isReasonHit ? formatINR(e.amount_paise, true) : '',
            edgeData: e,
          },
        }
      }),
    ]

    const needLayoutNodes = graph.nodes.some((n) => !positionsRef.current[n.id])

    if (!cyRef.current) {
      cyRef.current = cytoscape({
        container: cyContainerRef.current,
        elements,
        minZoom: 0.25,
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
              'font-size': 9.5,
              'font-family': 'JetBrains Mono, monospace',
              'text-valign': 'bottom',
              'text-margin-y': 5,
              'text-background-color': '#070b14',
              'text-background-opacity': 0.82,
              'text-background-padding': '2px',
              'text-background-shape': 'roundrectangle',
              'transition-property': 'opacity, border-width',
              'transition-duration': 180,
            } as any,
          },
          {
            selector: 'node[isSelected = "yes"]',
            style: {
              'border-color': '#ffffff',
              'border-width': 4,
              'overlay-color': '#38bdf8',
              'overlay-opacity': 0.18,
              'overlay-padding': 6,
            } as any,
          },
          {
            selector: 'node[dimmed = "yes"]',
            style: { opacity: 0.18 },
          },
          {
            selector: 'edge',
            style: {
              width: 'data(width)',
              'line-color': 'data(lineColor)',
              'target-arrow-color': 'data(lineColor)',
              'target-arrow-shape': 'triangle',
              'arrow-scale': 0.85,
              'curve-style': 'bezier',
              opacity: 'data(opacity)',
              label: 'data(edgeLabel)',
              'font-size': 9,
              'font-family': 'JetBrains Mono, monospace',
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
        const ed = evt.target.data('edgeData') as GraphEdge
        setSelectedEdge(ed)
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
    if (needLayoutNodes) {
      const layout = cy.layout({
        name: 'cose',
        animate: false,
        fit: true,
        padding: 64,
        nodeRepulsion: () => 22000,
        idealEdgeLength: () => 140,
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
  }, [graph, selectedNode?.id, activeReasonCode, selectedDetail, highlightHeroPath, searchQuery])

  // Clean up Cytoscape on unmount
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

  const handleFit = useCallback(() => {
    cyRef.current?.fit(undefined, 48)
  }, [])

  const handleStep = useCallback(
    (deltaHours: number) => {
      const next = Math.min(Math.max(currentMs + deltaHours * 3600 * 1000, startMs), endMs)
      onAtChange(new Date(next).toISOString().replace('.000Z', 'Z'))
    },
    [currentMs, startMs, endMs, onAtChange]
  )

  const handleJumpHero = () => {
    setIsPlaying(false)
    if (scenario.hero_account_id) onFocusChange(scenario.hero_account_id)
    onAtChange('2026-12-14T11:30:00Z')
    setHighlightHeroPath(true)
  }

  return (
    <div className="flex h-[calc(100vh-57px)] flex-col overflow-hidden">
      {/* Main Split: Cytoscape Canvas + Right Inspector */}
      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        {/* Graph Canvas Container */}
        <div className="relative flex-1 bg-[radial-gradient(circle_at_50%_40%,#0f1a30_0%,#070b14_70%)]">
          {/* Compact Top Filter Toolbar */}
          <div className="absolute left-3 right-3 top-3 z-10 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-[#0a1120]/90 px-3 py-2 backdrop-blur-md">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search account ID / name..."
                  className="w-44 rounded-lg border border-line bg-surface pl-8 pr-2.5 py-1 text-[11.5px] text-slate-100 placeholder:text-slate-500 outline-none focus:border-sky-500/50"
                />
              </div>

              <div className="flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px]">
                <Filter className="h-3 w-3 text-slate-400" />
                <select
                  value={bankFilter}
                  onChange={(e) => setBankFilter(e.target.value)}
                  className="bg-transparent text-slate-200 outline-none"
                >
                  <option value="ALL">All banks</option>
                  {scenario.banks.map((b) => (
                    <option key={b.bank_id} value={b.bank_id}>
                      {b.bank_id}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] text-slate-300">
                <span>Min score:</span>
                <select
                  value={minScore}
                  onChange={(e) => setMinScore(Number(e.target.value))}
                  className="bg-transparent font-mono text-slate-100 outline-none"
                >
                  <option value={0}>0+</option>
                  <option value={35}>35+ (Monitor)</option>
                  <option value={65}>65+ (High)</option>
                </select>
              </div>

              <div className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] text-slate-300">
                <span>Cap:</span>
                <select
                  value={maxNodes}
                  onChange={(e) => setMaxNodes(Number(e.target.value))}
                  className="bg-transparent font-mono text-slate-100 outline-none"
                >
                  <option value={32}>32 nodes</option>
                  <option value={40}>40 nodes</option>
                  <option value={58}>58 nodes</option>
                  <option value={80}>80 nodes</option>
                </select>
              </div>

              <button
                onClick={() => setHighlightHeroPath((v) => !v)}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  highlightHeroPath
                    ? 'bg-sky-500/20 text-sky-300 ring-1 ring-sky-400/40'
                    : 'border border-line bg-surface text-slate-400 hover:text-slate-200'
                }`}
              >
                <Sparkles className="h-3 w-3" />
                <span>₹50k Flow Path</span>
              </button>

              {focusAccountId && (
                <button
                  onClick={() => onFocusChange(null)}
                  className="rounded-lg border border-line bg-surface px-2 py-1 text-[11px] text-slate-300 hover:text-white"
                >
                  Reset focus
                </button>
              )}
            </div>

            <div className="flex items-center gap-1">
              <button onClick={() => handleZoom(1.25)} title="Zoom in" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white">
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button onClick={() => handleZoom(0.8)} title="Zoom out" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white">
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <button onClick={handleFit} title="Fit graph" className="rounded-md border border-line bg-surface p-1.5 text-slate-300 hover:text-white">
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* Bank-only warning pill */}
          {scope !== 'shared' && graph && graph.hidden_cross_bank_edges > 0 && (
            <div className="absolute left-3 top-16 z-10 flex items-center gap-2 rounded-lg border border-amber-500/35 bg-amber-500/12 px-3 py-1.5 text-[11.5px] text-amber-200 backdrop-blur-md">
              <EyeOff className="h-3.5 w-3.5 text-amber-300" />
              <span>
                <strong>{scope} Bank-Only View</strong> — {graph.hidden_cross_bank_edges} external transactions hidden.
              </span>
              <button
                onClick={() => onScopeChange('shared')}
                className="ml-1 inline-flex items-center gap-1 rounded bg-sky-500 px-2 py-0.5 text-[10.5px] font-semibold text-slate-950 hover:bg-sky-400"
              >
                <Globe2 className="h-3 w-3" /> Reveal Shared
              </button>
            </div>
          )}

          {/* Legend */}
          <div className="absolute bottom-3 left-3 z-10 flex flex-wrap items-center gap-3 rounded-lg border border-line bg-[#0a1120]/88 px-3 py-1.5 text-[10.5px] text-slate-300 backdrop-blur-md">
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full border-2 border-red-500 bg-slate-600" /> High Risk</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full border-2 border-amber-500 bg-slate-600" /> Monitor</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border border-emerald-500 bg-teal-500/80" /> Merchant</span>
            <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-sky-400" /> ₹50k Path</span>
            <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-red-500" /> Evidence Edge</span>
            {graph && (
              <span className="mono-num text-slate-400 border-l border-line pl-2.5">
                {graph.node_count}/{graph.total_graph_nodes} nodes · {graph.edge_count} edges
              </span>
            )}
          </div>

          {/* Active reason code filter chip */}
          {activeReasonCode && (
            <div className="absolute bottom-3 right-3 z-10 flex items-center gap-2 rounded-lg border border-amber-400/40 bg-amber-500/15 px-3 py-1.5 text-[11px] text-amber-200 backdrop-blur-md">
              <span>Highlighting evidence: <strong>{humanReason(activeReasonCode)}</strong></span>
              <button onClick={() => setActiveReasonCode(null)} className="underline hover:text-white">
                Clear
              </button>
            </div>
          )}

          {/* Loading / Error overlay */}
          {loading && !graph && (
            <div className="absolute inset-0 z-10 flex items-center justify-center text-[13px] text-slate-400">
              Loading transaction network...
            </div>
          )}
          {error && (
            <div className="absolute inset-0 z-10 flex items-center justify-center p-6 text-[13px] text-red-300">
              Error loading graph: {error}
            </div>
          )}

          {/* Actual Cytoscape Mount */}
          <div ref={cyContainerRef} className="h-full w-full" />
        </div>

        {/* Right Live Inspector Drawer */}
        <aside className="flex w-[340px] shrink-0 flex-col border-l border-line bg-[#0b1220] overflow-y-auto">
          {selectedEdge ? (
            <div className="p-4 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-sky-400">
                  Selected Edge
                </span>
                <button
                  onClick={() => setSelectedEdge(null)}
                  className="text-[11px] text-slate-400 hover:text-white"
                >
                  Back to node
                </button>
              </div>
              <div className="rounded-lg border border-line bg-surface p-3 space-y-2">
                <div className="flex items-center justify-between text-[12px] font-mono text-slate-100">
                  <span>{selectedEdge.source}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-sky-400" />
                  <span>{selectedEdge.target}</span>
                </div>
                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-line/70 text-[11.5px]">
                  <div>
                    <div className="text-slate-400 text-[10px]">Aggregate Amount</div>
                    <div className="mono-num font-semibold text-slate-50">{formatINR(selectedEdge.amount_paise)}</div>
                  </div>
                  <div>
                    <div className="text-slate-400 text-[10px]">Transfers</div>
                    <div className="mono-num font-semibold text-slate-50">{selectedEdge.tx_count}</div>
                  </div>
                  <div className="col-span-2">
                    <div className="text-slate-400 text-[10px]">Window (IST)</div>
                    <div className="mono-num text-[10.5px] text-slate-300">
                      {formatIST(selectedEdge.first_timestamp)} → {formatIST(selectedEdge.last_timestamp)}
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {selectedEdge.is_cross_bank && (
                    <span className="rounded bg-indigo-500/20 px-2 py-0.5 text-[10px] font-semibold text-indigo-300">
                      CROSS-BANK
                    </span>
                  )}
                  {selectedEdge.is_hero_path && (
                    <span className="rounded bg-sky-500/20 px-2 py-0.5 text-[10px] font-semibold text-sky-300">
                      ₹50K HERO PATH
                    </span>
                  )}
                  {selectedEdge.is_evidence && (
                    <span className="rounded bg-red-500/20 px-2 py-0.5 text-[10px] font-semibold text-red-300">
                      RISK EVIDENCE
                    </span>
                  )}
                </div>
              </div>
              <div>
                <div className="mb-1.5 text-[11px] font-semibold text-slate-300">Transaction IDs</div>
                <div className="flex flex-wrap gap-1">
                  {selectedEdge.tx_ids.map((tid) => (
                    <span key={tid} className="rounded bg-surface px-1.5 py-0.5 font-mono text-[10px] text-slate-300 ring-1 ring-line">
                      {tid}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ) : selectedNode ? (
            <div className="p-3.5 space-y-3">
              {/* Node Header */}
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: selectedNode.bank_color }} />
                    {selectedNode.bank_name} ({selectedNode.bank_id})
                  </span>
                  <RiskBadge level={selectedNode.level} score={selectedNode.score} compact />
                </div>
                <h3 className="mt-1.5 text-[15px] font-bold text-slate-50 leading-snug">
                  {selectedNode.label}
                </h3>
                <div className="mt-0.5 flex items-center gap-2 font-mono text-[11px] text-slate-400">
                  <span>{selectedNode.id}</span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9.5px] uppercase text-slate-300">
                    {selectedNode.account_type}
                  </span>
                  {selectedNode.is_external && (
                    <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[9.5px] text-amber-300">
                      external
                    </span>
                  )}
                </div>
              </div>

              {/* Bank-only vs Shared Score Lift */}
              {selectedDetail?.scope_comparison && (
                <div className="rounded-lg border border-line bg-surface p-3">
                  <div className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-400">
                    Cross-Bank Visibility Impact
                  </div>
                  <div className="mt-2 grid grid-cols-3 gap-2 text-center">
                    <div className="rounded bg-elevated/80 p-1.5">
                      <div className="text-[9.5px] text-slate-400">Home Bank</div>
                      <div className="mono-num text-[14px] font-bold text-slate-200">
                        {selectedDetail.scope_comparison.home_bank.toFixed(1)}
                      </div>
                    </div>
                    <div className="rounded bg-elevated/80 p-1.5">
                      <div className="text-[9.5px] text-slate-400">Shared View</div>
                      <div className="mono-num text-[14px] font-bold text-sky-300">
                        {selectedDetail.scope_comparison.shared.toFixed(1)}
                      </div>
                    </div>
                    <div className="rounded bg-elevated/80 p-1.5">
                      <div className="text-[9.5px] text-slate-400">Lift Δ</div>
                      <div
                        className={`mono-num text-[14px] font-bold ${
                          selectedDetail.scope_comparison.delta > 0 ? 'text-red-300' : 'text-slate-400'
                        }`}
                      >
                        {selectedDetail.scope_comparison.delta > 0 ? '+' : ''}
                        {selectedDetail.scope_comparison.delta.toFixed(1)}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Quick Stats */}
              <div className="grid grid-cols-2 gap-2 text-[11.5px]">
                <div className="rounded-lg border border-line bg-surface/70 p-2.5">
                  <div className="text-[10px] text-slate-400">Inbound ({selectedNode.in_count})</div>
                  <div className="mono-num font-semibold text-slate-100">
                    {formatINR(selectedNode.in_amount_paise, true)}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-surface/70 p-2.5">
                  <div className="text-[10px] text-slate-400">Outbound ({selectedNode.out_count})</div>
                  <div className="mono-num font-semibold text-slate-100">
                    {formatINR(selectedNode.out_amount_paise, true)}
                  </div>
                </div>
                {selectedDetail && (
                  <>
                    <div className="rounded-lg border border-line bg-surface/70 p-2.5">
                      <div className="text-[10px] text-slate-400">Pass-Through</div>
                      <div className="mono-num font-semibold text-slate-100">
                        {(selectedDetail.assessment.pass_through_ratio * 100).toFixed(0)}%
                      </div>
                    </div>
                    <div className="rounded-lg border border-line bg-surface/70 p-2.5">
                      <div className="text-[10px] text-slate-400">Median Dwell</div>
                      <div className="mono-num font-semibold text-slate-100">
                        {formatDwell(selectedDetail.assessment.median_dwell_minutes)}
                      </div>
                    </div>
                  </>
                )}
              </div>

              {/* Clickable Reason Code Evidence */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Signal Evidence (Click to highlight)
                  </span>
                </div>
                <div className="space-y-1.5">
                  {selectedDetail?.assessment.signals.map((sig) => {
                    const isOffset = sig.points < 0
                    const active = activeReasonCode === sig.reason_code
                    return (
                      <button
                        key={sig.reason_code}
                        onClick={() =>
                          !isOffset &&
                          setActiveReasonCode(active ? null : sig.reason_code)
                        }
                        className={`w-full rounded-lg border p-2 text-left transition-all ${
                          active
                            ? 'border-amber-400/70 bg-amber-500/15'
                            : isOffset
                              ? 'border-emerald-500/30 bg-emerald-500/10'
                              : 'border-line bg-surface/80 hover:border-sky-500/45'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11px] font-semibold text-slate-100">
                            {sig.label}
                          </span>
                          <span
                            className={`mono-num text-[10.5px] font-bold ${
                              isOffset ? 'text-emerald-300' : 'text-amber-300'
                            }`}
                          >
                            {sig.points > 0 ? `+${sig.points.toFixed(1)}` : sig.points.toFixed(1)}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[10px] leading-snug text-slate-400">
                          {sig.description}
                        </p>
                      </button>
                    )
                  })}
                  {(!selectedDetail || selectedDetail.assessment.signals.length === 0) && (
                    <div className="rounded-lg border border-line bg-surface/60 p-3 text-[11.5px] text-slate-400">
                      No elevated risk signals triggered under this visibility scope.
                    </div>
                  )}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="space-y-1.5 pt-2 border-t border-line">
                <button
                  onClick={() => onOpenCase(selectedNode.id)}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-3 py-2 text-[12px] font-semibold text-slate-950 hover:bg-sky-400 transition-colors"
                >
                  <FileSearch className="h-4 w-4" />
                  <span>Open Full Case & Flow Trace</span>
                </button>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => onFocusChange(selectedNode.id)}
                    className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11.5px] font-medium text-slate-200 hover:border-sky-500/45"
                  >
                    <Crosshair className="h-3.5 w-3.5 text-sky-400" />
                    <span>Center Here</span>
                  </button>
                  <button
                    onClick={() => onCompareWithMerchant(selectedNode.id)}
                    className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11.5px] font-medium text-teal-200 hover:border-teal-500/45"
                  >
                    <Scale className="h-3.5 w-3.5 text-teal-400" />
                    <span>Compare</span>
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-1 items-center justify-center p-6 text-center text-[12.5px] text-slate-400">
              Select a node or edge on the graph to inspect risk scores, visibility impact, and transaction evidence.
            </div>
          )}
        </aside>
      </div>

      {/* Bottom Timeline Replay Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-[#0a101d] px-4 py-2.5">
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => {
              setIsPlaying(false)
              onAtChange(scenario.start_time)
            }}
            title="Restart simulation"
            className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={() => handleStep(-6)}
            title="Step back 6 hours"
            className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"
          >
            <SkipBack className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={() => setIsPlaying((p) => !p)}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[11.5px] font-semibold transition-colors ${
              isPlaying
                ? 'bg-amber-500 text-slate-950 hover:bg-amber-400'
                : 'bg-sky-500 text-slate-950 hover:bg-sky-400'
            }`}
          >
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            <span>{isPlaying ? 'Pause' : 'Play Replay'}</span>
          </button>
          <button
            onClick={() => handleStep(6)}
            title="Step forward 6 hours"
            className="rounded-lg border border-line bg-surface p-1.5 text-slate-300 hover:text-white"
          >
            <SkipForward className="h-3.5 w-3.5" />
          </button>

          <select
            value={speedHours}
            onChange={(e) => setSpeedHours(Number(e.target.value))}
            aria-label="Replay speed"
            className="ml-1 rounded-lg border border-line bg-surface px-2 py-1 font-mono text-[11px] text-slate-200 outline-none"
          >
            <option value={1}>0.5× (1h)</option>
            <option value={4}>1× (4h)</option>
            <option value={8}>2× (8h)</option>
            <option value={16}>4× (16h)</option>
          </select>
        </div>

        {/* Smooth Scrubber */}
        <div className="flex min-w-[260px] flex-1 items-center gap-3 px-2">
          <span className="mono-num text-[10.5px] text-slate-500 whitespace-nowrap">
            {formatIST(scenario.start_time)}
          </span>
          <input
            type="range"
            min={startMs}
            max={endMs}
            step={1800 * 1000}
            value={currentMs}
            onChange={(e) => {
              setIsPlaying(false)
              onAtChange(new Date(Number(e.target.value)).toISOString().replace('.000Z', 'Z'))
            }}
            className="timeline-slider flex-1"
            aria-label="Simulation timeline scrubber"
          />
          <span className="mono-num text-[11px] font-semibold text-sky-300 whitespace-nowrap">
            {formatIST(at)}
          </span>
        </div>

        {scenario.scenario_id === 'demo_main' && (
          <button
            onClick={handleJumpHero}
            className="rounded-lg border border-sky-500/35 bg-sky-500/12 px-2.5 py-1.5 text-[11px] font-medium text-sky-300 hover:bg-sky-500/20"
          >
            Jump: ₹50k Event
          </button>
        )}
      </div>
    </div>
  )
}
