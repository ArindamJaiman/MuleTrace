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
  is_high_alert: boolean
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
  schema_version: string
  is_evaluation: boolean
  is_benchmark: boolean
  is_blind_challenge: boolean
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
  hero_tx_at?: string | null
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

export interface SearchHit {
  account_id: string
  display_name: string
  bank_id: string
  account_type: AccountType
  score: number
  level: RiskLevel
  is_external: boolean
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
  is_context_only: boolean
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
  is_context_edge: boolean
  evidence_reasons: string[]
}

export interface GraphResponse {
  scenario_id: string
  scope: string
  at: string
  focus?: string | null
  node_count: number
  matched_node_count: number
  context_node_count: number
  edge_count: number
  total_graph_nodes: number
  total_graph_edges: number
  truncated: boolean
  hidden_cross_bank_edges: number
  applied_filters: Record<string, string | number | null | undefined>
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface FlowStep {
  hop: number
  event_order: number
  transaction_id: string
  sender_id: string
  sender_bank: string
  receiver_id: string
  receiver_bank: string
  timestamp: string
  amount_paise: number
  estimated_attributed_paise: number
  sender_balance_after_paise: number
  dwell_minutes?: number | null
  is_cross_bank: boolean
  contributing_parcels: number
}

export interface FlowTrace {
  root_transaction_id?: string | null
  root_selection_mode: 'explicit' | 'default_largest_inbound' | 'default_first_outbound' | 'none'
  root_account_id: string
  root_amount_paise: number
  time_window_hours: number
  max_hops: number
  total_downstream_attributed_paise: number
  total_immediate_downstream_paise: number
  total_value_moved_across_hops_paise: number
  final_attributable_balances: Record<string, number>
  conservation_delta_paise: number
  truncated: boolean
  same_timestamp_policy: string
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
  root_status?: string | null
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

// ── Novelty A: Evidence Reveal ───────────────────────────────────────────────
export interface FamilyDelta {
  signal_family: string
  label: string
  from_points: number
  to_points: number
  delta: number
  from_reason_code?: string | null
  to_reason_code?: string | null
  status: 'new' | 'strengthened' | 'weakened' | 'removed' | 'unchanged_context' | 'unchanged'
  newly_visible_tx_ids: string[]
}

export interface RevealEdgeRecord {
  source: string
  target: string
  sender_bank: string
  receiver_bank: string
  tx_count: number
  amount_paise: number
  tx_ids: string[]
  is_cross_bank: boolean
}

export interface RevealResponse {
  scenario_id: string
  account_id: string
  at: string
  from_scope: string
  to_scope: string
  from_banks: string[]
  to_banks: string[]
  is_synthetic_collaboration: boolean
  from_assessment: RiskAssessment
  to_assessment: RiskAssessment
  score_delta: number
  raw_delta: number
  merchant_offset_delta: number
  clipping_adjustment: number
  reconciliation_error: number
  alert_level_changed: boolean
  from_level: RiskLevel
  to_level: RiskLevel
  family_deltas: FamilyDelta[]
  newly_visible_tx_count: number
  newly_visible_account_count: number
  newly_visible_tx_ids: string[]
  newly_visible_account_ids: string[]
  newly_visible_edges: RevealEdgeRecord[]
  summary: string
  disclaimer: string
}

// ── Novelty B: Early Detection Timeline ──────────────────────────────────────
export interface DetectionTimelinePoint {
  at: string
  label_ist: string
  home_score: number
  home_level: RiskLevel
  home_is_alert: boolean
  shared_score: number
  shared_level: RiskLevel
  shared_is_alert: boolean
}

export interface DetectionTimelineResponse {
  scenario_id: string
  account_id: string
  home_bank: string
  horizon_end: string
  sampling_interval_hours: number
  policy_version: string
  operational_threshold: number
  home_first_alert_at?: string | null
  shared_first_alert_at?: string | null
  lead_time_minutes?: number | null
  status: 'both_detected' | 'shared_only' | 'local_only' | 'neither_detected'
  home_first_evidence_tx_ids: string[]
  shared_first_evidence_tx_ids: string[]
  points: DetectionTimelinePoint[]
  compute_ms: number
  disclaimer: string
}

export interface DetectionAggregateSummary {
  dataset_id: string
  seed: number
  sampling_interval_hours: number
  policy_version: string
  operational_threshold: number
  total_planted_mules: number
  both_detected: number
  shared_only: number
  local_only: number
  neither_detected: number
  median_lead_time_minutes?: number | null
  p90_lead_time_minutes?: number | null
  median_home_delay_minutes?: number | null
  median_shared_delay_minutes?: number | null
  min_lead_time_minutes?: number | null
  negative_or_zero_lead_count: number
  sample_cases: Array<Record<string, string | number | null | undefined>>
  compute_ms: number
}

// ── Novelty C: Blind Merchant Challenge ──────────────────────────────────────
export interface ChallengePairSummary {
  pair_id: string
  title: string
  scenario_id: string
  left_account_id: string
  right_account_id: string
  left_volume_paise: number
  right_volume_paise: number
  left_tx_count: number
  right_tx_count: number
  user_choice?: string | null
  revealed: boolean
}

export interface ChallengeAccountBlindView {
  account_id: string
  bank_id: string
  opened_at: string
  score: number
  level: RiskLevel
  raw_score: number
  merchant_reduction: number
  score_without_merchant_context: number
  in_count: number
  out_count: number
  in_amount_paise: number
  out_amount_paise: number
  unique_senders: number
  unique_receivers: number
  pass_through_ratio: number
  median_dwell_minutes?: number | null
  cross_bank_tx_count: number
  signals: SignalContribution[]
  recent_transactions: Transaction[]
}

export interface ChallengePairDetail {
  pair_id: string
  title: string
  scenario_id: string
  at: string
  scope: string
  left: ChallengeAccountBlindView
  right: ChallengeAccountBlindView
  shared_counterparties: string[]
  disclaimer: string
}

export interface ChallengeRevealResult {
  pair_id: string
  chosen_account_id: string
  left_is_planted_mule: boolean
  right_is_planted_mule: boolean
  left_pattern_id: string
  right_pattern_id: string
  left_account_type: AccountType
  right_account_type: AccountType
  left_display_name: string
  right_display_name: string
  correct_choice: boolean
  model_agreed_with_truth: boolean
  explanation: string
}

export interface MerchantAblationResult {
  dataset_id: string
  seed: number
  policy_version: string
  threshold: number
  enabled_precision: number | null
  enabled_recall: number | null
  enabled_f1: number | null
  enabled_merchant_fp: number
  merchant_total: number
  enabled_alerts: number
  disabled_precision: number | null
  disabled_recall: number | null
  disabled_f1: number | null
  disabled_merchant_fp: number
  disabled_alerts: number
  delta_merchant_fp: number
  delta_f1: number | null
}

// ── Novelty D: Minimal Collaborative Evidence Packet ─────────────────────────
export interface EvidencePacketRequest {
  source_scope: string
  recipient_bank: string
  include_amounts: boolean
  include_expanded_paths: boolean
  include_timestamps: boolean
  include_review_status: boolean
  at?: string
  scenario: string
}

export interface EvidencePacket {
  packet_id: string
  schema_version: string
  scenario_id: string
  issued_at_utc: string
  cutoff_at_utc: string
  source_scope: string
  recipient_bank: string
  account_token: string
  risk_score: number
  risk_level: RiskLevel
  reason_codes: string[]
  signal_points: Record<string, number>
  disclosed_tx_refs: Array<Record<string, string | number>>
  expanded_path_refs?: Array<Record<string, string | number>> | null
  review_status?: ReviewStatus | null
  collaboration_derived: boolean
  completeness_pct: number
  omitted_fields: string[]
  integrity_sha256: string
  disclaimer: string
}

export interface EvidencePacketResponse {
  packet: EvidencePacket
  recipient_summary: string
  recipient_can_resolve_refs: number
  total_evidence_refs: number
}

// ── Evaluation ───────────────────────────────────────────────────────────────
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
  policy_type: 'score_threshold' | 'operational_alert'
  threshold: number
  family_gate_applied: boolean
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
  tie_policy: string
  pr_curve: Array<{ threshold: number; precision: number; recall: number }>
}

export interface AblationRow {
  ablation_id: string
  label: string
  description: string
  definition: string
  precision: number | null
  recall: number | null
  f1: number | null
  merchant_false_positives: number
  merchant_total: number
  flagged_count: number
  delta_f1_vs_full: number | null
}

export interface EvaluationExample {
  account_id: string
  display_name: string
  bank_id: string
  account_type: AccountType
  pattern_id: string
  is_planted_mule: boolean
  score: number
  independent_families: number
  predicted_positive: boolean
  reason_codes: string[]
  classification: 'FP' | 'FN' | 'TP' | 'TN'
  note: string
}

export interface BenchmarkResult {
  dataset_id: string
  account_count: number
  transaction_count: number
  trials: number
  cold_ms: number
  pipeline_compute_ms: number
  p95_compute_ms: number
  under_2s_target: boolean
  high_risk_count: number
  timing_boundary: string
}

export interface EvaluationResponse {
  schema_version: string
  dataset_id: string
  seed: number
  at: string
  threshold: number
  is_exploratory_threshold: boolean
  operational_threshold: number
  policy_version: string
  account_count: number
  transaction_count: number
  total_positives: number
  total_negatives: number
  merchant_count: number
  runtime_info: Record<string, string>
  api_response_ms: number
  modes: MetricsBlock[]
  operational_modes: MetricsBlock[]
  ablations: AblationRow[]
  examples: EvaluationExample[]
  multi_seed_summary: Array<Record<string, string | number | null | undefined>>
  pooled_summary?: Record<string, string | number | null | undefined> | null
  detection_timeline_summary?: DetectionAggregateSummary | null
  merchant_ablation?: MerchantAblationResult | null
  benchmark?: BenchmarkResult | null
  disclaimer: string
}
