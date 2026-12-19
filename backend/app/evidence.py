from __future__ import annotations

import csv
import io
from collections import deque
from typing import Optional

import networkx as nx

from .graph import SnapshotGraph, parse_iso_utc
from .schemas import CaseSummary, FlowStep, FlowTrace, ReviewStatus, RiskAssessment, RiskLevel, Transaction


def trace_money_flow(
    snap: SnapshotGraph,
    root_account_id: str,
    root_tx_id: Optional[str] = None,
    time_window_hours: int = 48,
    max_hops: int = 4,
    max_steps: int = 40,
    min_attribution_paise: int = 100,
    strict_root_ownership: bool = False,
) -> FlowTrace:
    """Deterministic globally time-ordered money-flow attribution ledger.

    Maintains integer attributable parcels `[arrived_ts_sec, hop, amount_paise]`
    per account. Every observed transaction with `root_ts < tx.ts <= root_ts + window`
    is processed in global `(timestamp, transaction_id)` order:
      - Debits sender's eligible arrived parcels FIFO (never spending funds arriving
        at the exact same timestamp or after the event -> strict_tx_id_order_no_zero_minute_relay).
      - Credits receiver with the EXACT same allocated integer amount.
      - Enforces exact conservation:
            sum(final_attributable_balances.values()) == root_amount_paise
        with `conservation_delta_paise == 0`.
      - Supports converging branches, loops, and repeated transfers between the same
        pair of accounts without skipping previously visited edges.
    """
    window_sec = time_window_hours * 3600

    root_tx: Optional[Transaction] = None
    sel_mode = "none"

    if root_tx_id:
        for rec in snap.visible_txs:
            if rec.tx.transaction_id == root_tx_id:
                root_tx = rec.tx
                break
        if root_tx is None:
            raise ValueError(f"Requested root transaction '{root_tx_id}' is not visible in scope '{snap.scope}' at '{snap.at}'.")
        if strict_root_ownership and root_account_id not in (root_tx.sender_id, root_tx.receiver_id):
            raise ValueError(f"Root transaction '{root_tx_id}' does not involve account '{root_account_id}'.")
        sel_mode = "explicit"
    else:
        in_recs = snap.in_txs.get(root_account_id, [])
        if in_recs:
            best_in = max(in_recs, key=lambda r: (r.tx.amount_paise, -r.ts_sec, r.tx.transaction_id))
            root_tx = best_in.tx
            sel_mode = "default_largest_inbound"
        else:
            out_recs = snap.out_txs.get(root_account_id, [])
            if out_recs:
                root_tx = out_recs[0].tx
                sel_mode = "default_first_outbound"

    if root_tx is None:
        return FlowTrace(
            root_transaction_id=root_tx_id,
            root_selection_mode="none",
            root_account_id=root_account_id,
            root_amount_paise=0,
            time_window_hours=time_window_hours,
            max_hops=max_hops,
            total_downstream_attributed_paise=0,
            total_immediate_downstream_paise=0,
            total_value_moved_across_hops_paise=0,
            final_attributable_balances={},
            conservation_delta_paise=0,
            truncated=False,
            banks_reached=[snap.all_accounts[root_account_id].bank_id] if root_account_id in snap.all_accounts else [],
            accounts_reached=[root_account_id],
            steps=[],
        )

    root_ts = parse_iso_utc(root_tx.timestamp)
    root_amt = root_tx.amount_paise
    end_window = root_ts + window_sec

    # Attributable parcel ledger per account: FIFO deque of [arrived_ts_sec, hop, amount_paise]
    parcels: dict[str, deque[list[int]]] = {
        root_tx.receiver_id: deque([[root_ts, 0, root_amt]])
    }
    banks_reached: set[str] = {root_tx.sender_bank, root_tx.receiver_bank}
    accounts_reached: set[str] = {root_tx.sender_id, root_tx.receiver_id}

    steps: list[FlowStep] = [
        FlowStep(
            hop=0,
            event_order=0,
            transaction_id=root_tx.transaction_id,
            sender_id=root_tx.sender_id,
            sender_bank=root_tx.sender_bank,
            receiver_id=root_tx.receiver_id,
            receiver_bank=root_tx.receiver_bank,
            timestamp=root_tx.timestamp,
            amount_paise=root_amt,
            estimated_attributed_paise=root_amt,
            sender_balance_after_paise=0,
            dwell_minutes=0.0,
            is_cross_bank=(root_tx.sender_bank != root_tx.receiver_bank),
            contributing_parcels=1,
        )
    ]

    immediate_downstream = 0
    total_moved_across_hops = 0
    truncated = False
    event_order = 1

    # Single global chronological scan over visible transactions
    for rec in snap.visible_txs:
        tx = rec.tx
        if tx.transaction_id == root_tx.transaction_id:
            continue
        if rec.ts_sec <= root_ts:
            continue
        if rec.ts_sec > end_window:
            break

        s_parcels = parcels.get(tx.sender_id)
        if not s_parcels:
            continue

        # Allocate strictly from parcels that arrived BEFORE this timestamp and can still hop
        rem_tx = tx.amount_paise
        allocated = 0
        new_recv_parcels: list[list[int]] = []
        retained: deque[list[int]] = deque()
        min_dwell_sec: Optional[int] = None
        max_next_hop = 0
        contrib_cnt = 0

        for parcel in s_parcels:
            p_ts, p_hop, p_amt = parcel
            if rem_tx > 0 and p_amt > 0 and p_ts < rec.ts_sec and p_hop < max_hops:
                take = min(rem_tx, p_amt)
                if take >= min_attribution_paise:
                    rem_tx -= take
                    p_amt -= take
                    allocated += take
                    contrib_cnt += 1
                    nxt_hop = p_hop + 1
                    if nxt_hop > max_next_hop:
                        max_next_hop = nxt_hop
                    dt = rec.ts_sec - p_ts
                    if min_dwell_sec is None or dt < min_dwell_sec:
                        min_dwell_sec = dt
                    new_recv_parcels.append([rec.ts_sec, nxt_hop, take])
            if p_amt > 0:
                retained.append([p_ts, p_hop, p_amt])

        if allocated <= 0:
            continue

        if len(steps) >= max_steps:
            truncated = True
            break

        # Commit exact double-entry debit/credit only after confirming step fits budget
        if retained:
            parcels[tx.sender_id] = retained
        else:
            parcels.pop(tx.sender_id, None)

        recv_q = parcels.setdefault(tx.receiver_id, deque())
        for np_item in new_recv_parcels:
            recv_q.append(np_item)

        sender_bal_after = sum(p[2] for p in parcels.get(tx.sender_id, ()))
        if max_next_hop == 1:
            immediate_downstream += allocated
        total_moved_across_hops += allocated

        banks_reached.add(tx.sender_bank)
        banks_reached.add(tx.receiver_bank)
        accounts_reached.add(tx.receiver_id)

        steps.append(
            FlowStep(
                hop=max_next_hop,
                event_order=event_order,
                transaction_id=tx.transaction_id,
                sender_id=tx.sender_id,
                sender_bank=tx.sender_bank,
                receiver_id=tx.receiver_id,
                receiver_bank=tx.receiver_bank,
                timestamp=tx.timestamp,
                amount_paise=tx.amount_paise,
                estimated_attributed_paise=allocated,
                sender_balance_after_paise=sender_bal_after,
                dwell_minutes=round(min_dwell_sec / 60.0, 1) if min_dwell_sec is not None else None,
                is_cross_bank=rec.is_cross_bank,
                contributing_parcels=contrib_cnt,
            )
        )
        event_order += 1

    final_balances = {
        aid: sum(p[2] for p in q)
        for aid, q in sorted(parcels.items())
        if sum(p[2] for p in q) > 0
    }
    conservation_delta = sum(final_balances.values()) - root_amt

    return FlowTrace(
        root_transaction_id=root_tx.transaction_id,
        root_selection_mode=sel_mode,  # type: ignore[arg-type]
        root_account_id=root_account_id,
        root_amount_paise=root_amt,
        time_window_hours=time_window_hours,
        max_hops=max_hops,
        total_downstream_attributed_paise=immediate_downstream,
        total_immediate_downstream_paise=immediate_downstream,
        total_value_moved_across_hops_paise=total_moved_across_hops,
        final_attributable_balances=final_balances,
        conservation_delta_paise=conservation_delta,
        truncated=truncated,
        banks_reached=sorted(banks_reached),
        accounts_reached=sorted(accounts_reached),
        steps=steps,
    )


