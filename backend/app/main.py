from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .data_store import DataStore
from .evaluation import EvaluationEngine
from .evidence import build_cases, export_case_csv, trace_money_flow
from .features import extract_features
from .graph import SnapshotGraph, build_snapshot_graph, extract_focused_neighborhood, neutral_tie_key
from .novelties import (
    build_evidence_packet,
    compute_account_detection_timeline,
    compute_evidence_reveal,
    get_challenge_pair_detail,
    list_challenge_pairs,
    reveal_challenge_pair,
)
from .policy import OPERATIONAL_HIGH_THRESHOLD, POLICY_VERSION, SCORE_EXPERIMENT_DEFAULT_THRESHOLD
from .schemas import (
    AccountDetailResponse,
    ActivityPoint,
    ChallengePairDetail,
    ChallengePairSummary,
    ChallengeRevealResult,
    CompareResponse,
    DetectionTimelineResponse,
    EvaluationResponse,
    EvidencePacketRequest,
    EvidencePacketResponse,
    GraphEdge,
    GraphNode,
    GraphResponse,
    HealthResponse,
    RevealResponse,
    ReviewNoteRequest,
    ReviewNoteResponse,
    RiskAssessment,
    ScenarioMeta,
    ScoreBucket,
    SearchHit,
    SnapshotMetrics,
    SnapshotResponse,
    Transaction,
)
from .scoring import attach_session_notes, score_snapshot
from .simulator import BANK_MAP, BANKS
from .validation import (
    ALL_BANK_SET,
    parse_scope,
    parse_timestamp_utc,
    validate_bank_filter,
    validate_safe_id,
    validate_session_id,
)

