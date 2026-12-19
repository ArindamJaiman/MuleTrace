from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import networkx as nx

from .schemas import Account, Transaction


def parse_iso_utc(ts: str) -> int:
    """Fast ISO-8601 UTC string to integer epoch seconds."""
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


@dataclass
class TxRecord:
    tx: Transaction
    ts_sec: int
    is_cross_bank: bool


@dataclass
class SnapshotGraph:
    scenario_id: str
    scope: str
    at: str
    at_sec: int
    all_accounts: dict[str, Account]
    visible_account_ids: set[str]
    external_counterparty_ids: set[str]
    visible_txs: list[TxRecord]
    hidden_external_tx_count: int
    multi_graph: nx.MultiDiGraph
    agg_graph: nx.DiGraph
    in_txs: dict[str, list[TxRecord]]
    out_txs: dict[str, list[TxRecord]]


def build_snapshot_graph(
    scenario_id: str,
    accounts: dict[str, Account],
    all_transactions: list[Transaction],
    at: str,
    scope: str = "shared",
) -> SnapshotGraph:
    """Build chronological MultiDiGraph and aggregated DiGraph under visibility scope.

    scope == "shared": all transactions with timestamp <= at across all banks.
    scope == "<BANK_ID>": transactions with timestamp <= at where sender or receiver
        belongs to <BANK_ID> (exposing immediate external counterparties, hiding
        external-to-external hops).
    """
    at_sec = parse_iso_utc(at)
    norm_scope = scope.upper() if scope.lower() != "shared" else "shared"

    multi_graph = nx.MultiDiGraph()
    agg_graph = nx.DiGraph()
    in_txs: dict[str, list[TxRecord]] = {}
    out_txs: dict[str, list[TxRecord]] = {}
    visible_txs: list[TxRecord] = []
    visible_ids: set[str] = set()
    external_ids: set[str] = set()
    hidden_count = 0

    edge_acc: dict[tuple[str, str], dict] = {}

    for tx in all_transactions:
        ts_sec = parse_iso_utc(tx.timestamp)
        if ts_sec > at_sec:
            break  # all_transactions is pre-sorted chronologically

        if norm_scope != "shared":
            touches_bank = (tx.sender_bank == norm_scope) or (tx.receiver_bank == norm_scope)
            if not touches_bank:
                hidden_count += 1
                continue
            if tx.sender_bank != norm_scope:
                external_ids.add(tx.sender_id)
            if tx.receiver_bank != norm_scope:
                external_ids.add(tx.receiver_id)

        rec = TxRecord(tx=tx, ts_sec=ts_sec, is_cross_bank=(tx.sender_bank != tx.receiver_bank))
        visible_txs.append(rec)
        visible_ids.add(tx.sender_id)
        visible_ids.add(tx.receiver_id)

        out_txs.setdefault(tx.sender_id, []).append(rec)
        in_txs.setdefault(tx.receiver_id, []).append(rec)

        multi_graph.add_edge(
            tx.sender_id,
            tx.receiver_id,
            key=tx.transaction_id,
            amount_paise=tx.amount_paise,
            timestamp=tx.timestamp,
            ts_sec=ts_sec,
            is_cross_bank=rec.is_cross_bank,
        )

        key = (tx.sender_id, tx.receiver_id)
        ea = edge_acc.get(key)
        if ea is None:
            edge_acc[key] = {
                "tx_count": 1,
                "amount_paise": tx.amount_paise,
                "first_timestamp": tx.timestamp,
                "last_timestamp": tx.timestamp,
                "first_ts_sec": ts_sec,
                "last_ts_sec": ts_sec,
                "tx_ids": [tx.transaction_id],
                "is_cross_bank": rec.is_cross_bank,
            }
        else:
            ea["tx_count"] += 1
            ea["amount_paise"] += tx.amount_paise
            if ts_sec < ea["first_ts_sec"]:
                ea["first_ts_sec"] = ts_sec
                ea["first_timestamp"] = tx.timestamp
            if ts_sec >= ea["last_ts_sec"]:
                ea["last_ts_sec"] = ts_sec
                ea["last_timestamp"] = tx.timestamp
            ea["tx_ids"].append(tx.transaction_id)

    for aid in visible_ids:
        acc = accounts.get(aid)
        if acc:
            multi_graph.add_node(aid, bank_id=acc.bank_id, account_type=acc.account_type)
            agg_graph.add_node(aid, bank_id=acc.bank_id, account_type=acc.account_type)

    for (u, v), attrs in edge_acc.items():
        agg_graph.add_edge(u, v, **attrs)

    return SnapshotGraph(
        scenario_id=scenario_id,
        scope=norm_scope,
        at=at,
        at_sec=at_sec,
        all_accounts=accounts,
        visible_account_ids=visible_ids,
        external_counterparty_ids=external_ids,
        visible_txs=visible_txs,
        hidden_external_tx_count=hidden_count,
        multi_graph=multi_graph,
        agg_graph=agg_graph,
        in_txs=in_txs,
        out_txs=out_txs,
    )


