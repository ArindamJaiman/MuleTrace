from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.evidence import trace_money_flow  # noqa: E402
from backend.app.data_store import DataStore  # noqa: E402
from backend.app.graph import build_snapshot_graph  # noqa: E402
from backend.app.main import app, store  # noqa: E402
from backend.app.policy import OPERATIONAL_HIGH_THRESHOLD, classify_risk  # noqa: E402
from backend.app.schemas import Account, Transaction  # noqa: E402

client = TestClient(app)


def _demo_meta():
    meta = store.get_scenario("demo_main")
    assert meta is not None
    return meta


def test_health_and_opaque_ids():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["version"] == "2.0.0"
    assert r.json()["policy_version"] == "v2.0"

    meta = _demo_meta()
    assert meta.hero_account_id is not None
    assert meta.hero_merchant_id is not None
    assert not meta.hero_account_id.startswith("MULE-")
    assert not meta.hero_merchant_id.startswith("MERCH-")


def test_fresh_database_seeds_and_releases_file(tmp_path):
    db_path = tmp_path / "muletrace.db"
    fresh = DataStore(db_path)
    assert len(fresh.list_scenarios()) == 6
    assert fresh.get_scenario("demo_main").hero_account_id == _demo_meta().hero_account_id
    db_path.unlink()  # No lingering SQLite file handles, including on Windows.


def test_validation_rejects_malformed_inputs_without_500():
    meta = _demo_meta()
    assert client.get("/api/snapshot", params={"scenario": "demo_main", "at": "invalid"}).status_code == 400
    assert client.get("/api/snapshot", params={"scenario": "demo_main", "at": "2026-12-14T10:00:00"}).status_code == 400  # naive TZ
    assert client.get("/api/snapshot", params={"scenario": "demo_main", "at": "2029-01-01T00:00:00Z"}).status_code == 400  # out of range
    assert client.get("/api/snapshot", params={"scenario": "demo_main", "scope": "FAKEBANK"}).status_code == 400
    assert client.get("/api/graph", params={"scenario": "demo_main", "bank": "FAKEBANK"}).status_code == 400
    assert client.get("/api/graph", params={"scenario": "demo_main", "focus": "NO_SUCH_ID"}).status_code == 404
    assert client.get("/api/snapshot", headers={"X-Session-Id": "bad session!"}).status_code == 400
    assert client.get("/api/evaluation", params={"dataset": "no_such_ds"}).status_code == 404
    assert meta.hero_tx_id == "TX-HERO-50000"


def test_strict_bank_visibility_and_no_shared_leak():
    meta = _demo_meta()
    hero = meta.hero_account_id
    merch = meta.hero_merchant_id

    # Ordinary bank-only detail for hero mule must NOT leak shared score or scope_comparison
    r_local = client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main", "scope": "INDUS"})
    assert r_local.status_code == 200
    body = r_local.json()
    assert "scope_comparison" not in body
    assert body["assessment"]["scope"] == "INDUS"
    local_score = body["assessment"]["score"]

    # Remote merchant with no INDUS edge? If visible as immediate counterparty check another remote account
    # Find an account strictly invisible under INDUS
    accs = store.get_accounts("demo_main")
    txs = store.get_transactions("demo_main")
    ind_snap = build_snapshot_graph("demo_main", accs, txs, meta.default_at, scope="INDUS")
    invisible = [aid for aid in sorted(accs.keys()) if aid not in ind_snap.visible_account_ids]
    assert len(invisible) > 0
    assert client.get(f"/api/accounts/{invisible[0]}", params={"scenario": "demo_main", "scope": "INDUS"}).status_code == 404
    assert client.get(f"/api/cases/{invisible[0]}/export", params={"scenario": "demo_main", "scope": "INDUS"}).status_code == 404

    # Shared view elevates hero mule score
    r_shared = client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main", "scope": "shared"})
    assert r_shared.status_code == 200
    assert r_shared.json()["assessment"]["score"] > local_score
    assert merch is not None