app = FastAPI(
    title="MuleTrace API (V2)",
    description="Cross-Bank Fraud Intelligence Platform (HACKDAY 2.0 · FIN06 · Synthetic Data)",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = DataStore()
eval_engine = EvaluationEngine(store)

# Immutable snapshot cache keyed strictly by (scenario_id, eff_at, canon_scope).
# Cached RiskAssessment objects are NEVER mutated; session notes are copied on read.
_SNAP_CACHE: dict[tuple[str, str, str], tuple[SnapshotGraph, dict[str, RiskAssessment]]] = {}


def _get_scenario_or_404(scenario_id: str) -> ScenarioMeta:
    validate_safe_id(scenario_id, "scenario")
    meta = store.get_scenario(scenario_id)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown scenario '{scenario_id}'.")
    return meta


def _compute_snapshot_immutable(
    scenario_id: str,
    at: Optional[str],
    scope: str,
) -> tuple[ScenarioMeta, SnapshotGraph, dict[str, RiskAssessment]]:
    meta = _get_scenario_or_404(scenario_id)
    eff_at = parse_timestamp_utc(at, meta.default_at, meta.start_time, meta.end_time)
    canon_scope, _bank_set = parse_scope(scope)
    key = (scenario_id, eff_at, canon_scope)

    cached = _SNAP_CACHE.get(key)
    if cached is not None:
        return meta, cached[0], cached[1]

    accounts = store.get_accounts(scenario_id)
    txs = store.get_transactions(scenario_id)
    snap = build_snapshot_graph(scenario_id, accounts, txs, eff_at, scope=canon_scope)
    feats = extract_features(snap)
    anomaly_scores = eval_engine.predict_anomaly_scores(feats)
    assessments = score_snapshot(snap, feats, notes=None, anomaly_scores=anomaly_scores)

    if len(_SNAP_CACHE) > 36:
        _SNAP_CACHE.pop(next(iter(_SNAP_CACHE)))
    _SNAP_CACHE[key] = (snap, assessments)
    return meta, snap, assessments


def _snapshot_with_session(
    scenario_id: str,
    at: Optional[str],
    scope: str,
    session_id: str,
) -> tuple[ScenarioMeta, SnapshotGraph, dict[str, RiskAssessment]]:
    meta, snap, base_assess = _compute_snapshot_immutable(scenario_id, at, scope)
    notes = store.get_notes(scenario_id, session_id=session_id)
    return meta, snap, attach_session_notes(base_assess, notes)


def _build_activity_series(snap: SnapshotGraph, start_iso: str, end_iso: str, buckets: int = 14) -> list[ActivityPoint]:
    start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    span = max((end_dt - start_dt).total_seconds(), 1.0)
    step = span / buckets
    counts = [0] * buckets
    vols = [0] * buckets
    cb_cnts = [0] * buckets
    s_sec = int(start_dt.timestamp())

    for rec in snap.visible_txs:
        idx = int((rec.ts_sec - s_sec) / step)
        idx = max(0, min(buckets - 1, idx))
        counts[idx] += 1
        vols[idx] += rec.tx.amount_paise
        if rec.is_cross_bank:
            cb_cnts[idx] += 1

    series: list[ActivityPoint] = []
    for i in range(buckets):
        ts = datetime.fromtimestamp(s_sec + i * step, tz=timezone.utc)
        series.append(
            ActivityPoint(
                timestamp=ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                label=ts.strftime("%b %d %H:%M"),
                tx_count=counts[i],
                volume_paise=vols[i],
                cross_bank_count=cb_cnts[i],
            )
        )
    return series


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version="2.0.0",
        policy_version=POLICY_VERSION,
        database_ready=store.db_path.exists(),
        scenarios_loaded=len(store.list_scenarios()),
        api_time_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


@app.get("/api/scenarios", response_model=list[ScenarioMeta])
def list_scenarios() -> list[ScenarioMeta]:
    return store.list_scenarios()


@app.get("/api/snapshot", response_model=SnapshotResponse)
def get_snapshot(
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    x_session_id: Optional[str] = Header(default=None),
) -> SnapshotResponse:
    sid = validate_session_id(x_session_id)
    meta, snap, assessments = _snapshot_with_session(scenario, at, scope, sid)
    all_a = sorted(
        assessments.values(),
        key=lambda a: (-a.score, -a.out_amount_paise, neutral_tie_key(a.account_id)),
    )

    high_cnt = sum(1 for a in all_a if a.is_high_alert)
    mon_cnt = sum(1 for a in all_a if a.level == "monitor")
    low_cnt = sum(1 for a in all_a if a.level == "low")
    merch_cnt = sum(1 for a in all_a if a.account_type == "merchant")
    merch_high = sum(1 for a in all_a if a.account_type == "merchant" and a.is_high_alert)

    tot_tx = len(snap.visible_txs)
    cb_tx = sum(1 for r in snap.visible_txs if r.is_cross_bank)
    tot_vol = sum(r.tx.amount_paise for r in snap.visible_txs)
    cases = build_cases(snap, assessments)

    bucket_defs = [
        ("0–19", 0, 19, "low"),
        ("20–34", 20, 34, "low"),
        ("35–49", 35, 49, "monitor"),
        ("50–64", 50, 64, "monitor"),
        ("65–79", 65, 79, "high"),
        ("80–100", 80, 100, "high"),
    ]
    dist = [
        ScoreBucket(
            bucket=label,
            min_score=lo,
            max_score=hi,
            count=sum(1 for a in all_a if lo <= a.score <= hi or (hi == 100 and a.score > 100)),
            level=lvl,  # type: ignore[arg-type]
        )
        for label, lo, hi, lvl in bucket_defs
    ]

    return SnapshotResponse(
        scenario_id=meta.scenario_id,
        scope=snap.scope,
        at=snap.at,
        start_time=meta.start_time,
        end_time=meta.end_time,
        banks=BANKS,
        metrics=SnapshotMetrics(
            visible_accounts=len(snap.visible_account_ids),
            visible_transactions=tot_tx,
            total_volume_paise=tot_vol,
            cross_bank_transactions=cb_tx,
            cross_bank_share_pct=round((cb_tx / tot_tx) * 100.0, 1) if tot_tx else 0.0,
            high_risk_accounts=high_cnt,
            monitor_accounts=mon_cnt,
            low_risk_accounts=low_cnt,
            merchant_accounts=merch_cnt,
            merchant_high_risk=merch_high,
            active_cases=len(cases),
            hidden_external_transactions=snap.hidden_external_tx_count,
        ),
        score_distribution=dist,
        activity_series=_build_activity_series(snap, meta.start_time, meta.end_time),
        top_alerts=all_a[:25],
        cases=cases[:15],
        hero_refs={
            "hero_account_id": meta.hero_account_id,
            "hero_merchant_id": meta.hero_merchant_id,
            "hero_flash_merchant_id": meta.hero_flash_merchant_id,
            "hero_tx_id": meta.hero_tx_id,
            "hero_tx_at": meta.hero_tx_at,
            "hero_scope_demo": meta.hero_scope_demo,
        },
    )


@app.get("/api/accounts/search", response_model=list[SearchHit])
def search_accounts(
    q: str = Query(..., min_length=1, max_length=64),
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    limit: int = Query(12, ge=1, le=50),
) -> list[SearchHit]:
    """Search allowed visible accounts across the FULL scoped snapshot (even off-screen)."""
    _meta, snap, assessments = _compute_snapshot_immutable(scenario, at, scope)
    ql = q.strip().lower()
    hits: list[SearchHit] = []
    for aid in sorted(snap.visible_account_ids):
        acc = snap.all_accounts.get(aid)
        if not acc:
            continue
        if ql in aid.lower() or ql in acc.display_name.lower() or ql in acc.bank_id.lower():
            assess = assessments.get(aid)
            hits.append(
                SearchHit(
                    account_id=aid,
                    display_name=acc.display_name,
                    bank_id=acc.bank_id,
                    account_type=acc.account_type,
                    score=assess.score if assess else 0.0,
                    level=assess.level if assess else "low",
                    is_external=(aid in snap.external_counterparty_ids),
                )
            )
    hits.sort(key=lambda h: (-h.score, neutral_tie_key(h.account_id)))
    return hits[:limit]


@app.get("/api/graph", response_model=GraphResponse)
def get_graph(
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    focus: Optional[str] = Query(None),
    max_nodes: int = Query(40, ge=5, le=120),
    max_hops: int = Query(3, ge=1, le=4),
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    bank: Optional[str] = Query(None),
    include_focus_context: bool = Query(True),
    x_session_id: Optional[str] = Header(default=None),
) -> GraphResponse:
    sid = validate_session_id(x_session_id)
    eff_bank = validate_bank_filter(bank)
    meta, snap, assessments = _snapshot_with_session(scenario, at, scope, sid)
    score_map = {aid: a.score for aid, a in assessments.items()}

    eff_focus: Optional[str] = None
    if focus:
        validate_safe_id(focus, "focus account")
        if focus not in snap.agg_graph:
            # Do not silently ignore invalid/out-of-scope focus; return explicit empty graph if missing?
            # Actually return 404 when account does not exist in scenario, or empty if not yet visible.
            all_accs = store.get_accounts(scenario)
            if focus not in all_accs:
                raise HTTPException(status_code=404, detail=f"Focus account '{focus}' does not exist in scenario '{scenario}'.")
            return GraphResponse(
                scenario_id=meta.scenario_id,
                scope=snap.scope,
                at=snap.at,
                focus=focus,
                node_count=0,
                matched_node_count=0,
                context_node_count=0,
                edge_count=0,
                total_graph_nodes=len(snap.agg_graph.nodes),
                total_graph_edges=len(snap.agg_graph.edges),
                truncated=True,
                hidden_cross_bank_edges=snap.hidden_external_tx_count,
                applied_filters={"bank": eff_bank or "ALL", "min_score": min_score, "max_nodes": max_nodes, "max_hops": max_hops},
                nodes=[],
                edges=[],
            )
        eff_focus = focus

    selected_ids, context_only_ids, hop_dist, truncated = extract_focused_neighborhood(
        snap,
        score_map,
        focus_id=eff_focus,
        max_nodes=max_nodes,
        max_hops=max_hops,
        min_score_filter=min_score,
        bank_filter=eff_bank,
        include_focus_context=include_focus_context,
    )

    evidence_tx_set: set[str] = set()
    for aid in selected_ids:
        a = assessments.get(aid)
        if a and a.score >= 35.0:
            evidence_tx_set.update(a.evidence_tx_ids)

    hero_path_txs: set[str] = set()
    if meta.hero_tx_id and any(r.tx.transaction_id == meta.hero_tx_id for r in snap.visible_txs):
        try:
            ft = trace_money_flow(snap, meta.hero_account_id or "", root_tx_id=meta.hero_tx_id, strict_root_ownership=False)
            hero_path_txs = {s.transaction_id for s in ft.steps}
        except ValueError:
            hero_path_txs = set()

    nodes: list[GraphNode] = []
    for aid in sorted(selected_ids):
        acc = snap.all_accounts.get(aid)
        if not acc:
            continue
        assess = assessments.get(aid)
        binfo = BANK_MAP[acc.bank_id]
        nodes.append(
            GraphNode(
                id=aid,
                label=acc.display_name,
                bank_id=acc.bank_id,
                bank_name=binfo.short_name,
                bank_color=binfo.color,
                account_type=acc.account_type,
                category=acc.category,
                score=assess.score if assess else 0.0,
                level=assess.level if assess else "low",
                is_external=(aid in snap.external_counterparty_ids),
                is_focus=(aid == eff_focus),
                is_context_only=(aid in context_only_ids),
                in_count=assess.in_count if assess else 0,
                out_count=assess.out_count if assess else 0,
                in_amount_paise=assess.in_amount_paise if assess else 0,
                out_amount_paise=assess.out_amount_paise if assess else 0,
                reason_codes=assess.reason_codes if assess else [],
                review_status=assess.review_status if assess else "open",
                hop_distance=hop_dist.get(aid, 0),
            )
        )

    edges: list[GraphEdge] = []
    for u, v, data in sorted(snap.agg_graph.edges(data=True), key=lambda e: (e[0], e[1])):
        if u in selected_ids and v in selected_ids:
            tx_ids = data["tx_ids"]
            is_ev = any(t in evidence_tx_set for t in tx_ids)
            is_hero = any(t in hero_path_txs for t in tx_ids)
            is_ctx = (u in context_only_ids) or (v in context_only_ids)
            reasons: list[str] = []
            if is_ev:
                u_r = assessments[u].reason_codes if u in assessments else []
                v_r = assessments[v].reason_codes if v in assessments else []
                reasons = list(dict.fromkeys(u_r + v_r))[:3]
            edges.append(
                GraphEdge(
                    id=f"{u}->{v}",
                    source=u,
                    target=v,
                    tx_count=data["tx_count"],
                    amount_paise=data["amount_paise"],
                    first_timestamp=data["first_timestamp"],
                    last_timestamp=data["last_timestamp"],
                    tx_ids=tx_ids,
                    is_cross_bank=data["is_cross_bank"],
                    is_evidence=is_ev,
                    is_hero_path=is_hero,
                    is_context_edge=is_ctx,
                    evidence_reasons=reasons,
                )
            )

    matched_cnt = sum(1 for n in nodes if not n.is_context_only)
    ctx_cnt = sum(1 for n in nodes if n.is_context_only)

    return GraphResponse(
        scenario_id=meta.scenario_id,
        scope=snap.scope,
        at=snap.at,
        focus=eff_focus,
        node_count=len(nodes),
        matched_node_count=matched_cnt,
        context_node_count=ctx_cnt,
        edge_count=len(edges),
        total_graph_nodes=len(snap.agg_graph.nodes),
        total_graph_edges=len(snap.agg_graph.edges),
        truncated=truncated,
        hidden_cross_bank_edges=snap.hidden_external_tx_count,
        applied_filters={"bank": eff_bank or "ALL", "min_score": min_score, "max_nodes": max_nodes, "max_hops": max_hops},
        nodes=nodes,
        edges=edges,
    )


@app.get("/api/accounts/{account_id}", response_model=AccountDetailResponse)
def get_account_detail(
    account_id: str,
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    root_tx_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=5, le=200),
    x_session_id: Optional[str] = Header(default=None),
) -> AccountDetailResponse:
    """Strictly scoped account detail.

    Fixes V1 audit gap:
      - Remote accounts absent from the bank-scoped graph return HTTP 404.
      - Does NOT include cross-bank/shared scores or deltas in bank-only results.
        Use explicit `/api/reveal` for authorized simulation collaboration comparison.
      - Explicitly requested `root_tx_id` must be visible in this scope/cutoff AND
        linked to `account_id`, otherwise returns HTTP 400/404 instead of silently
        falling back or returning an unrelated transfer.
    """
    validate_safe_id(account_id, "account_id")
    sid = validate_session_id(x_session_id)
    meta, snap, assessments = _snapshot_with_session(scenario, at, scope, sid)

    # Strict visibility enforcement: account must be observable in the requested scope!
    if account_id not in snap.visible_account_ids or account_id not in assessments:
        raise HTTPException(
            status_code=404,
            detail=f"Account '{account_id}' is not visible under scope '{snap.scope}' at '{snap.at}'.",
        )

    assess = assessments[account_id]
    rel_recs = sorted(
        snap.in_txs.get(account_id, []) + snap.out_txs.get(account_id, []),
        key=lambda r: (-r.ts_sec, r.tx.transaction_id),
    )
    rel_txs: list[Transaction] = [r.tx for r in rel_recs]
    total_tx = len(rel_txs)
    start_i = (page - 1) * page_size
    paged = rel_txs[start_i : start_i + page_size]

    cases = build_cases(snap, assessments)
    case_sum = next((c for c in cases if account_id in c.member_account_ids), None)

    eff_root_tx: Optional[str] = None
    strict_own = False
    if root_tx_id:
        validate_safe_id(root_tx_id, "root_tx_id")
        eff_root_tx = root_tx_id
        strict_own = True
    elif meta.hero_tx_id and account_id == meta.hero_account_id and any(r.tx.transaction_id == meta.hero_tx_id for r in snap.visible_txs):
        eff_root_tx = meta.hero_tx_id
        strict_own = True

    try:
        flow = trace_money_flow(snap, account_id, root_tx_id=eff_root_tx, strict_root_ownership=strict_own)
    except ValueError as exc:
        msg = str(exc)
        code = 400 if "does not involve" in msg else 404
        raise HTTPException(status_code=code, detail=msg)

    return AccountDetailResponse(
        assessment=assess,
        transactions=paged,
        total_transactions=total_tx,
        page=page,
        page_size=page_size,
        case_summary=case_sum,
        flow_trace=flow,
        root_status=flow.root_selection_mode,
    )


