import type {
  AccountDetailResponse,
  CompareResponse,
  EvaluationResponse,
  GraphResponse,
  ReviewStatus,
  ScenarioMeta,
  SnapshotResponse,
} from '../types'

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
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

  getSnapshot: (scenario: string, at: string, scope: string) =>
    fetchJson<SnapshotResponse>(
      `/api/snapshot?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}`
    ),

  getGraph: (params: {
    scenario: string
    at: string
    scope: string
    focus?: string | null
    maxNodes?: number
    maxHops?: number
    minScore?: number
    bank?: string
  }) => {
    const q = new URLSearchParams({
      scenario: params.scenario,
      at: params.at,
      scope: params.scope,
      max_nodes: String(params.maxNodes ?? 62),
      max_hops: String(params.maxHops ?? 3),
      min_score: String(params.minScore ?? 0),
    })
    if (params.focus) q.set('focus', params.focus)
    if (params.bank && params.bank !== 'ALL') q.set('bank', params.bank)
    return fetchJson<GraphResponse>(`/api/graph?${q.toString()}`)
  },

  getAccountDetail: (
    accountId: string,
    scenario: string,
    at: string,
    scope: string,
    rootTxId?: string | null
  ) => {
    const q = new URLSearchParams({ scenario, at, scope })
    if (rootTxId) q.set('root_tx_id', rootTxId)
    return fetchJson<AccountDetailResponse>(
      `/api/accounts/${encodeURIComponent(accountId)}?${q.toString()}`
    )
  },

  compareAccounts: (scenario: string, at: string, scope: string, left: string, right: string) =>
    fetchJson<CompareResponse>(
      `/api/compare?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}&left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}`
    ),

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

  getExportUrl: (accountId: string, scenario: string, at: string, scope: string, format: 'json' | 'csv') =>
    `/api/cases/${encodeURIComponent(accountId)}/export?scenario=${encodeURIComponent(scenario)}&at=${encodeURIComponent(at)}&scope=${encodeURIComponent(scope)}&format=${format}`,
}