def test_partial_subset_visibility_union_property():
    meta = _demo_meta()
    g_one = client.get("/api/graph", params={"scenario": "demo_main", "scope": "INDUS", "max_nodes": 120}).json()
    g_two = client.get("/api/graph", params={"scenario": "demo_main", "scope": "SOVRN,INDUS", "max_nodes": 120}).json()
    g_all = client.get("/api/graph", params={"scenario": "demo_main", "scope": "INDUS,SOVRN,KAVRI,ARAV", "max_nodes": 120}).json()
    g_shared = client.get("/api/graph", params={"scenario": "demo_main", "scope": "shared", "max_nodes": 120}).json()

    assert g_two["scope"] == "INDUS,SOVRN"
    assert g_two["total_graph_edges"] >= g_one["total_graph_edges"]
    assert g_all["scope"] == "shared"
    assert g_all["total_graph_edges"] == g_shared["total_graph_edges"]
    assert meta.hero_account_id is not None


def test_graph_filters_respected_in_focus_mode_and_search():
    meta = _demo_meta()
    hero = meta.hero_account_id
    g = client.get(
        "/api/graph",
        params={"scenario": "demo_main", "scope": "shared", "focus": hero, "bank": "INDUS", "min_score": 65.0},
    ).json()
    # Every non-context node must satisfy BOTH bank == INDUS AND score >= 65.0
    for n in g["nodes"]:
        if not n["is_context_only"]:
            assert n["bank_id"] == "INDUS"
            assert n["score"] >= 65.0

    # Empty strict filter returns accurate 0 matched nodes
    g_empty = client.get(
        "/api/graph",
        params={"scenario": "demo_main", "scope": "shared", "focus": hero, "bank": "ARAV", "min_score": 99.9},
    ).json()
    assert g_empty["matched_node_count"] == 0

    # Search locates off-screen accounts across full scoped snapshot
    sr = client.get("/api/accounts/search", params={"q": "BazaarMart", "scenario": "demo_main", "scope": "shared"})
    assert sr.status_code == 200
    assert any(h["account_id"] == meta.hero_merchant_id for h in sr.json())


def test_root_transaction_ownership_and_temporal_validation():
    meta = _demo_meta()
    merch = meta.hero_merchant_id
    hero = meta.hero_account_id

    # Unrelated root tx on merchant MUST be rejected (400)
    r_unrel = client.get(f"/api/accounts/{merch}", params={"scenario": "demo_main", "root_tx_id": "TX-HERO-50000"})
    assert r_unrel.status_code == 400

    # Future root tx before it occurs MUST be rejected (404)
    r_future = client.get(
        f"/api/accounts/{hero}",
        params={"scenario": "demo_main", "at": "2026-12-12T12:00:00Z", "root_tx_id": "TX-HERO-50000"},
    )
    assert r_future.status_code == 404

    # Unknown root tx MUST be rejected (404)
    assert client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main", "root_tx_id": "TX-DOES-NOT-EXIST"}).status_code == 404

    # Valid explicit hero root succeeds
    r_ok = client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main", "root_tx_id": "TX-HERO-50000"})
    assert r_ok.status_code == 200
    ft = r_ok.json()["flow_trace"]
    assert ft["root_selection_mode"] == "explicit"
    assert ft["conservation_delta_paise"] == 0