@app.get("/api/compare", response_model=CompareResponse)
def compare_accounts(
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    left: Optional[str] = Query(None),
    right: Optional[str] = Query(None),
    x_session_id: Optional[str] = Header(default=None),
) -> CompareResponse:
    sid = validate_session_id(x_session_id)
    meta, snap, assessments = _snapshot_with_session(scenario, at, scope, sid)
    eff_left = left or meta.hero_account_id
    eff_right = right or meta.hero_merchant_id
    if not eff_left or not eff_right:
        raise HTTPException(status_code=400, detail="Specify both 'left' and 'right' account IDs.")
    validate_safe_id(eff_left, "left account")
    validate_safe_id(eff_right, "right account")

    if eff_left not in assessments:
        raise HTTPException(status_code=404, detail=f"Left account '{eff_left}' is not visible under scope '{snap.scope}'.")
    if eff_right not in assessments:
        raise HTTPException(status_code=404, detail=f"Right account '{eff_right}' is not visible under scope '{snap.scope}'.")

    la, ra = assessments[eff_left], assessments[eff_right]
    l_recs = sorted(snap.in_txs.get(eff_left, []) + snap.out_txs.get(eff_left, []), key=lambda r: (-r.ts_sec, r.tx.transaction_id))
    r_recs = sorted(snap.in_txs.get(eff_right, []) + snap.out_txs.get(eff_right, []), key=lambda r: (-r.ts_sec, r.tx.transaction_id))

    l_peers = {r.tx.sender_id if r.tx.receiver_id == eff_left else r.tx.receiver_id for r in l_recs}
    r_peers = {r.tx.sender_id if r.tx.receiver_id == eff_right else r.tx.receiver_id for r in r_recs}

    l_dwell = f"{la.median_dwell_minutes:.0f} min" if la.median_dwell_minutes is not None else "n/a"
    r_dwell = f"{ra.median_dwell_minutes:.0f} min" if ra.median_dwell_minutes is not None else "n/a"
    highlights = [
        f"Risk index gap: {la.score:.1f} ({la.level.upper()}) vs {ra.score:.1f} ({ra.level.upper()}).",
        f"Median dwell time: {l_dwell} for {eff_left} vs {r_dwell} for {eff_right}.",
        f"Inbound customer diversity: {la.unique_senders} unique sender(s) vs {ra.unique_senders} unique sender(s).",
        f"Supported retail context offset: -{la.merchant_reduction:.1f} pts vs -{ra.merchant_reduction:.1f} pts (observed history only).",
    ]

    return CompareResponse(
        scenario_id=meta.scenario_id,
        scope=snap.scope,
        at=snap.at,
        left=la,
        right=ra,
        left_transactions=[r.tx for r in l_recs[:25]],
        right_transactions=[r.tx for r in r_recs[:25]],
        shared_counterparties=sorted(l_peers & r_peers),
        contrast_highlights=highlights,
    )


