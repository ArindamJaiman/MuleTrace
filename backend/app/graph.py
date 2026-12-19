from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import networkx as nx

from .schemas import Account, Transaction
from .validation import parse_scope


def parse_iso_utc(ts: str) -> int:
    """Fast ISO-8601 UTC string to integer epoch seconds."""
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def neutral_tie_key(account_id: str) -> str:
    """Deterministic role-independent tie-breaker hash for fair neutral ranking."""
    return hashlib.sha256(account_id.encode("utf-8")).hexdigest()


@dataclass
class TxRecord:
    tx: Transaction
    ts_sec: int
    is_cross_bank: bool


@dataclass
class SnapshotGraph:
    scenario_id: str
    scope: str
    scope_banks: frozenset[str]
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
    """Build deterministic chronological MultiDiGraph and aggregated DiGraph.

    Visibility policy:
      - 'shared': all transactions with timestamp <= at across all 4 banks.
      - '<BANK>' or '<BANK1>,<BANK2>': union of transactions with timestamp <= at
        where sender_bank OR receiver_bank is in the enabled bank set (exposing
        immediate external counterparties, hiding external-to-external edges).
    """
    at_sec = parse_iso_utc(at)
    canon_scope, bank_set = parse_scope(scope)
    is_shared = canon_scope == "shared"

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
            break  # transactions are canonically sorted chronologically

        if not is_shared:
            touches_enabled = (tx.sender_bank in bank_set) or (tx.receiver_bank in bank_set)
            if not touches_enabled:
                hidden_count += 1
                continue
            if tx.sender_bank not in bank_set:
                external_ids.add(tx.sender_id)
            if tx.receiver_bank not in bank_set:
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

    for aid in sorted(visible_ids):
        acc = accounts.get(aid)
        if acc:
            multi_graph.add_node(aid, bank_id=acc.bank_id, account_type=acc.account_type)
            agg_graph.add_node(aid, bank_id=acc.bank_id, account_type=acc.account_type)

    for (u, v) in sorted(edge_acc.keys()):
        agg_graph.add_edge(u, v, **edge_acc[(u, v)])

    return SnapshotGraph(
        scenario_id=scenario_id,
        scope=canon_scope,
        scope_banks=bank_set,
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
    max_nodes: int = 40,
    max_hops: int = 3,
    min_score_filter: float = 0.0,
    bank_filter: Optional[str] = None,
    include_focus_context: bool = True,
) -> tuple[set[str], set[str], dict[str, int], bool]:
    """Extract a deterministic, filter-consistent bounded neighborhood.

    Fixes V1 focus-filter bypass: BOTH `bank_filter` and `min_score_filter` apply
    consistently in focused AND overview modes. When `focus_id` is set and does
    not match the active filters, it is excluded unless `include_focus_context` is
    True, in which case it is explicitly returned inside `context_only_ids` so the
    UI styles it distinctly and excludes it from `matched_node_count`.

    Returns: (selected_ids, context_only_ids, hop_distances, truncated)
    """
    g = snap.agg_graph
    if len(g) == 0:
        return set(), set(), {}, False

    eff_bank = bank_filter.upper() if (bank_filter and bank_filter.upper() != "ALL") else None

    def matches_filter(aid: str) -> bool:
        if scores.get(aid, 0.0) < min_score_filter:
            return False
        if eff_bank is not None:
            acc = snap.all_accounts.get(aid)
            if not acc or acc.bank_id != eff_bank:
                return False
        return True

    def neighbor_sort_key(curr: str, nb: str) -> tuple[float, int, str]:
        ed = g.get_edge_data(curr, nb) or g.get_edge_data(nb, curr) or {}
        return (scores.get(nb, 0.0), int(ed.get("amount_paise", 0)), neutral_tie_key(nb))

    hop_dist: dict[str, int] = {}
    selected: set[str] = set()
    context_only: set[str] = set()

    if focus_id and focus_id in g:
        # Traverse bounded BFS neighborhood first, strictly keeping matching nodes.
        # Non-matching nodes can still be traversed as hops ONLY if connecting within max_hops.
        matched_in_nbhd: list[tuple[int, str]] = []
        q: deque[tuple[str, int]] = deque([(focus_id, 0)])
        seen: dict[str, int] = {focus_id: 0}
        while q:
            curr, d = q.popleft()
            if matches_filter(curr):
                matched_in_nbhd.append((d, curr))
            if d >= max_hops:
                continue
            nbs = sorted(set(g.predecessors(curr)) | set(g.successors(curr)), key=lambda n: neighbor_sort_key(curr, n), reverse=True)
            for nb in nbs:
                if nb not in seen:
                    seen[nb] = d + 1
                    q.append((nb, d + 1))

        # Rank matched nodes deterministically: closest hop first, then highest risk, then neutral hash
        matched_in_nbhd.sort(key=lambda item: (item[0], -scores.get(item[1], 0.0), neutral_tie_key(item[1])))

        if not matched_in_nbhd:
            # Accurate empty result when no neighbor satisfies strict filter
            if include_focus_context and eff_bank is None and min_score_filter <= 0.0:
                selected.add(focus_id)
                hop_dist[focus_id] = 0
                context_only.add(focus_id)
            return selected, context_only, hop_dist, len(selected) < len(g.nodes)

        # Reserve 1 slot for focus context anchor if focus itself failed filters
        focus_matches = matches_filter(focus_id)
        budget = max_nodes if (focus_matches or not include_focus_context) else max(1, max_nodes - 1)
        for d, aid in matched_in_nbhd[:budget]:
            selected.add(aid)
            hop_dist[aid] = d

        if not focus_matches and include_focus_context:
            selected.add(focus_id)
            hop_dist[focus_id] = 0
            context_only.add(focus_id)
    else:
        ranked = sorted(
            [aid for aid in g.nodes if matches_filter(aid)],
            key=lambda a: (-scores.get(a, 0.0), neutral_tie_key(a)),
        )
        if not ranked:
            return set(), set(), {}, len(g.nodes) > 0

        seeds = [a for a in ranked if scores.get(a, 0.0) >= 35.0][: min(14, max_nodes)]
        if not seeds:
            seeds = ranked[: min(14, max_nodes)]
        for s in seeds:
            selected.add(s)
            hop_dist[s] = 0

        for curr in seeds:
            if len(selected) >= max_nodes:
                break
            nbs = sorted(
                [nb for nb in (set(g.predecessors(curr)) | set(g.successors(curr))) if matches_filter(nb)],
                key=lambda n: neighbor_sort_key(curr, n),
                reverse=True,
            )
            for nb in nbs[:6]:
                if len(selected) >= max_nodes:
                    break
                if nb not in selected:
                    selected.add(nb)
                    hop_dist[nb] = 1

    truncated = len(selected) < len(g.nodes)
    return selected, context_only, hop_dist, truncated
