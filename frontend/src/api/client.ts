import type {
  AccountDetailResponse,
  ChallengePairDetail,
  ChallengePairSummary,
  ChallengeRevealResult,
  CompareResponse,
  DetectionTimelineResponse,
  EvaluationResponse,
  EvidencePacketRequest,
  EvidencePacketResponse,
  GraphResponse,
  RevealResponse,
  ReviewStatus,
  ScenarioMeta,
  SearchHit,
  SnapshotResponse,
} from '../types'

const SESSION_KEY = 'muletrace_session_id'

export function getSessionId(): string {
  try {
    let sid = window.localStorage.getItem(SESSION_KEY)
    if (!sid || !/^[A-Za-z0-9_-]{1,64}$/.test(sid)) {
      sid = `sess-${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36).slice(-4)}`
      window.localStorage.setItem(SESSION_KEY, sid)
    }
    return sid
  } catch {
    return 'default'
  }
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers || {})
  headers.set('X-Session-Id', getSessionId())
  const res = await fetch(url, { ...init, headers })
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.detail) detail = String(body.detail)
    } catch {
      // ignore json parse error
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getScenarios: () => fetchJson<ScenarioMeta[]>('/api/scenarios'),

  getSnapshot: (scenario: string, at: string, scope: string, signal?: AbortSignal) =>
    fetchJson<SnapshotResponse>(
      `/api/snapshot?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}`,
      { signal }
    ),

  searchAccounts: (q: string, scenario: string, at: string, scope: string) =>
    fetchJson<SearchHit[]>(
      `/api/accounts/search?q=${encodeURIComponent(q)}&scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}`
    ),

  getGraph: (
    params: {
      scenario: string
      at: string
      scope: string
      focus?: string | null
      maxNodes?: number
      maxHops?: number
      minScore?: number
      bank?: string
      includeFocusContext?: boolean
    },
    signal?: AbortSignal
  ) => {
    const q = new URLSearchParams({
      scenario: params.scenario,
      at: params.at,
      scope: params.scope,
      max_nodes: String(params.maxNodes ?? 40),
      max_hops: String(params.maxHops ?? 3),
      min_score: String(params.minScore ?? 0),
      include_focus_context: String(params.includeFocusContext ?? true),
    })
    if (params.focus) q.set('focus', params.focus)
    if (params.bank && params.bank !== 'ALL') q.set('bank', params.bank)
    return fetchJson<GraphResponse>(`/api/graph?${q.toString()}`, { signal })
  },

  getAccountDetail: (
    accountId: string,
    scenario: string,
    at: string,
    scope: string,
    rootTxId?: string | null,
    signal?: AbortSignal
  ) => {
    const q = new URLSearchParams({ scenario, at, scope })
    if (rootTxId) q.set('root_tx_id', rootTxId)
    return fetchJson<AccountDetailResponse>(
      `/api/accounts/${encodeURIComponent(accountId)}?${q.toString()}`,
      { signal }
    )
  },

  compareAccounts: (scenario: string, at: string, scope: string, left: string, right: string) =>
    fetchJson<CompareResponse>(
      `/api/compare?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}&left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}`
    ),

  // Novelty A: Cross-Bank Evidence Reveal
  revealEvidence: (accountId: string, scenario: string, at: string, fromScope: string, toScope: string) =>
    fetchJson<RevealResponse>(
      `/api/reveal?account_id=${encodeURIComponent(accountId)}&scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&from_scope=${encodeURIComponent(fromScope)}&to_scope=${encodeURIComponent(toScope)}`
    ),

  // Novelty B: Early Detection Timeline
  getDetectionTimeline: (accountId: string, scenario: string, intervalHours = 6, at?: string) =>
    fetchJson<DetectionTimelineResponse>(
      `/api/timeline/detection?account_id=${encodeURIComponent(accountId)}&scenario=${encodeURIComponent(scenario)}&interval_hours=${intervalHours}${at ? `&at=${encodeURIComponent(at)}` : ''}`
    ),

  // Novelty C: Blind Merchant Challenge
  getChallengePairs: () => fetchJson<ChallengePairSummary[]>('/api/challenge/pairs'),
  getChallengePairDetail: (pairId: string) =>
    fetchJson<ChallengePairDetail>(`/api/challenge/pairs/${encodeURIComponent(pairId)}`),
  revealChallengePair: (pairId: string, chosenAccountId: string) =>
    fetchJson<ChallengeRevealResult>(
      `/api/challenge/pairs/${encodeURIComponent(pairId)}/reveal?chosen_account_id=${encodeURIComponent(chosenAccountId)}`,
      { method: 'POST' }
    ),
  resetChallenge: () => fetchJson<{ status: string }>('/api/challenge/reset', { method: 'POST' }),

  // Novelty D: Minimal Collaborative Evidence Packet
  createEvidencePacket: (accountId: string, body: EvidencePacketRequest) =>
    fetchJson<EvidencePacketResponse>(`/api/packets/${encodeURIComponent(accountId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),

  getEvaluation: (dataset: string, threshold: number) =>
    fetchJson<EvaluationResponse>(
      `/api/evaluation?dataset=${encodeURIComponent(dataset)}&threshold=${encodeURIComponent(String(threshold))}`
    ),

  saveReviewNote: (scenario: string, accountId: string, status: ReviewStatus, note: string) =>
    fetchJson<{ status: ReviewStatus; note: string; updated_at: string }>(
      `/api/cases/${encodeURIComponent(accountId)}/note?scenario=${encodeURIComponent(scenario)}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, note }),
      }
    ),

  resetNotes: (scenario: string) =>
    fetchJson<{ status: string }>(`/api/cases/reset-notes?scenario=${encodeURIComponent(scenario)}`, {
      method: 'POST',
    }),

  getExportUrl: (accountId: string, scenario: string, at: string, scope: string, format: 'json' | 'csv') =>
    `/api/cases/${encodeURIComponent(accountId)}/export?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}&format=${format}`,
}