# ── Novelty A: Cross-Bank Evidence Reveal ────────────────────────────────────
@app.get("/api/reveal", response_model=RevealResponse)
def reveal_evidence(
    account_id: str = Query(...),
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    from_scope: str = Query("INDUS"),
    to_scope: str = Query("shared"),
    x_session_id: Optional[str] = Header(default=None),
) -> RevealResponse:
    """Explicit synthetic collaboration comparison revealing newly visible evidence
    and exact reconciled per-family score deltas between two scopes."""
    validate_safe_id(account_id, "account_id")
    sid = validate_session_id(x_session_id)
    meta, from_snap, from_all = _snapshot_with_session(scenario, at, from_scope, sid)
    _m2, to_snap, to_all = _snapshot_with_session(scenario, at, to_scope, sid)

    if account_id not in from_all:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' is not visible in source scope '{from_snap.scope}'.")
    if account_id not in to_all:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' is not visible in target scope '{to_snap.scope}'.")

    return compute_evidence_reveal(
        scenario_id=meta.scenario_id,
        account_id=account_id,
        at=from_snap.at,
        from_snap=from_snap,
        to_snap=to_snap,
        from_assess=from_all[account_id],
        to_assess=to_all[account_id],
    )


# ── Novelty B: Early Detection Timeline ──────────────────────────────────────
@app.get("/api/timeline/detection", response_model=DetectionTimelineResponse)
def get_detection_timeline(
    account_id: str = Query(...),
    scenario: str = Query("demo_main"),
    interval_hours: float = Query(6.0, ge=1.0, le=24.0),
    at: Optional[str] = Query(None),
) -> DetectionTimelineResponse:
    validate_safe_id(account_id, "account_id")
    meta = _get_scenario_or_404(scenario)
    horizon_end = parse_timestamp_utc(at, meta.end_time, meta.start_time, meta.end_time)
    try:
        return compute_account_detection_timeline(store, meta, account_id, interval_hours=interval_hours, horizon_end=horizon_end)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ── Novelty C: Blind Merchant Challenge Lab ──────────────────────────────────
