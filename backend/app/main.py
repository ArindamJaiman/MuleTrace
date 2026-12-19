from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .data_store import DataStore
from .evaluation import EvaluationEngine
from .evidence import build_cases, export_case_csv, trace_money_flow
from .features import extract_features
from .graph import SnapshotGraph, build_snapshot_graph, extract_focused_neighborhood
from .schemas import (
    AccountDetailResponse,
    ActivityPoint,
    CompareResponse,
    EvaluationResponse,
    GraphEdge,
    GraphNode,
    GraphResponse,
    HealthResponse,
    ReviewNoteRequest,
    ReviewNoteResponse,
    RiskAssessment,
    ScenarioMeta,
    ScoreBucket,
    SnapshotMetrics,
    SnapshotResponse,
    Transaction,
)
from .scoring import score_snapshot
from .simulator import BANK_MAP, BANKS

app = FastAPI(
    title="MuleTrace API",
    description="Cross-Bank Fraud Intelligence Platform (HACKDAY 2.0 · FIN06 · Synthetic Data)",
    version="1.0.0",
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

# Lightweight in-memory snapshot cache keyed by (scenario_id, at, scope)
_SNAP_CACHE: dict[tuple[str, str, str], tuple[SnapshotGraph, dict[str, RiskAssessment]]] = {}
_VALID_SCOPES = {"shared", "INDUS", "SOVRN", "KAVRI", "ARAV"}


def _normalize_scope(scope: str) -> str:
    s = scope.strip()
    if s.lower() == "shared":
        return "shared"
    su = s.upper()
    if su not in _VALID_SCOPES:
        raise HTTPException(status_code=400, detail=f"Invalid scope '{scope}'. Use 'shared' or one of {sorted(_VALID_SCOPES - {'shared'})}.")
    return su


def _get_scenario_or_404(scenario_id: str) -> ScenarioMeta:
    meta = store.get_scenario(scenario_id)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown scenario '{scenario_id}'.")
    return meta


def _compute_snapshot(scenario_id: str, at: Optional[str], scope: str) -> tuple[ScenarioMeta, SnapshotGraph, dict[str, RiskAssessment]]:
    meta = _get_scenario_or_404(scenario_id)
    eff_at = at or meta.default_at
    eff_scope = _normalize_scope(scope)
    key = (scenario_id, eff_at, eff_scope)

    cached = _SNAP_CACHE.get(key)
    notes = store.get_notes(scenario_id)
    if cached is not None:
        snap, assessments = cached
        # Refresh mutable analyst review notes cleanly without recomputing graph
        for aid, assess in assessments.items():
            if aid in notes:
                st, nt, _ = notes[aid]
                assess.review_status = st
                assess.review_note = nt
            else:
                assess.review_status = "open"
                assess.review_note = None
        return meta, snap, assessments

    accounts = store.get_accounts(scenario_id)
    txs = store.get_transactions(scenario_id)
    snap = build_snapshot_graph(scenario_id, accounts, txs, eff_at, scope=eff_scope)
    feats = extract_features(snap)
    anomaly_scores = eval_engine.predict_anomaly_scores(feats)
    assessments = score_snapshot(snap, feats, notes=notes, anomaly_scores=anomaly_scores)

    # Keep cache bounded
    if len(_SNAP_CACHE) > 24:
        _SNAP_CACHE.pop(next(iter(_SNAP_CACHE)))
    _SNAP_CACHE[key] = (snap, assessments)
    return meta, snap, assessments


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
        if idx >= buckets:
            idx = buckets - 1
        if idx < 0:
            idx = 0
        counts[idx] += 1
        vols[idx] += rec.tx.amount_paise
        if rec.is_cross_bank:
            cb_cnts[idx] += 1

    series: list[ActivityPoint] = []
    for i in range(buckets):
        ts = datetime.fromtimestamp(s_sec + i * step, tz=timezone.utc)
        # Display label in IST (+05:30)
        ist_ts = ts.astimezone(timezone.utc)
        series.append(
            ActivityPoint(
                timestamp=ist_ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                label=ist_ts.strftime("%b %d %H:%M"),
                tx_count=counts[i],
                volume_paise=vols[i],
                cross_bank_count=cb_cnts[i],
            )
        )
    return series


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    scenarios = store.list_scenarios()
    return HealthResponse(
        status="ok",
        version="1.0.0",
        database_ready=store.db_path.exists(),
        scenarios_loaded=len(scenarios),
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
) -> SnapshotResponse:
    meta, snap, assessments = _compute_snapshot(scenario, at, scope)
    all_a = list(assessments.values())
    all_a.sort(key=lambda a: (a.score, a.out_amount_paise), reverse=True)

    high_cnt = sum(1 for a in all_a if a.level == "high")
    mon_cnt = sum(1 for a in all_a if a.level == "monitor")
    low_cnt = sum(1 for a in all_a if a.level == "low")
    merch_cnt = sum(1 for a in all_a if a.account_type == "merchant")
    merch_high = sum(1 for a in all_a if a.account_type == "merchant" and a.level == "high")

    tot_tx = len(snap.visible_txs)
    cb_tx = sum(1 for r in snap.visible_txs if r.is_cross_bank)
    tot_vol = sum(r.tx.amount_paise for r in snap.visible_txs)

    cases = build_cases(snap, assessments)

    # Score distribution buckets
    bucket_defs = [
        ("0–19", 0, 19, "low"),
        ("20–34", 20, 34, "low"),
        ("35–49", 35, 49, "monitor"),
        ("50–64", 50, 64, "monitor"),
        ("65–79", 65, 79, "high"),
        ("80–100", 80, 100, "high"),
    ]
    dist: list[ScoreBucket] = []
    for label, lo, hi, lvl in bucket_defs:
        cnt = sum(1 for a in all_a if lo <= a.score <= hi or (hi == 100 and a.score > 100))
        dist.append(ScoreBucket(bucket=label, min_score=lo, max_score=hi, count=cnt, level=lvl))  # type: ignore[arg-type]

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
            "hero_scope_demo": meta.hero_scope_demo,
        },
    )


