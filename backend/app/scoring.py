from __future__ import annotations

from typing import Optional

from .features import AccountFeatures
from .graph import SnapshotGraph
from .policy import (
    MAX_CONCENTRATION,
    MAX_CROSS_BANK,
    MAX_MERCHANT_REDUCTION,
    MAX_NETWORK,
    MAX_PASS_THROUGH,
    MAX_VELOCITY,
    MIN_FAMILY_STRENGTH_FOR_GATE,
    OPERATIONAL_HIGH_THRESHOLD,
    OPERATIONAL_MONITOR_THRESHOLD,
    classify_risk,
)
from .schemas import RiskAssessment, ReviewStatus, SignalContribution
from .simulator import BANK_MAP


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _clamp100(x: float) -> float:
    return max(0.0, min(100.0, x))


def is_settlement_batched(f: AccountFeatures) -> bool:
    """Observable pattern of regular scheduled retail settlement batches."""
    return (
        f.unique_senders >= 8
        and f.avg_in_paise <= 650000
        and f.out_to_in_count_ratio <= 0.35
        and f.out_to_active_days_ratio <= 1.35
        and (f.median_dwell_minutes is None or f.median_dwell_minutes >= 120.0)
        and not f.in_cycle
    )


def score_account(
    f: AccountFeatures,
    snap: SnapshotGraph,
    notes: Optional[dict[str, tuple[ReviewStatus, str, str]]] = None,
    anomaly_score: Optional[float] = None,
    threshold_high: float = OPERATIONAL_HIGH_THRESHOLD,
    threshold_monitor: float = OPERATIONAL_MONITOR_THRESHOLD,
    disabled_families: Optional[frozenset[str]] = None,
) -> RiskAssessment:
    off = disabled_families or frozenset()
    acc = snap.all_accounts[f.account_id]
    bank = BANK_MAP[acc.bank_id]
    signals: list[SignalContribution] = []
    batched_retail = is_settlement_batched(f)

    # 1. Pass-through behavior (max 30 pts)
    pt_strength = 0.0
    if "pass_through" not in off and f.in_count > 0 and f.out_count > 0 and f.out_amount_paise >= 1000000:
        ratio_score = _clamp01((f.pass_through_ratio - 0.35) / 0.55)
        dwell_score = 0.0
        if f.median_dwell_minutes is not None:
            if f.median_dwell_minutes <= 60:
                dwell_score = 1.0
            elif f.median_dwell_minutes <= 180:
                dwell_score = 0.85
            elif f.median_dwell_minutes <= 360:
                dwell_score = 0.55
            elif f.median_dwell_minutes <= 1440:
                dwell_score = 0.25
        repeat_bonus = _clamp01(f.rapid_relay_count / 3.0)
        pt_strength = _clamp01(0.42 * ratio_score + 0.38 * dwell_score + 0.20 * repeat_bonus)
        if batched_retail:
            pt_strength *= 0.35
        elif f.in_count == 1 and f.out_count == 1 and (f.median_dwell_minutes or 9999) > 90:
            pt_strength *= 0.45

    if pt_strength >= 0.08:
        pts = round(MAX_PASS_THROUGH * pt_strength, 2)
        reason_code = "RAPID_PASS_THROUGH" if (f.median_dwell_minutes or 9999) <= 240 else "PASS_THROUGH_RATIO"
        dwell_txt = f"{f.median_dwell_minutes:.0f} min" if f.median_dwell_minutes is not None else "n/a"
        signals.append(
            SignalContribution(
                signal_family="pass_through",
                reason_code=reason_code,
                label="Rapid pass-through behavior",
                description=(
                    f"{f.pass_through_ratio * 100:.0f}% of eligible inbound value moved onward "
                    f"(median dwell {dwell_txt}, {f.rapid_relay_count} rapid relay episode(s))."
                ),
                strength=round(pt_strength, 3),
                max_points=MAX_PASS_THROUGH,
                points=pts,
                evidence_tx_ids=f.pass_through_tx_ids[:10],
                evidence_account_ids=sorted(f.pass_through_peers)[:10],
            )
        )

    # 2. Network structure (max 25 pts)
    net_strength = 0.0
    net_txs: list[str] = []
    net_peers: set[str] = set()
    net_parts: list[str] = []
    net_code = "NETWORK_CHAIN"
    if "network_structure" not in off:
        total_chain_span = f.chain_depth_forward + f.chain_depth_backward
        if f.in_cycle:
            net_strength = max(net_strength, 0.92 if f.cycle_len <= 4 else 0.75)
            net_code = "CLOSED_TRANSFER_LOOP"
            net_parts.append(f"Part of a {f.cycle_len}-account time-ordered loop across {len(f.cycle_banks)} bank(s)")
            net_txs.extend(f.cycle_tx_ids)
            net_peers.update(f.cycle_peers)

        has_relay_behavior = (
            (f.rapid_relay_count >= 1)
            or (f.pass_through_ratio >= 0.65 and f.out_count >= 2)
            or (f.shared_suspicious_peers >= 1 and f.age_days <= 160)
        )
        if total_chain_span >= 2 and not batched_retail and has_relay_behavior:
            chain_str = _clamp01((total_chain_span - 1) / 3.0)
            if f.shared_suspicious_peers >= 1:
                chain_str = _clamp01(chain_str + 0.18)
            if chain_str > net_strength:
                net_strength = chain_str
                net_code = "MULTI_HOP_CHAIN"
            net_parts.append(f"Chronological chain span of {total_chain_span} hop(s) (fwd {f.chain_depth_forward}, bwd {f.chain_depth_backward})")
            net_txs.extend(f.chain_tx_ids)
            net_peers.update(f.chain_peers)
        elif f.shared_suspicious_peers >= 1 and not batched_retail and f.total_volume_paise >= 1500000 and (f.age_days <= 160 or f.shared_suspicious_peers >= 2):
            sp_str = _clamp01(0.42 + 0.20 * (f.shared_suspicious_peers - 1))
            if sp_str > net_strength:
                net_strength = sp_str
                net_code = "LINKED_SUSPICIOUS_CLUSTER"
            net_parts.append(f"Directly linked to {f.shared_suspicious_peers} high-relay peer account(s)")

    if net_strength >= 0.08:
        pts = round(MAX_NETWORK * net_strength, 2)
        signals.append(
            SignalContribution(
                signal_family="network_structure",
                reason_code=net_code,
                label="Suspicious network topology",
                description="; ".join(net_parts) + ".",
                strength=round(net_strength, 3),
                max_points=MAX_NETWORK,
                points=pts,
                evidence_tx_ids=list(dict.fromkeys(net_txs))[:10],
                evidence_account_ids=sorted(net_peers)[:10],
            )
        )

    # 3. Concentration / counterparties (max 20 pts)
    conc_strength = 0.0
    conc_parts: list[str] = []
    conc_code = "CONCENTRATED_FLOW"
    if "concentration" not in off:
        if not batched_retail and f.out_count >= 2 and f.in_count >= 2:
            if f.max_in_burst_6h >= 3 and f.out_count >= 2:
                fan_str = _clamp01(0.35 + 0.12 * (f.max_in_burst_6h - 3) + 0.10 * min(f.unique_receivers, 4))
                conc_strength = max(conc_strength, fan_str)
                conc_code = "RAPID_FAN_IN_OUT"
                conc_parts.append(f"Rapid fan-in ({f.max_in_burst_6h} in 6h) dispersing to {f.unique_receivers} receiver(s)")
            if f.unique_senders <= 3 and f.unique_receivers <= 3 and f.out_amount_paise >= 2500000:
                funnel_str = _clamp01(0.45 * f.top_receiver_share + 0.30 * f.top_sender_share)
                if funnel_str > conc_strength:
                    conc_strength = funnel_str
                    conc_code = "NARROW_FUNNEL_CONCENTRATION"
                conc_parts.append(
                    f"Narrow funnel ({f.unique_senders} sender(s) -> {f.unique_receivers} receiver(s), "
                    f"top outbound share {f.top_receiver_share * 100:.0f}%)"
                )
            if f.shared_suspicious_peers >= 1 and f.avg_out_paise >= 1000000:
                conc_strength = _clamp01(max(conc_strength, 0.25 + 0.22 * f.shared_suspicious_peers))
                if not conc_parts:
                    conc_code = "SHARED_LAYER_PEERS"
                conc_parts.append(f"Shares high-value layering links with {f.shared_suspicious_peers} relay peer(s)")
        elif f.max_in_burst_6h >= 8 and batched_retail:
            conc_strength = 0.20
            conc_code = "VOLUME_CONCENTRATION_BURST"
            conc_parts.append(f"Inbound burst of {f.max_in_burst_6h} transfers in 6h to single settlement receiver")

    if conc_strength >= 0.08:
        pts = round(MAX_CONCENTRATION * conc_strength, 2)
        signals.append(
            SignalContribution(
                signal_family="concentration",
                reason_code=conc_code,
                label="Counterparty concentration / fan motif",
                description="; ".join(conc_parts) + ".",
                strength=round(conc_strength, 3),
                max_points=MAX_CONCENTRATION,
                points=pts,
                evidence_tx_ids=f.fan_tx_ids[:10],
                evidence_account_ids=sorted(f.fan_peers)[:10],
            )
        )

    # 4. Velocity / change (max 15 pts)
    vel_strength = 0.0
    vel_parts: list[str] = []
    vel_code = "VELOCITY_SPIKE"
    if "velocity" not in off and f.total_tx_count >= 3:
        if f.age_days <= 90 and f.out_amount_paise >= 2000000:
            vel_strength = max(vel_strength, _clamp01(0.55 + (90.0 - f.age_days) / 180.0))
            vel_code = "NEW_ACCOUNT_HIGH_VELOCITY"
            vel_parts.append(f"Recently opened ({f.age_days:.0f}d) moving ₹{f.out_amount_paise / 100:,.0f}")
        if f.burst_ratio >= 2.2 and f.total_volume_paise >= 2500000:
            b_str = _clamp01((f.burst_ratio - 1.5) / 3.0)
            if batched_retail:
                b_str *= 0.50
            if b_str > vel_strength:
                vel_strength = b_str
            vel_parts.append(f"6h activity spike at {f.burst_ratio:.1f}x baseline ({f.max_total_burst_6h} tx)")
        if f.avg_out_paise >= 1800000 and f.rapid_relay_count >= 1 and not batched_retail:
            vel_strength = _clamp01(max(vel_strength, 0.45))
            vel_parts.append(f"Elevated outbound ticket avg (₹{f.avg_out_paise / 100:,.0f})")

    if vel_strength >= 0.08:
        pts = round(MAX_VELOCITY * vel_strength, 2)
        signals.append(
            SignalContribution(
                signal_family="velocity",
                reason_code=vel_code,
                label="Velocity / behavioral spike",
                description="; ".join(vel_parts) + ".",
                strength=round(vel_strength, 3),
                max_points=MAX_VELOCITY,
                points=pts,
                evidence_tx_ids=f.velocity_tx_ids[:10],
                evidence_account_ids=[],
            )
        )

    # 5. Cross-bank context (max 10 pts)
    cb_strength = 0.0
    cb_banks_ev = f.chain_banks | f.cycle_banks | f.suspicious_cross_bank_banks
    if "cross_bank" not in off and not batched_retail and (pt_strength >= 0.20 or net_strength >= 0.25):
        n_cb_banks = len(cb_banks_ev)
        if n_cb_banks >= 3:
            cb_strength = 1.0 if n_cb_banks >= 4 else 0.78
        elif n_cb_banks == 2 and (f.in_cycle or (f.chain_depth_forward + f.chain_depth_backward) >= 2):
            cb_strength = 0.48
        if snap.scope != "shared":
            cb_strength *= 0.45

    if cb_strength >= 0.08:
        pts = round(MAX_CROSS_BANK * cb_strength, 2)
        banks_list = sorted(cb_banks_ev)
        signals.append(
            SignalContribution(
                signal_family="cross_bank",
                reason_code="CROSS_BANK_RELAY",
                label="Cross-bank layering context",
                description=(
                    f"Suspicious transfer structure spans {len(banks_list)} bank(s) "
                    f"({', '.join(banks_list)}) under '{snap.scope}' visibility."
                ),
                strength=round(cb_strength, 3),
                max_points=MAX_CROSS_BANK,
                points=pts,
                evidence_tx_ids=list(dict.fromkeys(f.suspicious_cross_bank_tx_ids + f.chain_tx_ids))[:10],
                evidence_account_ids=sorted(f.suspicious_cross_bank_peers)[:10],
            )
        )

    raw_score = sum(s.points for s in signals)

    # Supported Merchant Context Reduction (up to -20 pts)
    # Earned strictly from observable retail history & settlement cadence — NEVER from account_type alone!
    merchant_reduction = 0.0
    if "merchant_context" not in off and not f.in_cycle and f.unique_senders >= 8 and f.avg_in_paise <= 650000:
        diversity_credit = _clamp01((f.unique_senders - 6) / 18.0) * 8.0
        tenure_credit = _clamp01(f.age_days / 365.0) * 5.0
        cadence_credit = 0.0
        if f.out_to_in_count_ratio <= 0.30 and f.out_to_active_days_ratio <= 1.35:
            cadence_credit = 5.0
            if f.evening_settlement_ratio >= 0.60:
                cadence_credit += 2.0
        if f.rapid_relay_count >= 2 and f.median_dwell_minutes is not None and f.median_dwell_minutes < 90:
            merchant_reduction = 0.0
        else:
            merchant_reduction = min(MAX_MERCHANT_REDUCTION, round(diversity_credit + tenure_credit + cadence_credit, 2))
            if merchant_reduction > 0 and raw_score > 0:
                signals.append(
                    SignalContribution(
                        signal_family="merchant_context",
                        reason_code="MERCHANT_CONTEXT_OFFSET",
                        label="Supported retail settlement context",
                        description=(
                            f"History offset: {f.unique_senders} unique payers, avg ticket ₹{f.avg_in_paise / 100:,.0f}, "
                            f"{f.age_days:.0f}d tenure, batched outbound cadence (out/in ratio {f.out_to_in_count_ratio:.2f})."
                        ),
                        strength=round(merchant_reduction / MAX_MERCHANT_REDUCTION, 3),
                        max_points=MAX_MERCHANT_REDUCTION,
                        points=-merchant_reduction,
                        evidence_tx_ids=[],
                        evidence_account_ids=[],
                    )
                )

    final_score = round(_clamp100(raw_score - merchant_reduction), 2)
    indep_families = sum(
        1 for s in signals
        if s.signal_family != "merchant_context" and s.strength >= MIN_FAMILY_STRENGTH_FOR_GATE
    )
    decision = classify_risk(
        final_score,
        indep_families,
        high_threshold=threshold_high,
        monitor_threshold=threshold_monitor,
        require_multi_family_gate=True,
    )

    ev_ids: list[str] = []
    for s in signals:
        if s.points > 0:
            for tid in s.evidence_tx_ids:
                if tid not in ev_ids:
                    ev_ids.append(tid)

    review_status: ReviewStatus = "open"
    review_note: Optional[str] = None
    if notes and f.account_id in notes:
        review_status, review_note, _ = notes[f.account_id]

    return RiskAssessment(
        account_id=f.account_id,
        display_name=acc.display_name,
        bank_id=acc.bank_id,
        bank_name=bank.display_name,
        account_type=acc.account_type,
        category=acc.category,
        opened_at=acc.opened_at,
        score=final_score,
        raw_score=round(raw_score, 2),
        merchant_reduction=round(merchant_reduction, 2),
        level=decision.level,
        is_high_alert=decision.is_high_alert,
        independent_families_triggered=indep_families,
        level_capped_single_family=decision.capped_single_family,
        reason_codes=[s.reason_code for s in signals if s.points > 0],
        signals=signals,
        evidence_tx_ids=ev_ids[:25],
        in_count=f.in_count,
        out_count=f.out_count,
        in_amount_paise=f.in_amount_paise,
        out_amount_paise=f.out_amount_paise,
        unique_senders=f.unique_senders,
        unique_receivers=f.unique_receivers,
        cross_bank_tx_count=f.cross_bank_tx_count,
        distinct_banks_touched=f.distinct_banks_touched,
        pass_through_ratio=round(f.pass_through_ratio, 3),
        median_dwell_minutes=round(f.median_dwell_minutes, 1) if f.median_dwell_minutes is not None else None,
        anomaly_score=round(anomaly_score, 3) if anomaly_score is not None else None,
        scope=snap.scope,
        at=snap.at,
        review_status=review_status,
        review_note=review_note,
    )


