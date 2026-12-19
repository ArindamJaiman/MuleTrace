from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

RiskLevel = Literal["low", "monitor", "high"]
AccountType = Literal["personal", "merchant", "settlement_hub"]
ReviewStatus = Literal["open", "flagged", "dismissed"]


class Bank(BaseModel):
    bank_id: str
    display_name: str
    short_name: str
    color: str


class Account(BaseModel):
    account_id: str
    scenario_id: str
    bank_id: str
    account_type: AccountType
    display_name: str
    opened_at: str
    category: Optional[str] = None


class Transaction(BaseModel):
    transaction_id: str
    scenario_id: str
    sender_id: str
    receiver_id: str
    sender_bank: str
    receiver_bank: str
    amount_paise: int
    timestamp: str
    channel: str = "UPI"
    memo: Optional[str] = None


class SignalContribution(BaseModel):
    signal_family: str
    reason_code: str
    label: str
    description: str
    strength: float = Field(ge=0.0, le=1.0)
    max_points: float
    points: float
    evidence_tx_ids: list[str] = Field(default_factory=list)
    evidence_account_ids: list[str] = Field(default_factory=list)


class RiskAssessment(BaseModel):
    account_id: str
    display_name: str
    bank_id: str
    bank_name: str
    account_type: AccountType
    category: Optional[str] = None
    opened_at: str
    score: float = Field(ge=0.0, le=100.0)
    raw_score: float = Field(ge=0.0, le=120.0)
    merchant_reduction: float = Field(ge=0.0, le=20.0)
    level: RiskLevel
    is_high_alert: bool = False
    independent_families_triggered: int
    level_capped_single_family: bool = False
    reason_codes: list[str] = Field(default_factory=list)
    signals: list[SignalContribution] = Field(default_factory=list)
    evidence_tx_ids: list[str] = Field(default_factory=list)
    in_count: int = 0
    out_count: int = 0
    in_amount_paise: int = 0
    out_amount_paise: int = 0
    unique_senders: int = 0
    unique_receivers: int = 0
    cross_bank_tx_count: int = 0
    distinct_banks_touched: int = 0
    pass_through_ratio: float = 0.0
    median_dwell_minutes: Optional[float] = None
    anomaly_score: Optional[float] = None
    scope: str
    at: str
    review_status: ReviewStatus = "open"
    review_note: Optional[str] = None


class CaseSummary(BaseModel):
    case_id: str
    primary_account_id: str
    primary_account_name: str
    primary_bank_id: str
    member_account_ids: list[str]
    banks_involved: list[str]
    max_score: float
    avg_score: float
    level: RiskLevel
    total_amount_paise: int
    tx_count: int
    top_reason_codes: list[str]
    earliest_tx: Optional[str] = None
    latest_tx: Optional[str] = None
    review_status: ReviewStatus = "open"


class ScenarioMeta(BaseModel):
    scenario_id: str
    name: str
    description: str
    seed: int
    schema_version: str = "v2.0"
    is_evaluation: bool
    is_benchmark: bool = False
    is_blind_challenge: bool = False
    start_time: str
    end_time: str
    default_at: str
    account_count: int
    transaction_count: int
    banks: list[Bank]
    hero_account_id: Optional[str] = None
    hero_merchant_id: Optional[str] = None
    hero_flash_merchant_id: Optional[str] = None
    hero_tx_id: Optional[str] = None
    hero_tx_at: Optional[str] = None
    hero_scope_demo: Optional[str] = None


class ScoreBucket(BaseModel):
    bucket: str
    min_score: int
    max_score: int
    count: int
    level: RiskLevel


class ActivityPoint(BaseModel):
    timestamp: str
    label: str
    tx_count: int
    volume_paise: int
    cross_bank_count: int


class SnapshotMetrics(BaseModel):
    visible_accounts: int
    visible_transactions: int
    total_volume_paise: int
    cross_bank_transactions: int
    cross_bank_share_pct: float
    high_risk_accounts: int
    monitor_accounts: int
    low_risk_accounts: int
    merchant_accounts: int
    merchant_high_risk: int
    active_cases: int
    hidden_external_transactions: int = 0


class SnapshotResponse(BaseModel):
    scenario_id: str
    scope: str
    at: str
    start_time: str
    end_time: str
    banks: list[Bank]
    metrics: SnapshotMetrics
    score_distribution: list[ScoreBucket]
    activity_series: list[ActivityPoint]
    top_alerts: list[RiskAssessment]
    cases: list[CaseSummary]
    hero_refs: dict[str, Optional[str]]


class SearchHit(BaseModel):
    account_id: str
    display_name: str
    bank_id: str
    account_type: AccountType
    score: float
    level: RiskLevel
    is_external: bool = False


