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
    max_steps: int = 36,
) -> FlowTrace:
    """Conservative, chronologically ordered downstream flow trace from a root transfer
    or account. Maintains a running attributable balance at each hop so attributed
    amounts never exceed upstream inflow or individual transfer amounts."""
    window_sec = time_window_hours * 3600

    # Locate starting event
    root_tx: Optional[Transaction] = None
    if root_tx_id:
        for rec in snap.visible_txs:
            if rec.tx.transaction_id == root_tx_id:
                root_tx = rec.tx
                break

    if root_tx is not None:
        start_account = root_tx.receiver_id
        start_ts = parse_iso_utc(root_tx.timestamp)
        root_amt = root_tx.amount_paise
        steps: list[FlowStep] = [
            FlowStep(
                hop=0,
                transaction_id=root_tx.transaction_id,
                sender_id=root_tx.sender_id,
                sender_bank=root_tx.sender_bank,
                receiver_id=root_tx.receiver_id,
                receiver_bank=root_tx.receiver_bank,
                timestamp=root_tx.timestamp,
                amount_paise=root_tx.amount_paise,
                estimated_attributed_paise=root_tx.amount_paise,
                dwell_minutes=0.0,
                is_cross_bank=(root_tx.sender_bank != root_tx.receiver_bank),
            )
        ]
        used_txs: set[str] = {root_tx.transaction_id}
        banks_reached: set[str] = {root_tx.sender_bank, root_tx.receiver_bank}
        accounts_reached: set[str] = {root_tx.sender_id, root_tx.receiver_id}
        # Running attributable balance per account
        q: deque[tuple[str, int, int, int]] = deque([(start_account, start_ts, root_amt, 1)])
    else:
        # Start from the largest recent inbound transaction to root_account_id
        in_recs = snap.in_txs.get(root_account_id, [])
        if in_recs:
            best_in = max(in_recs, key=lambda r: r.tx.amount_paise)
            root_tx = best_in.tx
            start_account = root_account_id
            start_ts = best_in.ts_sec
            root_amt = best_in.tx.amount_paise
            steps = [
                FlowStep(
                    hop=0,
                    transaction_id=root_tx.transaction_id,
                    sender_id=root_tx.sender_id,
                    sender_bank=root_tx.sender_bank,
                    receiver_id=root_tx.receiver_id,
                    receiver_bank=root_tx.receiver_bank,
                    timestamp=root_tx.timestamp,
                    amount_paise=root_tx.amount_paise,
                    estimated_attributed_paise=root_tx.amount_paise,
                    dwell_minutes=0.0,
                    is_cross_bank=(root_tx.sender_bank != root_tx.receiver_bank),
                )
            ]
            used_txs = {root_tx.transaction_id}
            banks_reached = {root_tx.sender_bank, root_tx.receiver_bank}
            accounts_reached = {root_tx.sender_id, root_tx.receiver_id}
            q = deque([(start_account, start_ts, root_amt, 1)])
        else:
            out_recs = snap.out_txs.get(root_account_id, [])
            if not out_recs:
                return FlowTrace(
                    root_transaction_id=root_tx_id,
                    root_account_id=root_account_id,
                    root_amount_paise=0,
                    time_window_hours=time_window_hours,
                    max_hops=max_hops,
                    total_downstream_attributed_paise=0,
                    banks_reached=[snap.all_accounts[root_account_id].bank_id] if root_account_id in snap.all_accounts else [],
                    accounts_reached=[root_account_id],
                    steps=[],
                )
            first_out = out_recs[0]
            start_account = root_account_id
            start_ts = first_out.ts_sec - 1
            root_amt = sum(r.tx.amount_paise for r in out_recs)
            steps = []
            used_txs = set()
            banks_reached = {snap.all_accounts[root_account_id].bank_id} if root_account_id in snap.all_accounts else set()
            accounts_reached = {root_account_id}
            q = deque([(start_account, start_ts, root_amt, 1)])

    # BFS with running balance subtraction so we never double-count attributed value
    while q and len(steps) < max_steps:
        curr_acc, arrived_ts, avail_balance, hop = q.popleft()
        if hop > max_hops or avail_balance <= 0:
            continue
        out_recs = snap.out_txs.get(curr_acc, [])
        rem_bal = avail_balance
        for rec in out_recs:
            if rem_bal <= 0 or len(steps) >= max_steps:
                break
            if rec.tx.transaction_id in used_txs:
                continue
            if rec.ts_sec < arrived_ts:
                continue
            if (rec.ts_sec - arrived_ts) > window_sec:
                break
            attrib = min(rem_bal, rec.tx.amount_paise)
            if attrib < 10000:  # skip tiny noise < ₹100
                continue
            rem_bal -= attrib
            used_txs.add(rec.tx.transaction_id)
            dwell_min = round((rec.ts_sec - arrived_ts) / 60.0, 1)
            steps.append(
                FlowStep(
                    hop=hop,
                    transaction_id=rec.tx.transaction_id,
                    sender_id=rec.tx.sender_id,
                    sender_bank=rec.tx.sender_bank,
                    receiver_id=rec.tx.receiver_id,
                    receiver_bank=rec.tx.receiver_bank,
                    timestamp=rec.tx.timestamp,
                    amount_paise=rec.tx.amount_paise,
                    estimated_attributed_paise=attrib,
                    dwell_minutes=dwell_min,
                    is_cross_bank=rec.is_cross_bank,
                )
            )
            banks_reached.add(rec.tx.sender_bank)
            banks_reached.add(rec.tx.receiver_bank)
            accounts_reached.add(rec.tx.receiver_id)
            q.append((rec.tx.receiver_id, rec.ts_sec, attrib, hop + 1))

    downstream_attrib = sum(s.estimated_attributed_paise for s in steps if s.hop == 1)
    return FlowTrace(
        root_transaction_id=root_tx.transaction_id if root_tx else root_tx_id,
        root_account_id=root_account_id,
        root_amount_paise=root_amt,
        time_window_hours=time_window_hours,
        max_hops=max_hops,
        total_downstream_attributed_paise=downstream_attrib,
        banks_reached=sorted(banks_reached),
        accounts_reached=sorted(accounts_reached),
        steps=steps,
    )


