from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field
from statistics import median
from typing import Optional

from .graph import SnapshotGraph, TxRecord, parse_iso_utc

# Time window constants (seconds)
RAPID_WINDOW_SEC = 4 * 3600       # 4 hours — strong rapid pass-through
PASS_THROUGH_WINDOW_SEC = 24 * 3600  # 24 hours — eligible pass-through window
BURST_WINDOW_SEC = 6 * 3600       # 6 hours — velocity burst window
CHAIN_GAP_SEC = 24 * 3600         # 24 hours — max per-hop gap in multi-hop chain/cycle


@dataclass
class AccountFeatures:
    account_id: str
    bank_id: str
    age_days: float
    in_count: int = 0
    out_count: int = 0
    in_amount_paise: int = 0
    out_amount_paise: int = 0
    avg_in_paise: float = 0.0
    avg_out_paise: float = 0.0
    unique_senders: int = 0
    unique_receivers: int = 0
    top_sender_share: float = 0.0
    top_receiver_share: float = 0.0
    cross_bank_tx_count: int = 0
    distinct_banks_touched: int = 0
    active_days: int = 0

    # Pass-through signals
    pass_through_ratio: float = 0.0
    rapid_relay_count: int = 0
    rapid_matched_paise: int = 0
    median_dwell_minutes: Optional[float] = None
    pass_through_tx_ids: list[str] = field(default_factory=list)
    pass_through_peers: set[str] = field(default_factory=set)

    # Burst / concentration signals
    max_in_burst_6h: int = 0
    max_out_burst_6h: int = 0
    max_total_burst_6h: int = 0
    burst_ratio: float = 0.0
    fan_in_out_balance: float = 0.0
    fan_tx_ids: list[str] = field(default_factory=list)
    fan_peers: set[str] = field(default_factory=set)
    velocity_tx_ids: list[str] = field(default_factory=list)

    # Network structure signals
    chain_depth_forward: int = 0
    chain_depth_backward: int = 0
    chain_banks: set[str] = field(default_factory=set)
    chain_tx_ids: list[str] = field(default_factory=list)
    chain_peers: set[str] = field(default_factory=set)
    in_cycle: bool = False
    cycle_len: int = 0
    cycle_banks: set[str] = field(default_factory=set)
    cycle_tx_ids: list[str] = field(default_factory=list)
    cycle_peers: set[str] = field(default_factory=set)

    # Outbound timing regularity (for merchant context)
    out_to_active_days_ratio: float = 0.0
    out_to_in_count_ratio: float = 0.0
    evening_settlement_ratio: float = 0.0
    suspicious_cross_bank_tx_ids: list[str] = field(default_factory=list)
    suspicious_cross_bank_banks: set[str] = field(default_factory=set)
    suspicious_cross_bank_peers: set[str] = field(default_factory=set)

    # Local-only raw features for baseline & ML experiment
    total_volume_paise: int = 0
    total_tx_count: int = 0
    neighbor_pass_through_avg: float = 0.0
    shared_suspicious_peers: int = 0

    def to_ml_vector(self) -> list[float]:
        """Feature vector for optional Isolation Forest anomaly model (no ground-truth labels)."""
        return [
            float(self.in_count),
            float(self.out_count),
            float(self.in_amount_paise) / 1e7,
            float(self.out_amount_paise) / 1e7,
            float(self.unique_senders),
            float(self.unique_receivers),
            float(self.top_sender_share),
            float(self.top_receiver_share),
            float(self.pass_through_ratio),
            float(self.rapid_relay_count),
            float(self.median_dwell_minutes if self.median_dwell_minutes is not None else 9999.0) / 1000.0,
            float(self.max_total_burst_6h),
            float(self.burst_ratio),
            float(self.chain_depth_forward + self.chain_depth_backward),
            float(1.0 if self.in_cycle else 0.0),
            float(len(self.suspicious_cross_bank_banks)),
            float(self.distinct_banks_touched),
            float(self.age_days) / 365.0,
            float(self.out_to_in_count_ratio),
            float(self.evening_settlement_ratio),
        ]


def _max_window_count(records: list[TxRecord], window_sec: int) -> tuple[int, list[str]]:
    if not records:
        return 0, []
    left = 0
    best = 0
    best_slice = (0, 0)
    for right in range(len(records)):
        while records[right].ts_sec - records[left].ts_sec > window_sec:
            left += 1
        cnt = right - left + 1
        if cnt > best:
            best = cnt
            best_slice = (left, right + 1)
    return best, [r.tx.transaction_id for r in records[best_slice[0] : best_slice[1]][:10]]