def test_chronological_flow_ledger_conservation_and_convergence():
    """Verify split, converging branch, repeated edge, same-timestamp, and exact conservation."""
    accs = {
        aid: Account(account_id=aid, scenario_id="fx", bank_id=bid, account_type="personal", display_name=aid, opened_at="2026-01-01T00:00:00Z")
        for aid, bid in [("S", "INDUS"), ("A", "INDUS"), ("B", "SOVRN"), ("C", "KAVRI"), ("D", "ARAV")]
    }
    txs = [
        # Root: S -> A ₹1000
        Transaction(transaction_id="T0", scenario_id="fx", sender_id="S", receiver_id="A", sender_bank="INDUS", receiver_bank="INDUS", amount_paise=100000, timestamp="2026-12-14T10:00:00Z"),
        # Same-timestamp transfer from A->B should NOT relay within 0 seconds
        Transaction(transaction_id="T_SAME", scenario_id="fx", sender_id="A", receiver_id="B", sender_bank="INDUS", receiver_bank="SOVRN", amount_paise=50000, timestamp="2026-12-14T10:00:00Z"),
        # Split: A -> B ₹600, A -> C ₹400
        Transaction(transaction_id="T1", scenario_id="fx", sender_id="A", receiver_id="B", sender_bank="INDUS", receiver_bank="SOVRN", amount_paise=60000, timestamp="2026-12-14T10:10:00Z"),
        Transaction(transaction_id="T2", scenario_id="fx", sender_id="A", receiver_id="C", sender_bank="INDUS", receiver_bank="KAVRI", amount_paise=40000, timestamp="2026-12-14T10:15:00Z"),
        # Converge at D: B -> D ₹350, C -> D ₹300
        Transaction(transaction_id="T3", scenario_id="fx", sender_id="B", receiver_id="D", sender_bank="SOVRN", receiver_bank="ARAV", amount_paise=35000, timestamp="2026-12-14T10:20:00Z"),
        Transaction(transaction_id="T4", scenario_id="fx", sender_id="C", receiver_id="D", sender_bank="KAVRI", receiver_bank="ARAV", amount_paise=30000, timestamp="2026-12-14T10:25:00Z"),
        # Repeated edge B -> D ₹250
        Transaction(transaction_id="T5", scenario_id="fx", sender_id="B", receiver_id="D", sender_bank="SOVRN", receiver_bank="ARAV", amount_paise=25000, timestamp="2026-12-14T10:30:00Z"),
    ]
    snap = build_snapshot_graph("fx", accs, txs, "2026-12-14T12:00:00Z", scope="shared")
    ft = trace_money_flow(snap, "A", root_tx_id="T0", max_hops=4, strict_root_ownership=True)
    # Exact conservation check
    assert ft.conservation_delta_paise == 0
    assert sum(ft.final_attributable_balances.values()) == 100000
    # Same-timestamp tx skipped
    step_ids = [s.transaction_id for s in ft.steps]
    assert "T_SAME" not in step_ids
    # Both repeated transfers T3 and T5 captured
    assert "T3" in step_ids and "T5" in step_ids
    # Immediate downstream = ₹1,000; converged D ends with ₹900; C holds ₹100
    assert ft.total_immediate_downstream_paise == 100000
    assert ft.final_attributable_balances["D"] == 90000
    assert ft.final_attributable_balances["C"] == 10000


def test_shared_operational_policy_gate():
    assert classify_risk(64.9, 3, OPERATIONAL_HIGH_THRESHOLD).is_high_alert is False
    d_cap = classify_risk(80.0, 1, OPERATIONAL_HIGH_THRESHOLD)
    assert d_cap.level == "monitor" and d_cap.is_high_alert is False and d_cap.capped_single_family is True
    d_hi = classify_risk(65.0, 2, OPERATIONAL_HIGH_THRESHOLD)
    assert d_hi.level == "high" and d_hi.is_high_alert is True


def test_session_isolated_notes_and_immutable_cache():
    meta = _demo_meta()
    hero = meta.hero_account_id
    client.post(f"/api/cases/{hero}/note?scenario=demo_main", json={"status": "flagged", "note": "Alpha note"}, headers={"X-Session-Id": "sess-alpha"})
    r_a = client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main"}, headers={"X-Session-Id": "sess-alpha"}).json()
    r_b = client.get(f"/api/accounts/{hero}", params={"scenario": "demo_main"}, headers={"X-Session-Id": "sess-beta"}).json()
    assert r_a["assessment"]["review_status"] == "flagged"
    assert r_a["assessment"]["review_note"] == "Alpha note"
    assert r_b["assessment"]["review_status"] == "open"
    assert r_b["assessment"]["review_note"] is None
    client.post("/api/cases/reset-notes?scenario=demo_main", headers={"X-Session-Id": "sess-alpha"})


