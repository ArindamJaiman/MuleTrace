export type RiskLevel = 'low' | 'monitor' | 'high'
export type AccountType = 'personal' | 'merchant' | 'settlement_hub'
export type ReviewStatus = 'open' | 'flagged' | 'dismissed'

export interface Bank {
  bank_id: string
  display_name: string
  short_name: string
  color: string
}

export interface Transaction {
  transaction_id: string
  scenario_id: string
  sender_id: string
  receiver_id: string
  sender_bank: string
  receiver_bank: string
  amount_paise: number
  timestamp: string
  channel: string
  memo?: string | null
}

export interface SignalContribution {
  signal_family: string
  reason_code: string
  label: string
  description: string
  strength: number
  max_points: number
  points: number
  evidence_tx_ids: string[]
  evidence_account_ids: string[]
}

export interface RiskAssessment {
  account_id: string
  display_name: string
  bank_id: string
  bank_name: string
  account_type: AccountType
  category?: string | null
  opened_at: string
  score: number
  raw_score: number
  merchant_reduction: number
  level: RiskLevel
  independent_families_triggered: number
  level_capped_single_family: boolean
  reason_codes: string[]
  signals: SignalContribution[]
  evidence_tx_ids: string[]
  in_count: number
  out_count: number
  in_amount_paise: number
  out_amount_paise: number
  unique_senders: number
  unique_receivers: number
  cross_bank_tx_count: number
  distinct_banks_touched: number
  pass_through_ratio: number
  median_dwell_minutes?: number | null
  anomaly_score?: number | null
  scope: string
  at: string
  review_status: ReviewStatus
  review_note?: string | null
}

export interface CaseSummary {
  case_id: string
  primary_account_id: string
  primary_account_name: string
  primary_bank_id: string
  member_account_ids: string[]
  banks_involved: string[]
  max_score: number
  avg_score: number
  level: RiskLevel
  total_amount_paise: number
  tx_count: number
  top_reason_codes: string[]
  earliest_tx?: string | null
  latest_tx?: string | null
  review_status: ReviewStatus
}

export interface ScenarioMeta {
  scenario_id: string
  name: string
  description: string
  seed: number
  is_evaluation: boolean
  is_benchmark: boolean
  start_time: string
  end_time: string
  default_at: string
  account_count: number
  transaction_count: number
  banks: Bank[]
  hero_account_id?: string | null
  hero_merchant_id?: string | null
  hero_flash_merchant_id?: string | null
  hero_tx_id?: string | null
  hero_scope_demo?: string | null
}

export interface ScoreBucket {
  bucket: string
  min_score: number
  max_score: number
  count: number
  level: RiskLevel
}

export interface ActivityPoint {
  timestamp: string
  label: string
  tx_count: number
  volume_paise: number
  cross_bank_count: number
}

export interface SnapshotMetrics {
  visible_accounts: number
  visible_transactions: number
  total_volume_paise: number
  cross_bank_transactions: number
  cross_bank_share_pct: number
  high_risk_accounts: number
  monitor_accounts: number
  low_risk_accounts: number
  merchant_accounts: number
  merchant_high_risk: number
  active_cases: number
  hidden_external_transactions: number
}

export interface SnapshotResponse {
  scenario_id: string
  scope: string
  at: string
  start_time: string
  end_time: string
  banks: Bank[]
  metrics: SnapshotMetrics
  score_distribution: ScoreBucket[]
  activity_series: ActivityPoint[]
  top_alerts: RiskAssessment[]
  cases: CaseSummary[]
  hero_refs: Record<string, string | null | undefined>
}

export interface GraphNode {
  id: string
  label: string
  bank_id: string
  bank_name: string
  bank_color: string
  account_type: AccountType
  category?: string | null
  score: number
  level: RiskLevel
  is_external: boolean
  is_focus: boolean
  in_count: number
  out_count: number
  in_amount_paise: number
  out_amount_paise: number
  reason_codes: string[]
  review_status: ReviewStatus
  hop_distance: number
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  tx_count: number
  amount_paise: number
  first_timestamp: string
  last_timestamp: string
  tx_ids: string[]
  is_cross_bank: boolean
  is_evidence: boolean
  is_hero_path: boolean
  evidence_reasons: string[]
}

export interface GraphResponse {
  scenario_id: string
  scope: string
  at: string
  focus?: string | null
  node_count: number
  edge_count: number
  total_graph_nodes: number
  total_graph_edges: number
  truncated: boolean
  hidden_cross_bank_edges: number
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface FlowStep {
  hop: number
  transaction_id: string
  sender_id: string
  sender_bank: string
  receiver_id: string
  receiver_bank: string
  timestamp: string
  amount_paise: number
  estimated_attributed_paise: number
  dwell_minutes?: number | null
  is_cross_bank: boolean
}

export interface FlowTrace {
  root_transaction_id?: string | null
  root_account_id: string
  root_amount_paise: number
  time_window_hours: number
  max_hops: number
  total_downstream_attributed_paise: number
  banks_reached: string[]
  accounts_reached: string[]
  steps: FlowStep[]
  is_heuristic_estimate: boolean
  disclaimer: string
}

export interface AccountDetailResponse {
  assessment: RiskAssessment
  transactions: Transaction[]
  total_transactions: number
  page: number
  page_size: number
  case_summary?: CaseSummary | null
  flow_trace?: FlowTrace | null
  scope_comparison?: { home_bank: number; shared: number; delta: number } | null
}

export interface CompareResponse {
  scenario_id: string
  scope: string
  at: string
  left: RiskAssessment
  right: RiskAssessment
  left_transactions: Transaction[]
  right_transactions: Transaction[]
  shared_counterparties: string[]
  contrast_highlights: string[]
}

export interface ConfusionMatrix {
  tp: number
  fp: number
  tn: number
  fn: number
}

export interface MetricsBlock {
  mode: string
  label: string
  description: string
  threshold: number
  confusion_matrix: ConfusionMatrix
  precision: number | null
  recall: number | null
  f1: number | null
  false_positive_rate: number | null
  merchant_total: number
  merchant_false_positives: number
  merchant_fpr: number | null
  total_positives: number
  total_negatives: number
  flagged_count: number
  compute_latency_ms: number
  matched_budget_k?: number | null
  matched_budget_precision?: number | null
  matched_budget_recall?: number | null
  pr_curve: Array<{ threshold: number; precision: number; recall: number }>
}

export interface EvaluationExample {
  account_id: string
  display_name: string
  bank_id: string
  account_type: AccountType
  pattern_id: string
  is_planted_mule: boolean
  score: number
  predicted_positive: boolean
  reason_codes: string[]
  classification: 'FP' | 'FN' | 'TP' | 'TN'
  note: string
}

export interface BenchmarkResult {
  dataset_id: string
  account_count: number
  transaction_count: number
  pipeline_compute_ms: number
  under_2s_target: boolean
  high_risk_count: number
}

export interface EvaluationResponse {
  dataset_id: string
  seed: number
  at: string
  threshold: number
  account_count: number
  transaction_count: number
  total_positives: number
  total_negatives: number
  merchant_count: number
  runtime_info: Record<string, string>
  api_response_ms: number
  modes: MetricsBlock[]
  examples: EvaluationExample[]
  multi_seed_summary: Array<{
    dataset_id: string
    seed: number
    local_precision: number | null
    local_recall: number | null
    shared_precision: number | null
    shared_recall: number | null
    shared_f1: number | null
    merchant_fp_shared: number
  }>
  benchmark?: BenchmarkResult | null
  disclaimer: string
}