def _compute_pass_through(
    in_recs: list[TxRecord],
    out_recs: list[TxRecord],
) -> tuple[float, int, int, Optional[float], list[str], set[str]]:
    """Chronological FIFO running-balance attribution for pass-through ratio and dwell times."""
    if not in_recs or not out_recs:
        return 0.0, 0, 0, None, [], set()

    total_in = sum(r.tx.amount_paise for r in in_recs)
    # FIFO queue of [ts_sec, remaining_amount_paise, tx_id, sender_id]
    queue: deque[list] = deque()
    in_idx = 0
    matched_total = 0
    rapid_matched = 0
    rapid_count = 0
    dwell_mins: list[float] = []
    ev_txs: list[str] = []
    ev_peers: set[str] = set()

    for out_r in out_recs:
        out_t = out_r.ts_sec
        # Push inbound events occurring before or at this outbound event
        while in_idx < len(in_recs) and in_recs[in_idx].ts_sec <= out_t:
            ir = in_recs[in_idx]
            queue.append([ir.ts_sec, ir.tx.amount_paise, ir.tx.transaction_id, ir.tx.sender_id])
            in_idx += 1

        # Drop expired inbound funds outside 24h pass-through window
        while queue and (out_t - queue[0][0]) > PASS_THROUGH_WINDOW_SEC:
            queue.popleft()

        rem_out = out_r.tx.amount_paise
        matched_this_out = 0
        min_dwell_this_out: Optional[int] = None

        while queue and rem_out > 0:
            head = queue[0]
            take = min(rem_out, head[1])
            dt_sec = out_t - head[0]
            matched_this_out += take
            if dt_sec <= RAPID_WINDOW_SEC:
                rapid_matched += take
            if min_dwell_this_out is None or dt_sec < min_dwell_this_out:
                min_dwell_this_out = dt_sec
            dwell_mins.append(dt_sec / 60.0)
            if len(ev_txs) < 16:
                ev_txs.append(head[2])
            ev_peers.add(head[3])
            head[1] -= take
            rem_out -= take
            if head[1] <= 0:
                queue.popleft()

        if matched_this_out > 0:
            matched_total += matched_this_out
            if min_dwell_this_out is not None and min_dwell_this_out <= RAPID_WINDOW_SEC:
                rapid_count += 1
            if len(ev_txs) < 16:
                ev_txs.append(out_r.tx.transaction_id)
            ev_peers.add(out_r.tx.receiver_id)

    ratio = min(matched_total / max(total_in, 1), 1.0)
    med_dwell = float(median(dwell_mins)) if dwell_mins else None
    # Deduplicate preserving order
    dedup_txs = list(dict.fromkeys(ev_txs))
    return ratio, rapid_count, rapid_matched, med_dwell, dedup_txs, ev_peers