def test_novelty_a_evidence_reveal_reconciles_exactly():
    meta = _demo_meta()
    hero = meta.hero_account_id
    r = client.get("/api/reveal", params={"account_id": hero, "scenario": "demo_main", "from_scope": "INDUS", "to_scope": "shared"})
    assert r.status_code == 200
    rev = r.json()
    assert rev["reconciliation_error"] == 0.0
    assert rev["newly_visible_tx_count"] > 0
    assert rev["to_assessment"]["score"] > rev["from_assessment"]["score"]
    assert abs((rev["raw_delta"] - rev["merchant_offset_delta"] + rev["clipping_adjustment"]) - rev["score_delta"]) < 0.02


def test_novelty_b_detection_timeline():
    meta = _demo_meta()
    r = client.get("/api/timeline/detection", params={"account_id": meta.hero_account_id, "scenario": "demo_main", "interval_hours": 6.0})
    assert r.status_code == 200
    tl = r.json()
    assert len(tl["points"]) >= 10
    assert tl["status"] in ("both_detected", "shared_only", "local_only", "neither_detected")
    assert tl["policy_version"] == "v2.0"

    early = client.get("/api/timeline/detection", params={"account_id": meta.hero_account_id, "scenario": "demo_main", "at": meta.start_time})
    assert early.status_code == 200
    early_timeline = early.json()
    assert early_timeline["horizon_end"] == meta.start_time
    assert all(point["at"] <= meta.start_time for point in early_timeline["points"])
    assert early_timeline["status"] == "neither_detected"
    invalid = client.get("/api/timeline/detection", params={"account_id": meta.hero_account_id, "at": "invalid"})
    assert invalid.status_code == 400


def test_novelty_c_blind_merchant_challenge():
    pairs = client.get("/api/challenge/pairs", headers={"X-Session-Id": "sess-ch"}).json()
    assert len(pairs) >= 3
    pid = pairs[0]["pair_id"]
    detail = client.get(f"/api/challenge/pairs/{pid}").json()
    # Blinded view MUST conceal display_name & account_type & planted labels!
    assert "display_name" not in detail["left"]
    assert "is_planted_mule" not in detail["left"]
    assert "score_without_merchant_context" in detail["left"]

    rev = client.post(
        f"/api/challenge/pairs/{pid}/reveal",
        params={"chosen_account_id": detail["left"]["account_id"]},
        headers={"X-Session-Id": "sess-ch"},
    )
    assert rev.status_code == 200
    assert "left_is_planted_mule" in rev.json()
    client.post("/api/challenge/reset", headers={"X-Session-Id": "sess-ch"})


def test_novelty_d_minimal_evidence_packet():
    meta = _demo_meta()
    r_bad = client.post(f"/api/packets/{meta.hero_account_id}", json={"recipient_bank": "INVALID"})
    assert r_bad.status_code == 400

    r = client.post(
        f"/api/packets/{meta.hero_account_id}",
        json={"source_scope": "INDUS", "recipient_bank": "SOVRN", "include_amounts": False, "include_expanded_paths": False},
    )
    assert r.status_code == 200
    pkt = r.json()["packet"]
    assert pkt["account_token"].startswith("TOK-")
    assert len(pkt["integrity_sha256"]) == 64
    assert "exact_amounts" in pkt["omitted_fields"]
    # Ensure exact amounts are omitted when include_amounts=False
    for ref in pkt["disclosed_tx_refs"]:
        assert "amount_paise" not in ref
    assert "QuickSettle Ventures" not in r.text  # display names stripped!


def test_ground_truth_absent_from_normal_apis():
    meta = _demo_meta()
    for path in [
        "/api/snapshot?scenario=demo_main",
        "/api/graph?scenario=demo_main",
        f"/api/accounts/{meta.hero_account_id}?scenario=demo_main",
    ]:
        res = client.get(path)
        assert res.status_code == 200
        assert "is_planted_mule" not in res.text
        assert "pattern_id" not in res.text