class GraphNode(BaseModel):
    id: str
    label: str
    bank_id: str
    bank_name: str
    bank_color: str
    account_type: AccountType
    category: Optional[str] = None
    score: float
    level: RiskLevel
    is_external: bool = False
    is_focus: bool = False
    is_context_only: bool = False
    in_count: int = 0
    out_count: int = 0
    in_amount_paise: int = 0
    out_amount_paise: int = 0
    reason_codes: list[str] = Field(default_factory=list)
    review_status: ReviewStatus = "open"
    hop_distance: int = 0


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    tx_count: int
    amount_paise: int
    first_timestamp: str
    last_timestamp: str
    tx_ids: list[str]
    is_cross_bank: bool
    is_evidence: bool = False
    is_hero_path: bool = False
    is_context_edge: bool = False
    evidence_reasons: list[str] = Field(default_factory=list)


class GraphResponse(BaseModel):
    scenario_id: str
    scope: str
    at: str
    focus: Optional[str] = None
    node_count: int
    matched_node_count: int
    context_node_count: int
    edge_count: int
    total_graph_nodes: int
    total_graph_edges: int
    truncated: bool
    hidden_cross_bank_edges: int
    applied_filters: dict[str, str | float | int | None] = Field(default_factory=dict)
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class FlowStep(BaseModel):
    hop: int
    event_order: int
    transaction_id: str
    sender_id: str
    sender_bank: str
    receiver_id: str
    receiver_bank: str
    timestamp: str
    amount_paise: int
    estimated_attributed_paise: int
    sender_balance_after_paise: int
    dwell_minutes: Optional[float] = None
    is_cross_bank: bool
    contributing_parcels: int = 1


class FlowTrace(BaseModel):
    root_transaction_id: Optional[str] = None
    root_selection_mode: Literal["explicit", "default_largest_inbound", "default_first_outbound", "none"] = "none"
    root_account_id: str
    root_amount_paise: int
    time_window_hours: int
    max_hops: int
    total_downstream_attributed_paise: int
    total_immediate_downstream_paise: int
    total_value_moved_across_hops_paise: int
    final_attributable_balances: dict[str, int] = Field(default_factory=dict)
    conservation_delta_paise: int = 0
    truncated: bool = False
    same_timestamp_policy: str = "strict_tx_id_order_no_zero_minute_relay"
    banks_reached: list[str]
    accounts_reached: list[str]
    steps: list[FlowStep]
    is_heuristic_estimate: bool = True
    disclaimer: str = (
        "Heuristic globally time-ordered running-balance estimate. Actual funds may be commingled "
        "with other balances; attribution does not prove unique tracing or fraud recovery."
    )


class AccountDetailResponse(BaseModel):
    assessment: RiskAssessment
    transactions: list[Transaction]
    total_transactions: int
    page: int
    page_size: int
    case_summary: Optional[CaseSummary] = None
    flow_trace: Optional[FlowTrace] = None
    root_status: Optional[str] = None


class CompareResponse(BaseModel):
    scenario_id: str
    scope: str
    at: str
    left: RiskAssessment
    right: RiskAssessment
    left_transactions: list[Transaction]
    right_transactions: list[Transaction]
    shared_counterparties: list[str]
    contrast_highlights: list[str]


# ── Novelty A: Cross-Bank Evidence Reveal ────────────────────────────────────
class FamilyDelta(BaseModel):
    signal_family: str
    label: str
    from_points: float
    to_points: float
    delta: float
    from_reason_code: Optional[str] = None
    to_reason_code: Optional[str] = None
    status: Literal["new", "strengthened", "weakened", "removed", "unchanged_context", "unchanged"]
    newly_visible_tx_ids: list[str] = Field(default_factory=list)


class RevealEdgeRecord(BaseModel):
    source: str
    target: str
    sender_bank: str
    receiver_bank: str
    tx_count: int
    amount_paise: int
    tx_ids: list[str]
    is_cross_bank: bool


class RevealResponse(BaseModel):
    scenario_id: str
    account_id: str
    at: str
    from_scope: str
    to_scope: str
    from_banks: list[str]
    to_banks: list[str]
    is_synthetic_collaboration: bool = True
    from_assessment: RiskAssessment
    to_assessment: RiskAssessment
    score_delta: float
    raw_delta: float
    merchant_offset_delta: float
    clipping_adjustment: float
    reconciliation_error: float
    alert_level_changed: bool
    from_level: RiskLevel
    to_level: RiskLevel
    family_deltas: list[FamilyDelta]
    newly_visible_tx_count: int
    newly_visible_account_count: int
    newly_visible_tx_ids: list[str]
    newly_visible_account_ids: list[str]
    newly_visible_edges: list[RevealEdgeRecord]
    summary: str
    disclaimer: str = (
        "Synthetic collaboration experiment comparing two visibility scopes on the identical "
        "observation cutoff. Associated cross-bank evidence supports review, not proof of causality."
    )


