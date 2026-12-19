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
    is_evaluation: bool
    is_benchmark: bool = False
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
    evidence_reasons: list[str] = Field(default_factory=list)


class GraphResponse(BaseModel):
    scenario_id: str
    scope: str
    at: str
    focus: Optional[str] = None
    node_count: int
    edge_count: int
    total_graph_nodes: int
    total_graph_edges: int
    truncated: bool
    hidden_cross_bank_edges: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class FlowStep(BaseModel):
    hop: int
    transaction_id: str
    sender_id: str
    sender_bank: str
    receiver_id: str
    receiver_bank: str
    timestamp: str
    amount_paise: int
    estimated_attributed_paise: int
    dwell_minutes: Optional[float] = None
    is_cross_bank: bool


class FlowTrace(BaseModel):
    root_transaction_id: Optional[str] = None
    root_account_id: str
    root_amount_paise: int
    time_window_hours: int
    max_hops: int
    total_downstream_attributed_paise: int
    banks_reached: list[str]
    accounts_reached: list[str]
    steps: list[FlowStep]
    is_heuristic_estimate: bool = True
    disclaimer: str = (
        "Heuristic running-balance estimate. Actual funds may be commingled with other balances; "
        "every traced link requires human analyst verification."
    )


class AccountDetailResponse(BaseModel):
    assessment: RiskAssessment
    transactions: list[Transaction]
    total_transactions: int
    page: int
    page_size: int
    case_summary: Optional[CaseSummary] = None
    flow_trace: Optional[FlowTrace] = None
    scope_comparison: Optional[dict[str, float]] = None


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


class ConfusionMatrix(BaseModel):
    tp: int
    fp: int
    tn: int
    fn: int


class MetricsBlock(BaseModel):
    mode: str
    label: str
    description: str
    threshold: float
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
    pr_curve: list[dict[str, float]] = Field(default_factory=list)


class EvaluationExample(BaseModel):
    account_id: str
    display_name: str
    bank_id: str
    account_type: AccountType
    pattern_id: str
    is_planted_mule: bool
    score: float
    predicted_positive: bool
    reason_codes: list[str]
    classification: Literal["FP", "FN", "TP", "TN"]
    note: str


class BenchmarkResult(BaseModel):
    dataset_id: str
    account_count: int
    transaction_count: int
    pipeline_compute_ms: float
    under_2s_target: bool
    high_risk_count: int


class EvaluationResponse(BaseModel):
    dataset_id: str
    seed: int
    at: str
    threshold: float
    account_count: int
    transaction_count: int
    total_positives: int
    total_negatives: int
    merchant_count: int
    runtime_info: dict[str, str]
    api_response_ms: float
    modes: list[MetricsBlock]
    examples: list[EvaluationExample]
    multi_seed_summary: list[dict[str, float | str | int | None]] = Field(default_factory=list)
    benchmark: Optional[BenchmarkResult] = None
    disclaimer: str = (
        "All metrics are measured on reproducible held-out synthetic datasets with overlapping behavioral "
        "distributions. Thresholds are tuned on eval_dev and applied unchanged to held-out seeds."
    )


class ReviewNoteRequest(BaseModel):
    status: ReviewStatus
    note: str = Field(default="", max_length=2000)


class ReviewNoteResponse(BaseModel):
    scenario_id: str
    account_id: str
    status: ReviewStatus
    note: str
    updated_at: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database_ready: bool
    scenarios_loaded: int
    api_time_utc: str