@app.get("/api/graph", response_model=GraphResponse)
def get_graph(
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    focus: Optional[str] = Query(None),
    max_nodes: int = Query(58, ge=10, le=120),
    max_hops: int = Query(3, ge=1, le=4),
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    bank: Optional[str] = Query(None),
) -> GraphResponse:
    meta, snap, assessments = _compute_snapshot(scenario, at, scope)
    score_map = {aid: a.score for aid, a in assessments.items()}

    # If focus isn't specified, keep demo legible around hero cluster if present
    eff_focus = focus
    if eff_focus and eff_focus not in snap.agg_graph:
        eff_focus = None

    selected_ids, hop_dist, truncated = extract_focused_neighborhood(
        snap,
        score_map,
        focus_id=eff_focus,
        max_nodes=max_nodes,
        max_hops=max_hops,
        min_score_filter=min_score,
        bank_filter=bank,
    )

    # Identify evidence tx IDs & hero flow path tx IDs for crisp highlighting
    evidence_tx_set: set[str] = set()
    for aid in selected_ids:
        a = assessments.get(aid)
        if a and a.score >= 35.0:
            evidence_tx_set.update(a.evidence_tx_ids)

    hero_path_txs: set[str] = set()
    if meta.hero_tx_id and any(r.tx.transaction_id == meta.hero_tx_id for r in snap.visible_txs):
        ft = trace_money_flow(snap, meta.hero_account_id or "", root_tx_id=meta.hero_tx_id)
        hero_path_txs = {s.transaction_id for s in ft.steps}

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
    for u, v, data in snap.agg_graph.edges(data=True):
        if u in selected_ids and v in selected_ids:
            tx_ids = data["tx_ids"]
            is_ev = any(t in evidence_tx_set for t in tx_ids)
            is_hero = any(t in hero_path_txs for t in tx_ids)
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
                    evidence_reasons=reasons,
                )
            )

    return GraphResponse(
        scenario_id=meta.scenario_id,
        scope=snap.scope,
        at=snap.at,
        focus=eff_focus,
        node_count=len(nodes),
        edge_count=len(edges),
        total_graph_nodes=len(snap.agg_graph.nodes),
        total_graph_edges=len(snap.agg_graph.edges),
        truncated=truncated,
        hidden_cross_bank_edges=snap.hidden_external_tx_count,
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
) -> AccountDetailResponse:
    meta, snap, assessments = _compute_snapshot(scenario, at, scope)
    accounts = store.get_accounts(scenario)
    if account_id not in accounts:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not found in scenario '{scenario}'.")

    if account_id not in assessments:
        # Account exists in scenario but has no visible transactions by this cutoff/scope
        acc = accounts[account_id]
        binfo = BANK_MAP[acc.bank_id]
        assess = RiskAssessment(
            account_id=acc.account_id,
            display_name=acc.display_name,
            bank_id=acc.bank_id,
            bank_name=binfo.display_name,
            account_type=acc.account_type,
            category=acc.category,
            opened_at=acc.opened_at,
            score=0.0,
            raw_score=0.0,
            merchant_reduction=0.0,
            level="low",
            independent_families_triggered=0,
            scope=snap.scope,
            at=snap.at,
        )
        return AccountDetailResponse(
            assessment=assess,
            transactions=[],
            total_transactions=0,
            page=page,
            page_size=page_size,
        )

    assess = assessments[account_id]
    rel_recs = sorted(
        snap.in_txs.get(account_id, []) + snap.out_txs.get(account_id, []),
        key=lambda r: r.ts_sec,
        reverse=True,
    )
    rel_txs: list[Transaction] = [r.tx for r in rel_recs]
    total_tx = len(rel_txs)
    start_i = (page - 1) * page_size
    paged = rel_txs[start_i : start_i + page_size]

    cases = build_cases(snap, assessments)
    case_sum = next((c for c in cases if account_id in c.member_account_ids), None)

    eff_root_tx = root_tx_id
    if not eff_root_tx and meta.hero_tx_id and account_id == meta.hero_account_id:
        eff_root_tx = meta.hero_tx_id
    flow = trace_money_flow(snap, account_id, root_tx_id=eff_root_tx)

    # Compare home-bank vs shared score for transparency
    home_bank = accounts[account_id].bank_id
    _, _, shared_a = _compute_snapshot(scenario, at or meta.default_at, "shared")
    _, _, home_a = _compute_snapshot(scenario, at or meta.default_at, home_bank)
    scope_cmp = {
        "home_bank": home_a[account_id].score if account_id in home_a else 0.0,
        "shared": shared_a[account_id].score if account_id in shared_a else 0.0,
        "delta": round(
            (shared_a[account_id].score if account_id in shared_a else 0.0)
            - (home_a[account_id].score if account_id in home_a else 0.0),
            2,
        ),
    }

    return AccountDetailResponse(
        assessment=assess,
        transactions=paged,
        total_transactions=total_tx,
        page=page,
        page_size=page_size,
        case_summary=case_sum,
        flow_trace=flow,
        scope_comparison=scope_cmp,
    )