def build_cases(
    snap: SnapshotGraph,
    assessments: dict[str, RiskAssessment],
) -> list[CaseSummary]:
    elevated = sorted(aid for aid, a in assessments.items() if a.score >= 35.0)
    if not elevated:
        return []

    elevated_set = set(elevated)
    ev_graph = nx.Graph()
    for aid in elevated:
        ev_graph.add_node(aid)

    for u, v, data in sorted(snap.agg_graph.edges(data=True), key=lambda e: (e[0], e[1])):
        if u in elevated_set and v in elevated_set and data["amount_paise"] >= 500000:
            ev_graph.add_edge(u, v)

    comps = sorted(
        (sorted(c) for c in nx.connected_components(ev_graph)),
        key=lambda c: (-max(assessments[a].score for a in c), c[0]),
    )

    cases: list[CaseSummary] = []
    for idx, comp in enumerate(comps, start=1):
        members = sorted(comp, key=lambda a: (-assessments[a].score, a))
        primary = assessments[members[0]]
        banks = sorted({assessments[a].bank_id for a in members})
        scores = [assessments[a].score for a in members]
        max_sc = max(scores)
        avg_sc = round(sum(scores) / len(scores), 1)
        level: RiskLevel = "high" if any(assessments[a].is_high_alert for a in members) else "monitor"

        member_set = set(members)
        total_amt = 0
        tx_cnt = 0
        earliest: Optional[str] = None
        latest: Optional[str] = None
        for rec in snap.visible_txs:
            if rec.tx.sender_id in member_set or rec.tx.receiver_id in member_set:
                if rec.tx.sender_id in member_set and rec.tx.receiver_id in member_set:
                    total_amt += rec.tx.amount_paise
                    tx_cnt += 1
                if earliest is None or rec.tx.timestamp < earliest:
                    earliest = rec.tx.timestamp
                if latest is None or rec.tx.timestamp > latest:
                    latest = rec.tx.timestamp

        if tx_cnt == 0:
            total_amt = primary.in_amount_paise + primary.out_amount_paise
            tx_cnt = primary.in_count + primary.out_count

        reason_counter: dict[str, int] = {}
        for a in members:
            for rc in assessments[a].reason_codes:
                reason_counter[rc] = reason_counter.get(rc, 0) + 1
        top_reasons = [k for k, _ in sorted(reason_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]

        cases.append(
            CaseSummary(
                case_id=f"CASE-{idx:03d}",
                primary_account_id=primary.account_id,
                primary_account_name=primary.display_name,
                primary_bank_id=primary.bank_id,
                member_account_ids=members,
                banks_involved=banks,
                max_score=round(max_sc, 2),
                avg_score=avg_sc,
                level=level,
                total_amount_paise=total_amt,
                tx_count=tx_cnt,
                top_reason_codes=top_reasons,
                earliest_tx=earliest,
                latest_tx=latest,
                review_status=primary.review_status,
            )
        )

    return cases


def export_case_csv(
    assessment: RiskAssessment,
    transactions: list[Transaction],
    flow_trace: Optional[FlowTrace] = None,
) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Field_Or_TxID", "Sender", "Receiver", "SenderBank", "ReceiverBank", "AmountINR", "TimestampUTC", "Channel", "Notes"])
    writer.writerow(["SUMMARY", assessment.account_id, assessment.display_name, assessment.bank_id, assessment.account_type, f"Score:{assessment.score}", f"Level:{assessment.level}", assessment.at, assessment.scope, f"Review:{assessment.review_status} | {assessment.review_note or ''}"])
    for s in assessment.signals:
        writer.writerow(["SIGNAL", s.reason_code, s.signal_family, f"Strength:{s.strength}", f"Points:{s.points}", f"Max:{s.max_points}", "", "", "", s.description])
    for tx in transactions:
        writer.writerow(["TRANSACTION", tx.transaction_id, tx.sender_id, tx.receiver_id, tx.sender_bank, tx.receiver_bank, f"{tx.amount_paise / 100:.2f}", tx.timestamp, tx.channel, tx.memo or ""])
    if flow_trace:
        for st in flow_trace.steps:
            writer.writerow(["FLOW_TRACE_HEURISTIC", st.transaction_id, st.sender_id, st.receiver_id, st.sender_bank, st.receiver_bank, f"{st.amount_paise / 100:.2f}", st.timestamp, f"Hop:{st.hop}|Order:{st.event_order}", f"EstAttribINR:{st.estimated_attributed_paise / 100:.2f} | BalAfterINR:{st.sender_balance_after_paise / 100:.2f} | DwellMin:{st.dwell_minutes}"])
    return buf.getvalue()