# ── Novelty B: Early Detection Timeline ──────────────────────────────────────
class DetectionTimelinePoint(BaseModel):
    at: str
    label_ist: str
    home_score: float
    home_level: RiskLevel
    home_is_alert: bool
    shared_score: float
    shared_level: RiskLevel
    shared_is_alert: bool


class DetectionTimelineResponse(BaseModel):
    scenario_id: str
    account_id: str
    home_bank: str
    horizon_end: str
    sampling_interval_hours: float
    policy_version: str
    operational_threshold: float
    home_first_alert_at: Optional[str] = None
    shared_first_alert_at: Optional[str] = None
    lead_time_minutes: Optional[float] = None
    status: Literal["both_detected", "shared_only", "local_only", "neither_detected"]
    home_first_evidence_tx_ids: list[str] = Field(default_factory=list)
    shared_first_evidence_tx_ids: list[str] = Field(default_factory=list)
    points: list[DetectionTimelinePoint]
    compute_ms: float
    disclaimer: str = (
        "Simulated detection-time comparison bounded by the declared sampling interval. "
        "Represents earlier review opportunity, not prevented loss or recovered funds."
    )


class DetectionAggregateSummary(BaseModel):
    dataset_id: str
    seed: int
    sampling_interval_hours: float
    policy_version: str
    operational_threshold: float
    total_planted_mules: int
    both_detected: int
    shared_only: int
    local_only: int
    neither_detected: int
    median_lead_time_minutes: Optional[float] = None
    p90_lead_time_minutes: Optional[float] = None
    median_home_delay_minutes: Optional[float] = None
    median_shared_delay_minutes: Optional[float] = None
    min_lead_time_minutes: Optional[float] = None
    negative_or_zero_lead_count: int = 0
    sample_cases: list[dict[str, str | float | None]] = Field(default_factory=list)
    compute_ms: float


# ── Novelty C: Blind Merchant Challenge Lab ──────────────────────────────────
class ChallengePairSummary(BaseModel):
    pair_id: str
    title: str
    scenario_id: str
    left_account_id: str
    right_account_id: str
    left_volume_paise: int
    right_volume_paise: int
    left_tx_count: int
    right_tx_count: int
    user_choice: Optional[str] = None
    revealed: bool = False


class ChallengeAccountBlindView(BaseModel):
    account_id: str
    bank_id: str
    opened_at: str
    score: float
    level: RiskLevel
    raw_score: float
    merchant_reduction: float
    score_without_merchant_context: float
    in_count: int
    out_count: int
    in_amount_paise: int
    out_amount_paise: int
    unique_senders: int
    unique_receivers: int
    pass_through_ratio: float
    median_dwell_minutes: Optional[float] = None
    cross_bank_tx_count: int
    signals: list[SignalContribution]
    recent_transactions: list[Transaction]


class ChallengePairDetail(BaseModel):
    pair_id: str
    title: str
    scenario_id: str
    at: str
    scope: str
    left: ChallengeAccountBlindView
    right: ChallengeAccountBlindView
    shared_counterparties: list[str]
    disclaimer: str = "Identities and planted labels are concealed until you choose which account to prioritize."


class ChallengeRevealResult(BaseModel):
    pair_id: str
    chosen_account_id: str
    left_is_planted_mule: bool
    right_is_planted_mule: bool
    left_pattern_id: str
    right_pattern_id: str
    left_account_type: AccountType
    right_account_type: AccountType
    left_display_name: str
    right_display_name: str
    correct_choice: bool
    model_agreed_with_truth: bool
    explanation: str


class MerchantAblationResult(BaseModel):
    dataset_id: str
    seed: int
    policy_version: str
    threshold: float
    enabled_precision: Optional[float]
    enabled_recall: Optional[float]
    enabled_f1: Optional[float]
    enabled_merchant_fp: int
    merchant_total: int
    enabled_alerts: int
    disabled_precision: Optional[float]
    disabled_recall: Optional[float]
    disabled_f1: Optional[float]
    disabled_merchant_fp: int
    disabled_alerts: int
    delta_merchant_fp: int
    delta_f1: Optional[float]


# ── Novelty D: Minimal Collaborative Evidence Packet ─────────────────────────
class EvidencePacketRequest(BaseModel):
    source_scope: str = "INDUS"
    recipient_bank: str = "SOVRN"
    include_amounts: bool = False
    include_expanded_paths: bool = False
    include_timestamps: bool = True
    include_review_status: bool = True
    at: Optional[str] = None
    scenario: str = "demo_main"