@app.get("/api/compare", response_model=CompareResponse)
def compare_accounts(
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    left: str = Query("MULE-IND-001"),
    right: str = Query("MERCH-KAV-001"),
) -> CompareResponse:
    meta, snap, assessments = _compute_snapshot(scenario, at, scope)
    if left not in assessments:
        raise HTTPException(status_code=404, detail=f"Left account '{left}' has no visible activity in this snapshot.")
    if right not in assessments:
        raise HTTPException(status_code=404, detail=f"Right account '{right}' has no visible activity in this snapshot.")

    la, ra = assessments[left], assessments[right]
    l_recs = sorted(snap.in_txs.get(left, []) + snap.out_txs.get(left, []), key=lambda r: r.ts_sec, reverse=True)
    r_recs = sorted(snap.in_txs.get(right, []) + snap.out_txs.get(right, []), key=lambda r: r.ts_sec, reverse=True)

    l_peers = {r.tx.sender_id if r.tx.receiver_id == left else r.tx.receiver_id for r in l_recs}
    r_peers = {r.tx.sender_id if r.tx.receiver_id == right else r.tx.receiver_id for r in r_recs}
    shared_peers = sorted(l_peers & r_peers)

    highlights: list[str] = []
    l_dwell = f"{la.median_dwell_minutes:.0f} min" if la.median_dwell_minutes is not None else "n/a"
    r_dwell = f"{ra.median_dwell_minutes:.0f} min" if ra.median_dwell_minutes is not None else "n/a"
    highlights.append(f"Risk index gap: {la.score:.1f} ({la.level.upper()}) vs {ra.score:.1f} ({ra.level.upper()}).")
    highlights.append(f"Median dwell time: {l_dwell} for {left} vs {r_dwell} for {right}.")
    highlights.append(
        f"Inbound customer diversity: {la.unique_senders} unique sender(s) vs {ra.unique_senders} unique sender(s)."
    )
    highlights.append(
        f"Supported retail context offset: -{la.merchant_reduction:.1f} pts vs -{ra.merchant_reduction:.1f} pts "
        "(earned purely from observed history and settlement cadence, never account type alone)."
    )

    return CompareResponse(
        scenario_id=meta.scenario_id,
        scope=snap.scope,
        at=snap.at,
        left=la,
        right=ra,
        left_transactions=[r.tx for r in l_recs[:25]],
        right_transactions=[r.tx for r in r_recs[:25]],
        shared_counterparties=shared_peers,
        contrast_highlights=highlights,
    )