def score_snapshot(
    snap: SnapshotGraph,
    features: dict[str, AccountFeatures],
    notes: Optional[dict[str, tuple[ReviewStatus, str, str]]] = None,
    anomaly_scores: Optional[dict[str, float]] = None,
    threshold_high: float = OPERATIONAL_HIGH_THRESHOLD,
    threshold_monitor: float = OPERATIONAL_MONITOR_THRESHOLD,
    disabled_families: Optional[frozenset[str]] = None,
) -> dict[str, RiskAssessment]:
    off = disabled_families or frozenset()
    results: dict[str, RiskAssessment] = {}
    for aid in sorted(features.keys()):
        results[aid] = score_account(
            features[aid],
            snap,
            notes=notes,
            anomaly_score=anomaly_scores.get(aid) if anomaly_scores else None,
            threshold_high=threshold_high,
            threshold_monitor=threshold_monitor,
            disabled_families=off,
        )

    # Deterministic second-pass propagation for terminal cash-out exits receiving
    # structured payouts from flagged rapid-relay hubs (observable scores only).
    if "network_structure" not in off:
        high_relay_hubs = sorted(
            aid for aid, a in results.items()
            if a.score >= 55.0 and a.pass_through_ratio >= 0.55 and a.in_amount_paise >= 1500000
        )
        hub_set = set(high_relay_hubs)
        if hub_set:
            for aid in sorted(results.keys()):
                assess = results[aid]
                if aid in hub_set or assess.account_type == "settlement_hub":
                    continue
                feat = features[aid]
                if is_settlement_batched(feat) or feat.in_amount_paise < 1200000:
                    continue
                in_recs = snap.in_txs.get(aid, [])
                hub_in_recs = [r for r in in_recs if r.tx.sender_id in hub_set and r.tx.amount_paise >= 700000]
                if not hub_in_recs:
                    continue
                if not (len(hub_in_recs) >= 2 or feat.age_days <= 160):
                    continue

                hub_senders = sorted({r.tx.sender_id for r in hub_in_recs})
                hub_banks = {snap.all_accounts[aid].bank_id} | {r.tx.sender_bank for r in hub_in_recs}
                hub_tx_ids = [r.tx.transaction_id for r in hub_in_recs[:8]]
                add_pts = round(min(22.0, 10.0 + 4.5 * len(hub_in_recs) + (5.0 if feat.age_days <= 120 else 0.0)), 2)

                if "DOWNSTREAM_HUB_PAYOUT" not in assess.reason_codes and assess.score < 70.0:
                    assess.signals.append(
                        SignalContribution(
                            signal_family="network_structure",
                            reason_code="DOWNSTREAM_HUB_PAYOUT",
                            label="Downstream payout from flagged relay hub",
                            description=(
                                f"Received {len(hub_in_recs)} transfer(s) totaling "
                                f"₹{sum(r.tx.amount_paise for r in hub_in_recs) / 100:,.0f} from "
                                f"flagged relay hub(s) {', '.join(hub_senders[:3])}."
                            ),
                            strength=round(min(1.0, add_pts / MAX_NETWORK), 3),
                            max_points=MAX_NETWORK,
                            points=add_pts,
                            evidence_tx_ids=hub_tx_ids,
                            evidence_account_ids=hub_senders[:6],
                        )
                    )
                    assess.reason_codes.append("DOWNSTREAM_HUB_PAYOUT")
                    assess.raw_score = round(assess.raw_score + add_pts, 2)
                    for tid in hub_tx_ids:
                        if tid not in assess.evidence_tx_ids and len(assess.evidence_tx_ids) < 25:
                            assess.evidence_tx_ids.append(tid)

                if "cross_bank" not in off and len(hub_banks) >= 2 and "CROSS_BANK_RELAY" not in assess.reason_codes and assess.score < 70.0:
                    cb_add = 6.5 if len(hub_banks) >= 3 else 4.5
                    assess.signals.append(
                        SignalContribution(
                            signal_family="cross_bank",
                            reason_code="CROSS_BANK_RELAY",
                            label="Cross-bank layering context",
                            description=(
                                f"Payout link crosses {len(hub_banks)} bank(s) ({', '.join(sorted(hub_banks))}) "
                                f"under '{snap.scope}' visibility."
                            ),
                            strength=round(cb_add / MAX_CROSS_BANK, 3),
                            max_points=MAX_CROSS_BANK,
                            points=cb_add,
                            evidence_tx_ids=hub_tx_ids,
                            evidence_account_ids=hub_senders[:6],
                        )
                    )
                    assess.reason_codes.append("CROSS_BANK_RELAY")
                    assess.raw_score = round(assess.raw_score + cb_add, 2)

                if "velocity" not in off and feat.age_days <= 120 and "NEW_ACCOUNT_HIGH_VELOCITY" not in assess.reason_codes and "VELOCITY_SPIKE" not in assess.reason_codes:
                    v_pts = round(min(MAX_VELOCITY, 8.0 + (120.0 - feat.age_days) / 24.0), 2)
                    assess.signals.append(
                        SignalContribution(
                            signal_family="velocity",
                            reason_code="NEW_ACCOUNT_HIGH_VELOCITY",
                            label="New account receiving high-value payouts",
                            description=(
                                f"Account opened {feat.age_days:.0f}d ago receiving "
                                f"₹{feat.in_amount_paise / 100:,.0f} inbound across {len(hub_in_recs)} hub payout(s)."
                            ),
                            strength=round(v_pts / MAX_VELOCITY, 3),
                            max_points=MAX_VELOCITY,
                            points=v_pts,
                            evidence_tx_ids=hub_tx_ids,
                            evidence_account_ids=hub_senders[:4],
                        )
                    )
                    assess.reason_codes.append("NEW_ACCOUNT_HIGH_VELOCITY")
                    assess.raw_score = round(assess.raw_score + v_pts, 2)

                if "concentration" not in off and len(hub_in_recs) >= 2 and feat.unique_senders <= 3 and "NARROW_FUNNEL_CONCENTRATION" not in assess.reason_codes and "RAPID_FAN_IN_OUT" not in assess.reason_codes:
                    c_pts = round(min(MAX_CONCENTRATION, 11.0 + 2.0 * len(hub_in_recs)), 2)
                    assess.signals.append(
                        SignalContribution(
                            signal_family="concentration",
                            reason_code="NARROW_FUNNEL_CONCENTRATION",
                            label="Concentrated hub-to-exit inflow",
                            description=(
                                f"Concentrated inbound funnel: {feat.top_sender_share * 100:.0f}% of value from "
                                f"{feat.unique_senders} sender(s) tied to flagged relay activity."
                            ),
                            strength=round(c_pts / MAX_CONCENTRATION, 3),
                            max_points=MAX_CONCENTRATION,
                            points=c_pts,
                            evidence_tx_ids=hub_tx_ids,
                            evidence_account_ids=hub_senders[:4],
                        )
                    )
                    assess.reason_codes.append("NARROW_FUNNEL_CONCENTRATION")
                    assess.raw_score = round(assess.raw_score + c_pts, 2)

                new_score = round(_clamp100(assess.raw_score - assess.merchant_reduction), 2)
                if new_score > assess.score:
                    assess.score = new_score
                    indep_fam = len({
                        s.signal_family for s in assess.signals
                        if s.signal_family != "merchant_context" and s.strength >= MIN_FAMILY_STRENGTH_FOR_GATE
                    })
                    assess.independent_families_triggered = indep_fam
                    dec = classify_risk(
                        assess.score,
                        indep_fam,
                        high_threshold=threshold_high,
                        monitor_threshold=threshold_monitor,
                        require_multi_family_gate=True,
                    )
                    assess.level = dec.level
                    assess.is_high_alert = dec.is_high_alert
                    assess.level_capped_single_family = dec.capped_single_family

    return results


def attach_session_notes(
    assessments: dict[str, RiskAssessment],
    notes: dict[str, tuple[ReviewStatus, str, str]],
) -> dict[str, RiskAssessment]:
    """Return immutable copy-on-read assessments with session-scoped review notes attached."""
    out: dict[str, RiskAssessment] = {}
    for aid, assess in assessments.items():
        if aid in notes:
            st, nt, _ = notes[aid]
            out[aid] = assess.model_copy(update={"review_status": st, "review_note": nt})
        else:
            out[aid] = assess.model_copy(update={"review_status": "open", "review_note": None})
    return out