class EvidencePacket(BaseModel):
    packet_id: str
    schema_version: str = "1.0"
    scenario_id: str
    issued_at_utc: str
    cutoff_at_utc: str
    source_scope: str
    recipient_bank: str
    account_token: str
    risk_score: float
    risk_level: RiskLevel
    reason_codes: list[str]
    signal_points: dict[str, float]
    disclosed_tx_refs: list[dict[str, str | int]]
    expanded_path_refs: Optional[list[dict[str, str | int]]] = None
    review_status: Optional[ReviewStatus] = None
    collaboration_derived: bool = False
    completeness_pct: float
    omitted_fields: list[str]
    integrity_sha256: str
    disclaimer: str = (
        "Data-minimization simulation packet. Names, local notes, unrelated accounts, and unselected fields "
        "are omitted. The SHA-256 digest demonstrates canonical checksum integrity only — NOT encryption, "
        "digital signature, or production bank authorization."
    )


class EvidencePacketResponse(BaseModel):
    packet: EvidencePacket
    recipient_summary: str
    recipient_can_resolve_refs: int
    total_evidence_refs: int


# ── Evaluation Models ────────────────────────────────────────────────────────
class ConfusionMatrix(BaseModel):
    tp: int
    fp: int
    tn: int
    fn: int


class MetricsBlock(BaseModel):
    mode: str
    label: str
    description: str
    policy_type: Literal["score_threshold", "operational_alert"] = "score_threshold"
    threshold: float
    family_gate_applied: bool = False
    confusion_matrix: ConfusionMatrix
    precision: Optional[float]
    recall: Optional[float]
    f1: Optional[float]
    false_positive_rate: Optional[float]
    merchant_total: int
    merchant_false_positives: int
    merchant_fpr: Optional[float]
    total_positives: int
    total_negatives: int
    flagged_count: int
    compute_latency_ms: float
    matched_budget_k: Optional[int] = None
    matched_budget_precision: Optional[float] = None
    matched_budget_recall: Optional[float] = None
    tie_policy: str = "neutral_sha256_account_id"
    pr_curve: list[dict[str, float]] = Field(default_factory=list)


class AblationRow(BaseModel):
    ablation_id: str
    label: str
    description: str
    definition: str = "family_points_zeroed_no_recalibration"
    precision: Optional[float]
    recall: Optional[float]
    f1: Optional[float]
    merchant_false_positives: int
    merchant_total: int
    flagged_count: int
    delta_f1_vs_full: Optional[float]


class EvaluationExample(BaseModel):
    account_id: str
    display_name: str
    bank_id: str
    account_type: AccountType
    pattern_id: str
    is_planted_mule: bool
    score: float
    independent_families: int = 0
    predicted_positive: bool
    reason_codes: list[str]
    classification: Literal["FP", "FN", "TP", "TN"]
    note: str


class BenchmarkResult(BaseModel):
    dataset_id: str
    account_count: int
    transaction_count: int
    trials: int = 3
    cold_ms: float = 0.0
    pipeline_compute_ms: float
    p95_compute_ms: float = 0.0
    under_2s_target: bool
    high_risk_count: int
    timing_boundary: str = "graph_build + feature_extraction + scoring (excludes HTTP serialization)"


class EvaluationResponse(BaseModel):
    schema_version: str = "v2.0"
    dataset_id: str
    seed: int
    at: str
    threshold: float
    is_exploratory_threshold: bool = False
    operational_threshold: float = 65.0
    policy_version: str = "v2.0"
    account_count: int
    transaction_count: int
    total_positives: int
    total_negatives: int
    merchant_count: int
    runtime_info: dict[str, str]
    api_response_ms: float
    modes: list[MetricsBlock]
    operational_modes: list[MetricsBlock] = Field(default_factory=list)
    ablations: list[AblationRow] = Field(default_factory=list)
    examples: list[EvaluationExample]
    multi_seed_summary: list[dict[str, float | str | int | None]] = Field(default_factory=list)
    pooled_summary: Optional[dict[str, float | int | str | None]] = None
    detection_timeline_summary: Optional[DetectionAggregateSummary] = None
    merchant_ablation: Optional[MerchantAblationResult] = None
    benchmark: Optional[BenchmarkResult] = None
    disclaimer: str = (
        "All metrics are measured on reproducible synthetic datasets. Score-threshold mode and "
        "operational alert mode (including the >=2 independent-family gate) are reported separately. "
        "Thresholds are frozen from eval_dev prior to held-out and blind challenge evaluation."
    )


class ReviewNoteRequest(BaseModel):
    status: ReviewStatus
    note: str = Field(default="", max_length=2000)


class ReviewNoteResponse(BaseModel):
    scenario_id: str
    session_id: str
    account_id: str
    status: ReviewStatus
    note: str
    updated_at: str


class HealthResponse(BaseModel):
    status: str
    version: str
    policy_version: str
    database_ready: bool
    scenarios_loaded: int
    api_time_utc: str