@app.get("/api/evaluation", response_model=EvaluationResponse)
def get_evaluation(
    dataset: str = Query("eval_heldout"),
    threshold: float = Query(55.0, ge=15.0, le=90.0),
) -> EvaluationResponse:
    try:
        return eval_engine.evaluate(dataset_id=dataset, threshold=threshold, include_benchmark=True)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/cases/{account_id}/export")
def export_case(
    account_id: str,
    scenario: str = Query("demo_main"),
    at: Optional[str] = Query(None),
    scope: str = Query("shared"),
    format: str = Query("json", pattern="^(json|csv)$"),
):
    meta, snap, assessments = _compute_snapshot(scenario, at, scope)
    if account_id not in assessments:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not found in visible snapshot.")

    assess = assessments[account_id]
    rel_recs = sorted(snap.in_txs.get(account_id, []) + snap.out_txs.get(account_id, []), key=lambda r: r.ts_sec)
    txs = [r.tx for r in rel_recs]
    eff_root = meta.hero_tx_id if account_id == meta.hero_account_id else None
    flow = trace_money_flow(snap, account_id, root_tx_id=eff_root)

    if format == "csv":
        csv_text = export_case_csv(assess, txs, flow)
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="muletrace-{account_id}.csv"'},
        )

    payload = {
        "report_title": "MuleTrace Synthetic Case Evidence Export",
        "disclaimer": "All entities, banks, and transactions are fictional synthetic data. Risk scores support human review.",
        "exported_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scenario_id": meta.scenario_id,
        "scope": snap.scope,
        "snapshot_at_utc": snap.at,
        "assessment": assess.model_dump(),
        "flow_trace_heuristic": flow.model_dump(),
        "transactions": [t.model_dump() for t in txs],
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="muletrace-{account_id}.json"'},
    )


@app.post("/api/cases/{account_id}/note", response_model=ReviewNoteResponse)
def save_review_note(
    account_id: str,
    body: ReviewNoteRequest,
    scenario: str = Query("demo_main"),
) -> ReviewNoteResponse:
    _get_scenario_or_404(scenario)
    accounts = store.get_accounts(scenario)
    if account_id not in accounts:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not found in scenario '{scenario}'.")
    updated_at = store.upsert_note(scenario, account_id, body.status, body.note)
    return ReviewNoteResponse(
        scenario_id=scenario,
        account_id=account_id,
        status=body.status,
        note=body.note,
        updated_at=updated_at,
    )


# Serve built Vite frontend in single-container production mode if frontend/dist exists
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
