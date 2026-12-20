"""Implementations for MuleTrace V2's four signature novelty features:
  A. Cross-Bank Evidence Reveal (exact paired deltas, clipping reconciliation, partial subsets)
  B. Early Detection Timeline (frozen operational alert onset, lead-time arithmetic)
  C. Blind Merchant Challenge Lab (concealed neutral pair review + merchant ablation)
  D. Minimal Collaborative Evidence Packet (allowlisted data-minimization JSON + SHA-256 digest)
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Callable, Optional

from .data_store import DataStore
from .features import extract_features
from .graph import SnapshotGraph, build_snapshot_graph, parse_iso_utc
from .policy import (
    OPERATIONAL_HIGH_THRESHOLD,
    OPERATIONAL_MONITOR_THRESHOLD,
    POLICY_VERSION,
    RISK_FAMILIES,
)
from .schemas import (
    ChallengeAccountBlindView,
    ChallengePairDetail,
    ChallengePairSummary,
    ChallengeRevealResult,
    DetectionAggregateSummary,
    DetectionTimelinePoint,
    DetectionTimelineResponse,
    EvidencePacket,
    EvidencePacketRequest,
    EvidencePacketResponse,
    FamilyDelta,
    RevealEdgeRecord,
    RevealResponse,
    RiskAssessment,
    ScenarioMeta,
)
from .scoring import score_snapshot
from .simulator import BANK_IDS

_FAMILY_LABELS = {
    "pass_through": "Rapid pass-through behavior",
    "network_structure": "Suspicious network topology",
    "concentration": "Counterparty concentration / fan motif",
    "velocity": "Velocity / behavioral spike",
    "cross_bank": "Cross-bank layering context",
    "merchant_context": "Supported retail context offset",
}


def _ist_label(iso_utc: str) -> str:
    dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=5, minutes=30)))
    return dt.strftime("%b %d %H:%M")


def _account_token(scenario_id: str, account_id: str) -> str:
    digest = hashlib.sha256(f"tok:{scenario_id}:{account_id}".encode("utf-8")).hexdigest()[:12].upper()
    return f"TOK-{digest}"


# ── Novelty A: Cross-Bank Evidence Reveal ────────────────────────────────────
def compute_evidence_reveal(
    scenario_id: str,
    account_id: str,
    at: str,
    from_snap: SnapshotGraph,
    to_snap: SnapshotGraph,
    from_assess: RiskAssessment,
    to_assess: RiskAssessment,
) -> RevealResponse:
    """Compute exact, reconciled paired scope comparison from actual snapshot objects."""
    from_tx_ids = {r.tx.transaction_id for r in from_snap.visible_txs}
    to_tx_ids = {r.tx.transaction_id for r in to_snap.visible_txs}
    newly_vis_txs = sorted(to_tx_ids - from_tx_ids)
    newly_vis_tx_set = set(newly_vis_txs)

    newly_vis_accounts = sorted(to_snap.visible_account_ids - from_snap.visible_account_ids)

    # Identify newly visible edges (prioritizing edges touching the selected account or its 2-hop neighborhood)
    edge_map: dict[tuple[str, str], RevealEdgeRecord] = {}
    for rec in to_snap.visible_txs:
        tx = rec.tx
        if tx.transaction_id not in newly_vis_tx_set:
            continue
        key = (tx.sender_id, tx.receiver_id)
        if key not in edge_map:
            edge_map[key] = RevealEdgeRecord(
                source=tx.sender_id,
                target=tx.receiver_id,
                sender_bank=tx.sender_bank,
                receiver_bank=tx.receiver_bank,
                tx_count=1,
                amount_paise=tx.amount_paise,
                tx_ids=[tx.transaction_id],
                is_cross_bank=rec.is_cross_bank,
            )
        else:
            er = edge_map[key]
            er.tx_count += 1
            er.amount_paise += tx.amount_paise
            if len(er.tx_ids) < 10:
                er.tx_ids.append(tx.transaction_id)

    # Sort newly visible edges deterministically: evidence edges touching account first, then highest amount
    to_ev_set = set(to_assess.evidence_tx_ids)
    newly_vis_edges = sorted(
        edge_map.values(),
        key=lambda e: (
            0 if any(t in to_ev_set for t in e.tx_ids) else 1,
            0 if (e.source == account_id or e.target == account_id) else 1,
            -e.amount_paise,
            e.source,
            e.target,
        ),
    )[:40]

    from_sig_map = {s.signal_family: s for s in from_assess.signals}
    to_sig_map = {s.signal_family: s for s in to_assess.signals}

    family_deltas: list[FamilyDelta] = []
    for fam in (*RISK_FAMILIES, "merchant_context"):
        fs = from_sig_map.get(fam)
        ts = to_sig_map.get(fam)
        fp = round(fs.points if fs else 0.0, 2)
        tp = round(ts.points if ts else 0.0, 2)
        dl = round(tp - fp, 2)
        new_ev = sorted(t for t in (ts.evidence_tx_ids if ts else []) if t in newly_vis_tx_set)
        if fs is None and ts is not None:
            status = "new"
        elif fs is not None and ts is None:
            status = "removed"
        elif abs(dl) < 0.01:
            status = "unchanged"
        elif (fam != "merchant_context" and dl > 0) or (fam == "merchant_context" and dl < 0):
            status = "strengthened" if new_ev else "unchanged_context"
        else:
            status = "weakened"

        if fs is not None or ts is not None:
            family_deltas.append(
                FamilyDelta(
                    signal_family=fam,
                    label=_FAMILY_LABELS.get(fam, fam),
                    from_points=fp,
                    to_points=tp,
                    delta=dl,
                    from_reason_code=fs.reason_code if fs else None,
                    to_reason_code=ts.reason_code if ts else None,
                    status=status,  # type: ignore[arg-type]
                    newly_visible_tx_ids=new_ev[:8],
                )
            )

    raw_delta = round(to_assess.raw_score - from_assess.raw_score, 2)
    merch_offset_delta = round(to_assess.merchant_reduction - from_assess.merchant_reduction, 2)
    unclipped_delta = round(raw_delta - merch_offset_delta, 2)
    score_delta = round(to_assess.score - from_assess.score, 2)
    clip_adj = round(score_delta - unclipped_delta, 2)
    recon_err = round(score_delta - (unclipped_delta + clip_adj), 4)

    lvl_changed = from_assess.level != to_assess.level
    if score_delta > 0:
        summary = (
            f"Expanding visibility from {from_snap.scope} to {to_snap.scope} surfaced "
            f"{len(newly_vis_txs)} newly visible transaction(s) and {len(newly_vis_accounts)} account(s), "
            f"raising risk from {from_assess.score:.1f} ({from_assess.level.upper()}) to "
            f"{to_assess.score:.1f} ({to_assess.level.upper()}) (+{score_delta:.1f} pts)."
        )
    elif score_delta < 0:
        summary = (
            f"Expanding visibility from {from_snap.scope} to {to_snap.scope} surfaced "
            f"{len(newly_vis_txs)} newly visible transaction(s), reducing risk from "
            f"{from_assess.score:.1f} to {to_assess.score:.1f} ({score_delta:.1f} pts)."
        )
    else:
        summary = (
            f"Expanding visibility from {from_snap.scope} to {to_snap.scope} surfaced "
            f"{len(newly_vis_txs)} additional system transaction(s) with no score change for {account_id} "
            f"({from_assess.score:.1f} {from_assess.level.upper()})."
        )

    return RevealResponse(
        scenario_id=scenario_id,
        account_id=account_id,
        at=at,
        from_scope=from_snap.scope,
        to_scope=to_snap.scope,
        from_banks=sorted(from_snap.scope_banks),
        to_banks=sorted(to_snap.scope_banks),
        from_assessment=from_assess,
        to_assessment=to_assess,
        score_delta=score_delta,
        raw_delta=raw_delta,
        merchant_offset_delta=merch_offset_delta,
        clipping_adjustment=clip_adj,
        reconciliation_error=recon_err,
        alert_level_changed=lvl_changed,
        from_level=from_assess.level,
        to_level=to_assess.level,
        family_deltas=family_deltas,
        newly_visible_tx_count=len(newly_vis_txs),
        newly_visible_account_count=len(newly_vis_accounts),
        newly_visible_tx_ids=newly_vis_txs[:50],
        newly_visible_account_ids=newly_vis_accounts[:50],
        newly_visible_edges=newly_vis_edges,
        summary=summary,
    )


# ── Novelty B: Early Detection Timeline ──────────────────────────────────────
def _sample_cutoffs(start_iso: str, end_iso: str, interval_hours: float) -> list[str]:
    start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    step = timedelta(hours=interval_hours)
    cutoffs: list[str] = []
    curr = start_dt + step
    while curr < end_dt:
        cutoffs.append(curr.strftime("%Y-%m-%dT%H:%M:%SZ"))
        curr += step
    cutoffs.append(end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return cutoffs


def compute_account_detection_timeline(
    store: DataStore,
    meta: ScenarioMeta,
    account_id: str,
    interval_hours: float = 6.0,
    horizon_end: Optional[str] = None,
) -> DetectionTimelineResponse:
    """Compute first qualifying sampled alert for home vs shared through the observation cutoff."""
    t0 = time.perf_counter()
    accounts = store.get_accounts(meta.scenario_id)
    if account_id not in accounts:
        raise ValueError(f"Unknown account '{account_id}'.")
    txs = store.get_transactions(meta.scenario_id)
    home_bank = accounts[account_id].bank_id
    horizon_end = horizon_end or meta.end_time
    cutoffs = _sample_cutoffs(meta.start_time, horizon_end, interval_hours)

    points: list[DetectionTimelinePoint] = []
    home_first: Optional[str] = None
    shared_first: Optional[str] = None
    home_ev: list[str] = []
    shared_ev: list[str] = []

    for c_iso in cutoffs:
        h_snap = build_snapshot_graph(meta.scenario_id, accounts, txs, c_iso, scope=home_bank)
        h_feats = extract_features(h_snap)
        h_assess = score_snapshot(h_snap, h_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, threshold_monitor=OPERATIONAL_MONITOR_THRESHOLD)
        ha = h_assess.get(account_id)

        s_snap = build_snapshot_graph(meta.scenario_id, accounts, txs, c_iso, scope="shared")
        s_feats = extract_features(s_snap)
        s_assess = score_snapshot(s_snap, s_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, threshold_monitor=OPERATIONAL_MONITOR_THRESHOLD)
        sa = s_assess.get(account_id)

        h_score = ha.score if ha else 0.0
        h_level = ha.level if ha else "low"
        h_alert = bool(ha.is_high_alert) if ha else False

        s_score = sa.score if sa else 0.0
        s_level = sa.level if sa else "low"
        s_alert = bool(sa.is_high_alert) if sa else False

        if h_alert and home_first is None:
            home_first = c_iso
            home_ev = list(ha.evidence_tx_ids[:10]) if ha else []
        if s_alert and shared_first is None:
            shared_first = c_iso
            shared_ev = list(sa.evidence_tx_ids[:10]) if sa else []

        points.append(
            DetectionTimelinePoint(
                at=c_iso,
                label_ist=_ist_label(c_iso),
                home_score=h_score,
                home_level=h_level,  # type: ignore[arg-type]
                home_is_alert=h_alert,
                shared_score=s_score,
                shared_level=s_level,  # type: ignore[arg-type]
                shared_is_alert=s_alert,
            )
        )

    lead_min: Optional[float] = None
    if home_first and shared_first:
        status = "both_detected"
        lead_min = round((parse_iso_utc(home_first) - parse_iso_utc(shared_first)) / 60.0, 1)
    elif shared_first and not home_first:
        status = "shared_only"
    elif home_first and not shared_first:
        status = "local_only"
    else:
        status = "neither_detected"

    return DetectionTimelineResponse(
        scenario_id=meta.scenario_id,
        account_id=account_id,
        home_bank=home_bank,
        horizon_end=horizon_end,
        sampling_interval_hours=interval_hours,
        policy_version=POLICY_VERSION,
        operational_threshold=OPERATIONAL_HIGH_THRESHOLD,
        home_first_alert_at=home_first,
        shared_first_alert_at=shared_first,
        lead_time_minutes=lead_min,
        status=status,  # type: ignore[arg-type]
        home_first_evidence_tx_ids=home_ev,
        shared_first_evidence_tx_ids=shared_ev,
        points=points,
        compute_ms=round((time.perf_counter() - t0) * 1000.0, 2),
    )


def compute_cohort_detection_summary(
    store: DataStore,
    dataset_id: str,
    interval_hours: float = 12.0,
) -> DetectionAggregateSummary:
    """Batch chronological detection-time benchmark across planted mules in one dataset."""
    t0 = time.perf_counter()
    meta = store.get_scenario(dataset_id)
    if not meta:
        raise ValueError(f"Unknown dataset '{dataset_id}'.")
    accounts = store.get_accounts(dataset_id)
    txs = store.get_transactions(dataset_id)
    gt = store.get_ground_truth_for_eval_only(dataset_id)
    planted = sorted(aid for aid, g in gt.items() if g.is_planted_mule)
    cutoffs = _sample_cutoffs(meta.start_time, meta.end_time, interval_hours)

    home_first: dict[str, Optional[str]] = {aid: None for aid in planted}
    shared_first: dict[str, Optional[str]] = {aid: None for aid in planted}

    for c_iso in cutoffs:
        # Shared scope pass
        s_snap = build_snapshot_graph(dataset_id, accounts, txs, c_iso, scope="shared")
        s_feats = extract_features(s_snap)
        s_assess = score_snapshot(s_snap, s_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, threshold_monitor=OPERATIONAL_MONITOR_THRESHOLD)
        for aid in planted:
            if shared_first[aid] is None and aid in s_assess and s_assess[aid].is_high_alert:
                shared_first[aid] = c_iso

        # Home-bank passes
        for bid in BANK_IDS:
            b_snap = build_snapshot_graph(dataset_id, accounts, txs, c_iso, scope=bid)
            b_feats = extract_features(b_snap)
            b_assess = score_snapshot(b_snap, b_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, threshold_monitor=OPERATIONAL_MONITOR_THRESHOLD)
            for aid in planted:
                if accounts[aid].bank_id == bid and home_first[aid] is None and aid in b_assess and b_assess[aid].is_high_alert:
                    home_first[aid] = c_iso

    both = shared_only = local_only = neither = neg_or_zero = 0
    leads: list[float] = []
    home_delays: list[float] = []
    shared_delays: list[float] = []
    samples: list[dict[str, str | float | None]] = []

    for aid in planted:
        hf = home_first[aid]
        sf = shared_first[aid]
        act_iso = gt[aid].activation_time
        act_sec = parse_iso_utc(act_iso) if act_iso else parse_iso_utc(meta.start_time)

        if hf:
            home_delays.append(max(0.0, (parse_iso_utc(hf) - act_sec) / 60.0))
        if sf:
            shared_delays.append(max(0.0, (parse_iso_utc(sf) - act_sec) / 60.0))

        lead: Optional[float] = None
        if hf and sf:
            both += 1
            lead = round((parse_iso_utc(hf) - parse_iso_utc(sf)) / 60.0, 1)
            leads.append(lead)
            if lead <= 0:
                neg_or_zero += 1
        elif sf and not hf:
            shared_only += 1
        elif hf and not sf:
            local_only += 1
        else:
            neither += 1

        if len(samples) < 10:
            samples.append({
                "account_id": aid,
                "pattern_id": gt[aid].pattern_id,
                "home_first_alert_at": hf,
                "shared_first_alert_at": sf,
                "lead_time_minutes": lead,
                "outcome": (
                    "both_detected" if (hf and sf)
                    else "shared_only" if sf
                    else "local_only" if hf
                    else "neither_detected"
                ),
            })

    leads_sorted = sorted(leads)
    p90_lead = None
    if leads_sorted:
        idx = min(len(leads_sorted) - 1, int(0.9 * len(leads_sorted)))
        p90_lead = round(leads_sorted[idx], 1)

    return DetectionAggregateSummary(
        dataset_id=dataset_id,
        seed=meta.seed,
        sampling_interval_hours=interval_hours,
        policy_version=POLICY_VERSION,
        operational_threshold=OPERATIONAL_HIGH_THRESHOLD,
        total_planted_mules=len(planted),
        both_detected=both,
        shared_only=shared_only,
        local_only=local_only,
        neither_detected=neither,
        median_lead_time_minutes=round(float(median(leads_sorted)), 1) if leads_sorted else None,
        p90_lead_time_minutes=p90_lead,
        median_home_delay_minutes=round(float(median(home_delays)), 1) if home_delays else None,
        median_shared_delay_minutes=round(float(median(shared_delays)), 1) if shared_delays else None,
        min_lead_time_minutes=round(min(leads_sorted), 1) if leads_sorted else None,
        negative_or_zero_lead_count=neg_or_zero,
        sample_cases=samples,
        compute_ms=round((time.perf_counter() - t0) * 1000.0, 2),
    )


# ── Novelty C: Blind Merchant Challenge Lab ──────────────────────────────────
def _build_blind_pairs(store: DataStore) -> list[tuple[str, str, str, str]]:
    """Deterministically build 4 volume-matched pairs from `challenge_blind`."""
    meta = store.get_scenario("challenge_blind")
    if not meta:
        return []
    gt = store.get_ground_truth_for_eval_only("challenge_blind")
    accounts = store.get_accounts("challenge_blind")
    txs = store.get_transactions("challenge_blind")
    snap = build_snapshot_graph("challenge_blind", accounts, txs, meta.end_time, scope="shared")

    def vol(aid: str) -> int:
        return sum(r.tx.amount_paise for r in snap.in_txs.get(aid, [])) + sum(r.tx.amount_paise for r in snap.out_txs.get(aid, []))

    by_pat: dict[str, list[str]] = {}
    for aid, g in sorted(gt.items()):
        by_pat.setdefault(g.pattern_id, []).append(aid)

    pairs: list[tuple[str, str, str, str]] = []
    # Pair 1: Rapid-settlement flash merchant vs merchant-fronted mule loop
    p_leg1 = sorted(by_pat.get("hard_legit_rapid_settle", []), key=vol, reverse=True)
    p_mul1 = sorted(by_pat.get("blind_merchant_mule_1", []), key=vol, reverse=True)
    if p_leg1 and p_mul1:
        pairs.append(("PAIR-01", "Flash-Sale Rapid Payout vs. Merchant-Fronted Loop", p_mul1[0], p_leg1[0]))

    # Pair 2: Concentrated B2B wholesale vs planted cross-bank chain hub
    p_leg2 = sorted(by_pat.get("hard_legit_wholesale", []), key=vol, reverse=True)
    p_mul2 = sorted(by_pat.get("blind_chain_1", []), key=vol, reverse=True)
    if p_leg2 and p_mul2:
        pairs.append(("PAIR-02", "Concentrated B2B Wholesale vs. Cross-Bank Relay", p_leg2[0], p_mul2[0]))

    # Pair 3: New sparse launch merchant vs merchant-fronted mule #2
    p_leg3 = sorted(by_pat.get("hard_legit_new_sparse", []), key=vol, reverse=True)
    p_mul3 = sorted(by_pat.get("blind_merchant_mule_2", []), key=vol, reverse=True)
    if p_leg3 and p_mul3:
        pairs.append(("PAIR-03", "New Launch Merchant vs. Rapid Split-Exit Account", p_mul3[0], p_leg3[0]))

    # Pair 4: Established retail merchant vs aged compromised mule chain node
    p_leg4 = sorted(by_pat.get("legit_regular", []), key=vol, reverse=True)
    p_mul4 = sorted(by_pat.get("blind_chain_2", []), key=vol, reverse=True)
    if p_leg4 and p_mul4:
        pairs.append(("PAIR-04", "Established Retail Store vs. Aged Mule Relay", p_leg4[0], p_mul4[0]))

    return pairs


def list_challenge_pairs(store: DataStore, session_id: str) -> list[ChallengePairSummary]:
    meta = store.get_scenario("challenge_blind")
    if not meta:
        return []
    accounts = store.get_accounts("challenge_blind")
    txs = store.get_transactions("challenge_blind")
    snap = build_snapshot_graph("challenge_blind", accounts, txs, meta.end_time, scope="shared")
    choices = store.get_challenge_choices(session_id)

    out: list[ChallengePairSummary] = []
    for pair_id, title, left_id, right_id in _build_blind_pairs(store):
        l_in = snap.in_txs.get(left_id, [])
        l_out = snap.out_txs.get(left_id, [])
        r_in = snap.in_txs.get(right_id, [])
        r_out = snap.out_txs.get(right_id, [])
        ch = choices.get(pair_id)
        out.append(
            ChallengePairSummary(
                pair_id=pair_id,
                title=title,
                scenario_id="challenge_blind",
                left_account_id=left_id,
                right_account_id=right_id,
                left_volume_paise=sum(x.tx.amount_paise for x in l_in + l_out),
                right_volume_paise=sum(x.tx.amount_paise for x in r_in + r_out),
                left_tx_count=len(l_in) + len(l_out),
                right_tx_count=len(r_in) + len(r_out),
                user_choice=ch,
                revealed=(ch is not None),
            )
        )
    return out


def get_challenge_pair_detail(store: DataStore, pair_id: str) -> ChallengePairDetail:
    meta = store.get_scenario("challenge_blind")
    if not meta:
        raise ValueError("Challenge scenario not found.")
    pair = next((p for p in _build_blind_pairs(store) if p[0] == pair_id), None)
    if not pair:
        raise ValueError(f"Unknown challenge pair '{pair_id}'.")
    _, title, left_id, right_id = pair
    accounts = store.get_accounts("challenge_blind")
    txs = store.get_transactions("challenge_blind")
    snap = build_snapshot_graph("challenge_blind", accounts, txs, meta.end_time, scope="shared")
    feats = extract_features(snap)
    a_enabled = score_snapshot(snap, feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD)
    a_disabled = score_snapshot(snap, feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, disabled_families=frozenset({"merchant_context"}))

    def to_blind_view(aid: str) -> ChallengeAccountBlindView:
        ae = a_enabled[aid]
        ad = a_disabled[aid]
        rel = sorted(snap.in_txs.get(aid, []) + snap.out_txs.get(aid, []), key=lambda r: (-r.ts_sec, r.tx.transaction_id))
        return ChallengeAccountBlindView(
            account_id=aid,
            bank_id=ae.bank_id,
            opened_at=ae.opened_at,
            score=ae.score,
            level=ae.level,
            raw_score=ae.raw_score,
            merchant_reduction=ae.merchant_reduction,
            score_without_merchant_context=ad.score,
            in_count=ae.in_count,
            out_count=ae.out_count,
            in_amount_paise=ae.in_amount_paise,
            out_amount_paise=ae.out_amount_paise,
            unique_senders=ae.unique_senders,
            unique_receivers=ae.unique_receivers,
            pass_through_ratio=ae.pass_through_ratio,
            median_dwell_minutes=ae.median_dwell_minutes,
            cross_bank_tx_count=ae.cross_bank_tx_count,
            signals=ae.signals,
            recent_transactions=[r.tx for r in rel[:18]],
        )

    l_peers = {r.tx.sender_id if r.tx.receiver_id == left_id else r.tx.receiver_id for r in snap.in_txs.get(left_id, []) + snap.out_txs.get(left_id, [])}
    r_peers = {r.tx.sender_id if r.tx.receiver_id == right_id else r.tx.receiver_id for r in snap.in_txs.get(right_id, []) + snap.out_txs.get(right_id, [])}

    return ChallengePairDetail(
        pair_id=pair_id,
        title=title,
        scenario_id="challenge_blind",
        at=meta.end_time,
        scope="shared",
        left=to_blind_view(left_id),
        right=to_blind_view(right_id),
        shared_counterparties=sorted(l_peers & r_peers),
    )


def reveal_challenge_pair(
    store: DataStore,
    pair_id: str,
    chosen_account_id: str,
    session_id: str,
) -> ChallengeRevealResult:
    pair = next((p for p in _build_blind_pairs(store) if p[0] == pair_id), None)
    if not pair:
        raise ValueError(f"Unknown challenge pair '{pair_id}'.")
    _, _title, left_id, right_id = pair
    if chosen_account_id not in (left_id, right_id):
        raise ValueError(f"Chosen account must be either '{left_id}' or '{right_id}'.")

    store.save_challenge_choice(session_id, pair_id, chosen_account_id)
    gt = store.get_ground_truth_for_eval_only("challenge_blind")
    accounts = store.get_accounts("challenge_blind")
    meta = store.get_scenario("challenge_blind")
    assert meta is not None
    txs = store.get_transactions("challenge_blind")
    snap = build_snapshot_graph("challenge_blind", accounts, txs, meta.end_time, scope="shared")
    feats = extract_features(snap)
    scores = score_snapshot(snap, feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD)

    lg, rg = gt[left_id], gt[right_id]
    la, ra = accounts[left_id], accounts[right_id]
    chosen_is_mule = lg.is_planted_mule if chosen_account_id == left_id else rg.is_planted_mule
    model_top = left_id if scores[left_id].score >= scores[right_id].score else right_id
    model_agreed = (lg.is_planted_mule if model_top == left_id else rg.is_planted_mule)

    explanation = (
        f"Planted mule: {left_id if lg.is_planted_mule else right_id} "
        f"({lg.pattern_id if lg.is_planted_mule else rg.pattern_id}). "
        f"Legitimate hub: {right_id if lg.is_planted_mule else left_id} "
        f"({rg.pattern_id if lg.is_planted_mule else lg.pattern_id}). "
        f"MuleTrace scored {left_id}={scores[left_id].score:.1f} vs {right_id}={scores[right_id].score:.1f}."
    )

    return ChallengeRevealResult(
        pair_id=pair_id,
        chosen_account_id=chosen_account_id,
        left_is_planted_mule=lg.is_planted_mule,
        right_is_planted_mule=rg.is_planted_mule,
        left_pattern_id=lg.pattern_id,
        right_pattern_id=rg.pattern_id,
        left_account_type=la.account_type,
        right_account_type=ra.account_type,
        left_display_name=la.display_name,
        right_display_name=ra.display_name,
        correct_choice=chosen_is_mule,
        model_agreed_with_truth=model_agreed,
        explanation=explanation,
    )


# ── Novelty D: Minimal Collaborative Evidence Packet ─────────────────────────
def build_evidence_packet(
    req: EvidencePacketRequest,
    account_id: str,
    cutoff_at: str,
    source_snap: SnapshotGraph,
    source_assess: RiskAssessment,
    recipient_bank: str,
    is_collab_derived: bool,
    expanded_path_tx_ids: Optional[list[dict[str, str | int]]] = None,
) -> EvidencePacketResponse:
    """Create a field-allowlisted data-minimization packet strictly from source_scope."""
    source_tx_map = {r.tx.transaction_id: r.tx for r in source_snap.visible_txs}

    disclosed_refs: list[dict[str, str | int]] = []
    omitted_fields: list[str] = ["display_name", "analyst_notes", "unrelated_counterparties", "unrelated_transactions"]
    if not req.include_amounts:
        omitted_fields.append("exact_amounts")
    if not req.include_timestamps:
        omitted_fields.append("timestamps")
    if not req.include_review_status:
        omitted_fields.append("review_status")
    if not req.include_expanded_paths:
        omitted_fields.append("expanded_paths")

    total_ev = len(source_assess.evidence_tx_ids)
    for tid in source_assess.evidence_tx_ids[:12]:
        tx = source_tx_map.get(tid)
        if not tx:
            continue
        item: dict[str, str | int] = {
            "tx_ref": tid,
            "sender_token": _account_token(req.scenario, tx.sender_id),
            "receiver_token": _account_token(req.scenario, tx.receiver_id),
            "sender_bank": tx.sender_bank,
            "receiver_bank": tx.receiver_bank,
        }
        if req.include_timestamps:
            item["timestamp_utc"] = tx.timestamp
        if req.include_amounts:
            item["amount_paise"] = tx.amount_paise
        disclosed_refs.append(item)

    sig_points = {s.signal_family: round(s.points, 2) for s in source_assess.signals}
    completeness = round((len(disclosed_refs) / total_ev) * 100.0, 1) if total_ev > 0 else 100.0

    # Recipient-side check: how many disclosed tx refs touch the recipient bank?
    rec_resolvable = sum(
        1 for item in disclosed_refs
        if item["sender_bank"] == recipient_bank or item["receiver_bank"] == recipient_bank
    )

    body_for_digest = {
        "schema_version": "1.0",
        "scenario_id": req.scenario,
        "cutoff_at_utc": cutoff_at,
        "source_scope": source_snap.scope,
        "recipient_bank": recipient_bank,
        "account_token": _account_token(req.scenario, account_id),
        "risk_score": source_assess.score,
        "risk_level": source_assess.level,
        "reason_codes": sorted(source_assess.reason_codes),
        "signal_points": dict(sorted(sig_points.items())),
        "disclosed_tx_refs": disclosed_refs,
        "expanded_path_refs": expanded_path_tx_ids if req.include_expanded_paths else None,
        "review_status": source_assess.review_status if req.include_review_status else None,
        "collaboration_derived": is_collab_derived,
    }
    canon_json = json.dumps(body_for_digest, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canon_json.encode("utf-8")).hexdigest()
    pkt_id = f"PKT-{digest[:10].upper()}"

    packet = EvidencePacket(
        packet_id=pkt_id,
        scenario_id=req.scenario,
        issued_at_utc=cutoff_at,
        cutoff_at_utc=cutoff_at,
        source_scope=source_snap.scope,
        recipient_bank=recipient_bank,
        account_token=body_for_digest["account_token"],
        risk_score=source_assess.score,
        risk_level=source_assess.level,
        reason_codes=body_for_digest["reason_codes"],
        signal_points=body_for_digest["signal_points"],
        disclosed_tx_refs=disclosed_refs,
        expanded_path_refs=body_for_digest["expanded_path_refs"],
        review_status=body_for_digest["review_status"],
        collaboration_derived=is_collab_derived,
        completeness_pct=completeness,
        omitted_fields=omitted_fields,
        integrity_sha256=digest,
    )

    rec_summary = (
        f"Recipient ({recipient_bank}) receives pseudonymous token {packet.account_token} "
        f"scored {packet.risk_score:.1f} ({packet.risk_level.upper()}) with {len(disclosed_refs)} "
        f"transaction ref(s) ({rec_resolvable} directly touching {recipient_bank}). "
        f"Names, analyst notes, and unselected fields were stripped prior to export."
    )
    return EvidencePacketResponse(
        packet=packet,
        recipient_summary=rec_summary,
        recipient_can_resolve_refs=rec_resolvable,
        total_evidence_refs=total_ev,
    )