@app.get("/api/challenge/pairs", response_model=list[ChallengePairSummary])
def get_challenge_pairs(x_session_id: Optional[str] = Header(default=None)) -> list[ChallengePairSummary]:
    sid = validate_session_id(x_session_id)
    return list_challenge_pairs(store, sid)


@app.get("/api/challenge/pairs/{pair_id}", response_model=ChallengePairDetail)
def get_challenge_pair(pair_id: str) -> ChallengePairDetail:
    validate_safe_id(pair_id, "pair_id")
    try:
        return get_challenge_pair_detail(store, pair_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/challenge/pairs/{pair_id}/reveal", response_model=ChallengeRevealResult)
def post_challenge_reveal(
    pair_id: str,
    chosen_account_id: str = Query(...),
    x_session_id: Optional[str] = Header(default=None),
) -> ChallengeRevealResult:
    validate_safe_id(pair_id, "pair_id")
    validate_safe_id(chosen_account_id, "chosen_account_id")
    sid = validate_session_id(x_session_id)
    try:
        return reveal_challenge_pair(store, pair_id, chosen_account_id, sid)
    except ValueError as exc:
        raise HTTPException(status_code=400 if "must be either" in str(exc) else 404, detail=str(exc))


@app.post("/api/challenge/reset")
def reset_challenge(x_session_id: Optional[str] = Header(default=None)):
    sid = validate_session_id(x_session_id)
    store.reset_challenge_choices(sid)
    return {"status": "ok", "session_id": sid}


# ── Novelty D: Minimal Collaborative Evidence Packet ─────────────────────────
@app.post("/api/packets/{account_id}", response_model=EvidencePacketResponse)
def create_evidence_packet(
    account_id: str,
    body: EvidencePacketRequest,
    x_session_id: Optional[str] = Header(default=None),
) -> EvidencePacketResponse:
    validate_safe_id(account_id, "account_id")
    sid = validate_session_id(x_session_id)
    recip = body.recipient_bank.strip().upper()
    if recip not in ALL_BANK_SET:
        raise HTTPException(status_code=400, detail=f"Invalid recipient bank '{body.recipient_bank}'.")

    meta, snap, assessments = _snapshot_with_session(body.scenario, body.at, body.source_scope, sid)
    if account_id not in assessments:
        raise HTTPException(
            status_code=404,
            detail=f"Account '{account_id}' is not visible under source scope '{snap.scope}'.",
        )

    expanded_refs: Optional[list[dict[str, str | int]]] = None
    if body.include_expanded_paths:
        ft = trace_money_flow(snap, account_id, strict_root_ownership=False, max_steps=16)
        expanded_refs = [
            {
                "hop": st.hop,
                "tx_ref": st.transaction_id,
                "sender_bank": st.sender_bank,
                "receiver_bank": st.receiver_bank,
                **({"timestamp_utc": st.timestamp} if body.include_timestamps else {}),
                **({"amount_paise": st.amount_paise} if body.include_amounts else {}),
            }
            for st in ft.steps
        ]

    # Mark collaboration-derived when source scope spans multiple institutions
    is_collab = len(snap.scope_banks) > 1
    return build_evidence_packet(
        req=body,
        account_id=account_id,
        cutoff_at=snap.at,
        source_snap=snap,
        source_assess=assessments[account_id],
        recipient_bank=recip,
        is_collab_derived=is_collab,
        expanded_path_tx_ids=expanded_refs,
    )


@app.get("/api/evaluation", response_model=EvaluationResponse)
def get_evaluation(
    dataset: str = Query("eval_heldout"),
    threshold: float = Query(SCORE_EXPERIMENT_DEFAULT_THRESHOLD, ge=15.0, le=90.0),
) -> EvaluationResponse:
    validate_safe_id(dataset, "dataset")
    try:
        return eval_engine.evaluate(dataset_id=dataset, threshold=threshold, include_benchmark=True, include_detection_timeline=True)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/cases/{account_id}/export")
def export_case(
    account_id: str,
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    root_tx_id: Optional[str] = Query(None),
    format: str = Query("json", pattern="^(json|csv)$"),
    x_session_id: Optional[str] = Header(default=None),
):
    validate_safe_id(account_id, "account_id")
    sid = validate_session_id(x_session_id)
    meta, snap, assessments = _snapshot_with_session(scenario, at, scope, sid)
    if account_id not in assessments:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not visible in scope '{snap.scope}'.")

    assess = assessments[account_id]
    rel_recs = sorted(snap.in_txs.get(account_id, []) + snap.out_txs.get(account_id, []), key=lambda r: (r.ts_sec, r.tx.transaction_id))
    txs = [r.tx for r in rel_recs]

    eff_root = root_tx_id if root_tx_id else (meta.hero_tx_id if account_id == meta.hero_account_id and any(r.tx.transaction_id == meta.hero_tx_id for r in snap.visible_txs) else None)
    try:
        flow = trace_money_flow(snap, account_id, root_tx_id=eff_root, strict_root_ownership=bool(eff_root))
    except ValueError as exc:
        raise HTTPException(status_code=400 if "does not involve" in str(exc) else 404, detail=str(exc))

    if format == "csv":
        return PlainTextResponse(
            content=export_case_csv(assess, txs, flow),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="muletrace-{account_id}.csv"'},
        )

    return JSONResponse(
        content={
            "report_title": "MuleTrace V2 Synthetic Case Evidence Export",
            "policy_version": POLICY_VERSION,
            "operational_threshold": OPERATIONAL_HIGH_THRESHOLD,
            "disclaimer": "All entities, banks, and transactions are fictional synthetic data. Risk scores support human review.",
            "exported_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scenario_id": meta.scenario_id,
            "scope": snap.scope,
            "snapshot_at_utc": snap.at,
            "assessment": assess.model_dump(),
            "flow_trace_heuristic": flow.model_dump(),
            "transactions": [t.model_dump() for t in txs],
        },
        headers={"Content-Disposition": f'attachment; filename="muletrace-{account_id}.json"'},
    )


@app.post("/api/cases/{account_id}/note", response_model=ReviewNoteResponse)
def save_review_note(
    account_id: str,
    body: ReviewNoteRequest,
    scenario: str = Query("demo_main"),
    x_session_id: Optional[str] = Header(default=None),
) -> ReviewNoteResponse:
    validate_safe_id(account_id, "account_id")
    sid = validate_session_id(x_session_id)
    _get_scenario_or_404(scenario)
    accounts = store.get_accounts(scenario)
    if account_id not in accounts:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not found in scenario '{scenario}'.")
    updated_at = store.upsert_note(scenario, account_id, body.status, body.note, session_id=sid)
    return ReviewNoteResponse(
        scenario_id=scenario,
        session_id=sid,
        account_id=account_id,
        status=body.status,
        note=body.note,
        updated_at=updated_at,
    )


@app.post("/api/cases/reset-notes")
def reset_notes(
    scenario: str = Query("demo_main"),
    x_session_id: Optional[str] = Header(default=None),
):
    sid = validate_session_id(x_session_id)
    _get_scenario_or_404(scenario)
    store.reset_session_notes(scenario, sid)
    return {"status": "ok", "session_id": sid, "scenario_id": scenario}


# Serve built Vite frontend in single-container production mode
_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST_DIR.exists():
    assets_dir = _DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = _DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_DIST_DIR / "index.html"))