def build_cases(
    snap: SnapshotGraph,
    assessments: dict[str, RiskAssessment],
) -> list[CaseSummary]:
    """Group elevated-risk accounts into investigation clusters using connected components
    over risk-evidence edges."""
    elevated = {aid for aid, a in assessments.items() if a.score >= 35.0}
    if not elevated:
        return []

    ev_graph = nx.Graph()
    for aid in elevated:
        ev_graph.add_node(aid)

    # Link elevated accounts connected directly by a transaction >= ₹5,000
    for u, v, data in snap.agg_graph.edges(data=True):
        if u in elevated and v in elevated and data["amount_paise"] >= 500000:
            ev_graph.add_edge(u, v)

    cases: list[CaseSummary] = []
    comps = sorted(nx.connected_components(ev_graph), key=lambda c: max(assessments[a].score for a in c), reverse=True)

    for idx, comp in enumerate(comps, start=1):
        members = sorted(comp, key=lambda a: assessments[a].score, reverse=True)
        primary = assessments[members[0]]
        banks = sorted({assessments[a].bank_id for a in members})
        scores = [assessments[a].score for a in members]
        max_sc = max(scores)
        avg_sc = round(sum(scores) / len(scores), 1)

        if any(assessments[a].level == "high" for a in members):
            level: RiskLevel = "high"
        else:
            level = "monitor"

        # Aggregate internal + touching transactions for the case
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
        top_reasons = [k for k, _ in sorted(reason_counter.items(), key=lambda kv: kv[1], reverse=True)[:4]]

        # Primary review status
        r_status: ReviewStatus = primary.review_status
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
                review_status=r_status,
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
            writer.writerow(["FLOW_TRACE_HEURISTIC", st.transaction_id, st.sender_id, st.receiver_id, st.sender_bank, st.receiver_bank, f"{st.amount_paise / 100:.2f}", st.timestamp, f"Hop:{st.hop}", f"EstAttribINR:{st.estimated_attributed_paise / 100:.2f} | DwellMin:{st.dwell_minutes}"])
    return buf.getvalue()