def extract_focused_neighborhood(
    snap: SnapshotGraph,
    scores: dict[str, float],
    focus_id: Optional[str] = None,
    max_nodes: int = 65,
    max_hops: int = 3,
    min_score_filter: float = 0.0,
    bank_filter: Optional[str] = None,
) -> tuple[set[str], dict[str, int], bool]:
    """Extract a bounded, legible neighborhood (30–80 nodes) around a focus account
    or around top-priority incident accounts. Returns (selected_ids, hop_distances, truncated)."""
    g = snap.agg_graph
    if len(g) == 0:
        return set(), {}, False

    hop_dist: dict[str, int] = {}
    selected: set[str] = set()

    def matches_filter(aid: str) -> bool:
        if scores.get(aid, 0.0) < min_score_filter:
            return False
        if bank_filter and bank_filter.upper() != "ALL":
            acc = snap.all_accounts.get(aid)
            if acc and acc.bank_id != bank_filter.upper():
                return False
        return True

    if focus_id and focus_id in g:
        q: deque[tuple[str, int]] = deque([(focus_id, 0)])
        hop_dist[focus_id] = 0
        selected.add(focus_id)
        while q and len(selected) < max_nodes:
            curr, d = q.popleft()
            if d >= max_hops:
                continue
            neighbors = list(set(g.predecessors(curr)) | set(g.successors(curr)))
            # Prioritize higher-risk and higher-amount connected neighbors
            neighbors.sort(
                key=lambda n: (
                    scores.get(n, 0.0),
                    (g.get_edge_data(curr, n) or g.get_edge_data(n, curr) or {}).get("amount_paise", 0),
                ),
                reverse=True,
            )
            for nb in neighbors:
                if nb in selected:
                    continue
                if len(selected) >= max_nodes:
                    break
                selected.add(nb)
                hop_dist[nb] = d + 1
                q.append((nb, d + 1))
    else:
        # Seed with top risk accounts that satisfy filters, then expand 1–2 hops for context
        ranked = sorted(
            [aid for aid in g.nodes if matches_filter(aid)],
            key=lambda a: scores.get(a, 0.0),
            reverse=True,
        )
        seeds = [a for a in ranked if scores.get(a, 0.0) >= 35.0][:18]
        if not seeds:
            seeds = ranked[:15]
        for s in seeds:
            if len(selected) >= max_nodes:
                break
            selected.add(s)
            hop_dist[s] = 0
        # Expand 1 hop around seeds to reveal full chains/clusters & merchant buyers
        frontier = list(seeds)
        for curr in frontier:
            if len(selected) >= max_nodes:
                break
            neighbors = list(set(g.predecessors(curr)) | set(g.successors(curr)))
            neighbors.sort(key=lambda n: scores.get(n, 0.0), reverse=True)
            for nb in neighbors[:8]:
                if len(selected) >= max_nodes:
                    break
                if nb not in selected:
                    selected.add(nb)
                    hop_dist[nb] = 1

    truncated = len(selected) < len(g.nodes)
    return selected, hop_dist, truncated