def _detect_chronological_cycles(snap: SnapshotGraph) -> dict[str, tuple[int, set[str], list[str], set[str]]]:
    """Bounded 3-to-4-node strictly chronological cycle detection on aggregated DiGraph.
    Skips tiny micro-payment edges (< ₹5,000) to avoid noise and stay blazing fast."""
    g = snap.agg_graph
    results: dict[str, tuple[int, set[str], list[str], set[str]]] = {}

    # Filter candidate high-value relay edges
    adj: dict[str, list[tuple[str, int, int, str]]] = {}
    for u, v, data in g.edges(data=True):
        if data["amount_paise"] >= 500000:  # >= ₹5,000
            adj.setdefault(u, []).append((v, data["first_ts_sec"], data["last_ts_sec"], data["tx_ids"][0]))

    def record_cycle(nodes: list[str], tx_ids: list[str]) -> None:
        banks = {snap.all_accounts[n].bank_id for n in nodes if n in snap.all_accounts}
        c_len = len(nodes)
        for n in nodes:
            prev = results.get(n)
            if prev is None:
                results[n] = (c_len, set(banks), list(dict.fromkeys(tx_ids))[:12], set(nodes) - {n})
            else:
                prev_len, prev_banks, prev_txs, prev_peers = prev
                prev_banks.update(banks)
                for tid in tx_ids:
                    if tid not in prev_txs and len(prev_txs) < 12:
                        prev_txs.append(tid)
                prev_peers.update(set(nodes) - {n})
                results[n] = (min(prev_len, c_len), prev_banks, prev_txs, prev_peers)

    # Check 3-cycles and 4-cycles starting from each candidate node (bounded per-node edges)
    for start in sorted(adj.keys()):
        if len(adj[start]) > 14:
            continue
        for b, t1_min, t1_max, tx1 in adj[start]:
            if b == start or b not in adj or len(adj[b]) > 14:
                continue
            for c, t2_min, t2_max, tx2 in adj[b]:
                if c in (start, b) or c not in adj or t2_max < t1_min or (t2_min - t1_max) > CHAIN_GAP_SEC:
                    continue
                if len(adj[c]) > 14:
                    continue
                for d, t3_min, t3_max, tx3 in adj[c]:
                    if t3_max < t2_min or (t3_min - t2_max) > CHAIN_GAP_SEC:
                        continue
                    if d == start:
                        record_cycle([start, b, c], [tx1, tx2, tx3])
                        continue
                    if d in (b, c) or d not in adj or len(adj[d]) > 14:
                        continue
                    for e, t4_min, t4_max, tx4 in adj[d]:
                        if e == start and t4_max >= t3_min and (t4_min - t3_max) <= CHAIN_GAP_SEC:
                            record_cycle([start, b, c, d], [tx1, tx2, tx3, tx4])

    return results


def _compute_chain_depths(
    snap: SnapshotGraph,
    pass_through_ratio: dict[str, float],
    median_dwell: dict[str, Optional[float]],
    candidate_ids: set[str],
) -> dict[str, tuple[int, int, set[str], list[str], set[str]]]:
    """Bounded chronological multi-hop chain depth (>= ₹10,000 relay edges) among active accounts."""
    g = snap.agg_graph
    fwd_adj: dict[str, list[tuple[str, int, int, str, int]]] = {}
    rev_adj: dict[str, list[tuple[str, int, int, str, int]]] = {}

    for u, v, data in g.edges(data=True):
        if data["amount_paise"] >= 1000000:
            # Ignore pure retail settlement hubs for mule-chain depth unless cycle exists
            u_type = snap.all_accounts[u].account_type if u in snap.all_accounts else "personal"
            v_type = snap.all_accounts[v].account_type if v in snap.all_accounts else "personal"
            if u_type == "settlement_hub" or v_type == "settlement_hub":
                continue
            item_f = (v, data["first_ts_sec"], data["last_ts_sec"], data["tx_ids"][-1], data["amount_paise"])
            item_r = (u, data["first_ts_sec"], data["last_ts_sec"], data["tx_ids"][-1], data["amount_paise"])
            fwd_adj.setdefault(u, []).append(item_f)
            rev_adj.setdefault(v, []).append(item_r)

    def _is_relay_node(nid: str) -> bool:
        pt = pass_through_ratio.get(nid, 0.0)
        md = median_dwell.get(nid)
        return pt >= 0.50 and (md is not None and md <= 360.0)

    def bfs_depth(start: str, adj_map: dict[str, list[tuple[str, int, int, str, int]]], forward: bool) -> tuple[int, set[str], list[str], set[str]]:
        max_d = 0
        banks: set[str] = set()
        if start in snap.all_accounts:
            banks.add(snap.all_accounts[start].bank_id)
        ev_txs: list[str] = []
        peers: set[str] = set()
        q: deque[tuple[str, int, int, int]] = deque([(start, 0, -1, -1)])
        visited: set[str] = {start}
        while q:
            curr, d, t_min, t_max = q.popleft()
            if d >= 4:
                continue
            nbs = adj_map.get(curr, [])
            if len(nbs) > 12:
                continue
            for nxt, e_min, e_max, tx_id, amt in nbs:
                if nxt in visited:
                    continue
                if t_min != -1:
                    if forward:
                        if e_max < t_min or (e_min - t_max) > CHAIN_GAP_SEC:
                            continue
                    else:
                        if e_min > t_max or (t_min - e_max) > CHAIN_GAP_SEC:
                            continue
                # Extending a chain requires an intermediate node to behave like a real rapid relay
                if d >= 1 and not _is_relay_node(curr):
                    continue
                if d == 0 and not (_is_relay_node(start) or _is_relay_node(nxt)):
                    continue
                visited.add(nxt)
                nd = d + 1
                if nd > max_d:
                    max_d = nd
                if nxt in snap.all_accounts:
                    banks.add(snap.all_accounts[nxt].bank_id)
                peers.add(nxt)
                if len(ev_txs) < 12:
                    ev_txs.append(tx_id)
                q.append((nxt, nd, e_min, e_max))
        return max_d, banks, ev_txs, peers

    out: dict[str, tuple[int, int, set[str], list[str], set[str]]] = {}
    for aid in candidate_ids:
        fd, fb, ft, fp = bfs_depth(aid, fwd_adj, forward=True)
        bd, bb, bt, bp = bfs_depth(aid, rev_adj, forward=False)
        out[aid] = (fd, bd, fb | bb, list(dict.fromkeys(ft + bt))[:14], fp | bp)
    return out


def extract_features(snap: SnapshotGraph) -> dict[str, AccountFeatures]:
    """Extract behavioral, temporal, cross-bank, and graph-structure features
    strictly from the observable SnapshotGraph (zero ground-truth access)."""
    features: dict[str, AccountFeatures] = {}
    pt_ratio_map: dict[str, float] = {}
    med_dwell_map: dict[str, Optional[float]] = {}
    candidate_ids: set[str] = set()

    for aid in snap.visible_account_ids:
        acc = snap.all_accounts.get(aid)
        if not acc:
            continue
        opened_sec = parse_iso_utc(acc.opened_at)
        age_days = max((snap.at_sec - opened_sec) / 86400.0, 0.0)

        in_recs = snap.in_txs.get(aid, [])
        out_recs = snap.out_txs.get(aid, [])
        in_count = len(in_recs)
        out_count = len(out_recs)
        in_amt = sum(r.tx.amount_paise for r in in_recs)
        out_amt = sum(r.tx.amount_paise for r in out_recs)

        sender_counts = Counter(r.tx.sender_id for r in in_recs)
        recv_counts = Counter(r.tx.receiver_id for r in out_recs)
        unique_senders = len(sender_counts)
        unique_receivers = len(recv_counts)

        sender_amt: dict[str, int] = {}
        for r in in_recs:
            sender_amt[r.tx.sender_id] = sender_amt.get(r.tx.sender_id, 0) + r.tx.amount_paise
        recv_amt: dict[str, int] = {}
        for r in out_recs:
            recv_amt[r.tx.receiver_id] = recv_amt.get(r.tx.receiver_id, 0) + r.tx.amount_paise

        top_sender_share = max(sender_amt.values()) / max(in_amt, 1) if sender_amt else 0.0
        top_receiver_share = max(recv_amt.values()) / max(out_amt, 1) if recv_amt else 0.0

        all_recs = sorted(in_recs + out_recs, key=lambda r: r.ts_sec)
        cross_recs = [r for r in all_recs if r.is_cross_bank]
        banks_touched = {acc.bank_id}
        for r in all_recs:
            banks_touched.add(r.tx.sender_bank)
            banks_touched.add(r.tx.receiver_bank)

        active_days = len({r.ts_sec // 86400 for r in all_recs}) or 1

        pt_ratio, rapid_cnt, rapid_amt, med_dwell, pt_txs, pt_peers = _compute_pass_through(in_recs, out_recs)
        pt_ratio_map[aid] = pt_ratio
        med_dwell_map[aid] = med_dwell

        in_burst, in_b_txs = _max_window_count(in_recs, BURST_WINDOW_SEC)
        out_burst, out_b_txs = _max_window_count(out_recs, BURST_WINDOW_SEC)
        tot_burst, tot_b_txs = _max_window_count(all_recs, BURST_WINDOW_SEC)
        avg_per_6h = len(all_recs) / max(active_days * 4.0, 1.0)
        burst_ratio = tot_burst / max(avg_per_6h, 0.5)

        # Evening settlement cadence (UTC 17:00-20:59 corresponds to 22:30-02:29 IST; matches batch settlement)
        evening_out = sum(1 for r in out_recs if 17 <= ((r.ts_sec % 86400) // 3600) <= 21)
        evening_ratio = evening_out / max(out_count, 1) if out_count > 0 else 0.0

        fan_txs = list(dict.fromkeys(in_b_txs + out_b_txs))[:14]
        fan_peers = set(sender_counts.keys()) | set(recv_counts.keys())

        # Cross-bank high-value links (>= ₹5,000)
        cb_hv = [r for r in cross_recs if r.tx.amount_paise >= 500000]
        cb_banks = {acc.bank_id}
        cb_peers: set[str] = set()
        for r in cb_hv:
            cb_banks.add(r.tx.sender_bank)
            cb_banks.add(r.tx.receiver_bank)
            cb_peers.add(r.tx.receiver_id if r.tx.sender_id == aid else r.tx.sender_id)

        f = AccountFeatures(
            account_id=aid,
            bank_id=acc.bank_id,
            age_days=age_days,
            in_count=in_count,
            out_count=out_count,
            in_amount_paise=in_amt,
            out_amount_paise=out_amt,
            avg_in_paise=in_amt / max(in_count, 1),
            avg_out_paise=out_amt / max(out_count, 1),
            unique_senders=unique_senders,
            unique_receivers=unique_receivers,
            top_sender_share=top_sender_share,
            top_receiver_share=top_receiver_share,
            cross_bank_tx_count=len(cross_recs),
            distinct_banks_touched=len(banks_touched),
            active_days=active_days,
            pass_through_ratio=pt_ratio,
            rapid_relay_count=rapid_cnt,
            rapid_matched_paise=rapid_amt,
            median_dwell_minutes=med_dwell,
            pass_through_tx_ids=pt_txs,
            pass_through_peers=pt_peers,
            max_in_burst_6h=in_burst,
            max_out_burst_6h=out_burst,
            max_total_burst_6h=tot_burst,
            burst_ratio=burst_ratio,
            fan_in_out_balance=min(in_count, out_count) / max(in_count + out_count, 1),
            fan_tx_ids=fan_txs,
            fan_peers=fan_peers,
            velocity_tx_ids=tot_b_txs,
            out_to_active_days_ratio=out_count / max(active_days, 1),
            out_to_in_count_ratio=out_count / max(in_count, 1),
            evening_settlement_ratio=evening_ratio,
            suspicious_cross_bank_tx_ids=[r.tx.transaction_id for r in cb_hv[:12]],
            suspicious_cross_bank_banks=cb_banks,
            suspicious_cross_bank_peers=cb_peers,
            total_volume_paise=in_amt + out_amt,
            total_tx_count=len(all_recs),
        )
        features[aid] = f

        if pt_ratio >= 0.35 and (in_amt + out_amt) >= 1200000:
            candidate_ids.add(aid)

    # Graph structure pass: chronological cycles & multi-hop chains
    cycles = _detect_chronological_cycles(snap)
    for aid in cycles:
        candidate_ids.add(aid)

    # Also include terminal receivers of large rapid-relay inflows as candidates
    for aid, f in features.items():
        if f.in_amount_paise >= 1500000 and f.age_days <= 160 and f.unique_senders <= 4:
            candidate_ids.add(aid)

    chains = _compute_chain_depths(snap, pt_ratio_map, med_dwell_map, candidate_ids)

    for aid, (c_len, c_banks, c_txs, c_peers) in cycles.items():
        if aid in features:
            f = features[aid]
            f.in_cycle = True
            f.cycle_len = c_len
            f.cycle_banks = c_banks
            f.cycle_tx_ids = c_txs
            f.cycle_peers = c_peers

    for aid, (fd, bd, ch_banks, ch_txs, ch_peers) in chains.items():
        if aid in features:
            f = features[aid]
            f.chain_depth_forward = fd
            f.chain_depth_backward = bd
            f.chain_banks = ch_banks
            f.chain_tx_ids = ch_txs
            f.chain_peers = ch_peers

    # Neighborhood suspicion density (using purely observable pass-through behavior)
    for aid, f in features.items():
        nbs = set(snap.agg_graph.predecessors(aid)) | set(snap.agg_graph.successors(aid))
        if nbs:
            pt_vals = [pt_ratio_map.get(nb, 0.0) for nb in nbs]
            f.neighbor_pass_through_avg = sum(pt_vals) / len(pt_vals)
            f.shared_suspicious_peers = sum(
                1 for nb in nbs
                if nb in features and features[nb].pass_through_ratio >= 0.65 and features[nb].median_dwell_minutes is not None and features[nb].median_dwell_minutes <= 240
            )

    return features
