from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.main import app, eval_engine, store  # noqa: E402
from backend.app.evaluation import _compute_metrics  # noqa: E402
from backend.app.simulator import GroundTruthEntry  # noqa: E402

client = TestClient(app)


def test_health_and_scenarios():
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["scenarios_loaded"] >= 5

    s = client.get("/api/scenarios")
    assert s.status_code == 200
    ids = [item["scenario_id"] for item in s.json()]
    assert "demo_main" in ids
    assert "eval_heldout" in ids
    assert "benchmark_1k" in ids


def test_bank_visibility_isolation_and_score_lift():
    # Compare bank-only (INDUS) vs shared visibility for hero mule MULE-IND-001
    r_local = client.get("/api/accounts/MULE-IND-001", params={"scenario": "demo_main", "scope": "INDUS"})
    r_shared = client.get("/api/accounts/MULE-IND-001", params={"scenario": "demo_main", "scope": "shared"})
    assert r_local.status_code == 200
    assert r_shared.status_code == 200

    local_a = r_local.json()["assessment"]
    shared_a = r_shared.json()["assessment"]
    assert shared_a["score"] >= local_a["score"], "Shared cross-bank visibility should never reduce hero mule risk score"
    assert shared_a["score"] >= 65.0, f"Hero mule should be high priority under shared view, got {shared_a['score']}"
    assert shared_a["level"] == "high"
    assert shared_a["independent_families_triggered"] >= 2

    # Bank-only graph hides external-to-external transactions
    g_local = client.get("/api/graph", params={"scenario": "demo_main", "scope": "INDUS", "focus": "MULE-IND-001"}).json()
    g_shared = client.get("/api/graph", params={"scenario": "demo_main", "scope": "shared", "focus": "MULE-IND-001"}).json()
    assert g_local["hidden_cross_bank_edges"] > 0
    assert g_shared["hidden_cross_bank_edges"] == 0
    assert g_shared["total_graph_edges"] > g_local["total_graph_edges"]


def test_merchant_comparison_distinguishes_legit_hub():
    r = client.get("/api/compare", params={"scenario": "demo_main", "left": "MULE-IND-001", "right": "MERCH-KAV-001"})
    assert r.status_code == 200
    data = r.json()
    assert data["left"]["score"] > data["right"]["score"] + 30.0
    assert data["right"]["level"] == "low"
    assert data["right"]["merchant_reduction"] >= 0.0
    assert len(data["contrast_highlights"]) >= 3


def test_flow_trace_respects_chronology_and_caps():
    r = client.get(
        "/api/accounts/MULE-IND-001",
        params={"scenario": "demo_main", "scope": "shared", "root_tx_id": "TX-HERO-50000"},
    )
    assert r.status_code == 200
    ft = r.json()["flow_trace"]
    assert ft is not None
    assert ft["is_heuristic_estimate"] is True
    assert ft["root_transaction_id"] == "TX-HERO-50000"
    assert ft["root_amount_paise"] == 5000000
    assert len(ft["banks_reached"]) >= 3
    for step in ft["steps"]:
        assert step["estimated_attributed_paise"] <= step["amount_paise"]
        assert step["estimated_attributed_paise"] <= ft["root_amount_paise"]
    assert ft["total_downstream_attributed_paise"] <= ft["root_amount_paise"]


def test_ground_truth_absent_from_normal_apis():
    for path in ["/api/snapshot?scenario=demo_main", "/api/graph?scenario=demo_main", "/api/accounts/MULE-IND-001?scenario=demo_main"]:
        r = client.get(path)
        assert r.status_code == 200
        assert "is_planted_mule" not in r.text


def test_known_evaluation_metrics_math():
    gt = {
        "a1": GroundTruthEntry("t", "a1", True, "p", None),
        "a2": GroundTruthEntry("t", "a2", True, "p", None),
        "a3": GroundTruthEntry("t", "a3", False, "n", None),
        "a4": GroundTruthEntry("t", "a4", False, "n", None),
    }
    scores = {"a1": 80.0, "a2": 40.0, "a3": 70.0, "a4": 10.0}
    m = _compute_metrics("m", "m", "d", scores, gt, {"a3"}, threshold=60.0, at_sec=9999999999, latency_ms=1.0)
    assert m.confusion_matrix.tp == 1
    assert m.confusion_matrix.fn == 1
    assert m.confusion_matrix.fp == 1
    assert m.confusion_matrix.tn == 1
    assert m.precision == 0.5
    assert m.recall == 0.5
    assert m.f1 == 0.5
    assert m.false_positive_rate == 0.5
    assert m.merchant_false_positives == 1


def test_heldout_evaluation_and_benchmark():
    r = client.get("/api/evaluation", params={"dataset": "eval_heldout", "threshold": 55.0})
    assert r.status_code == 200
    ev = r.json()
    assert ev["total_positives"] > 0
    assert ev["total_negatives"] > 0
    assert len(ev["modes"]) == 4
    cb = next(m for m in ev["modes"] if m["mode"] == "cross_bank_graph_aware")
    loc = next(m for m in ev["modes"] if m["mode"] == "local_graph_aware")
    assert cb["recall"] is not None and cb["precision"] is not None
    assert cb["recall"] >= loc["recall"], "Shared cross-bank mode should meet or exceed local recall"
    assert ev["benchmark"] is not None
    assert ev["benchmark"]["account_count"] >= 900


def test_case_export_json_and_csv():
    rj = client.get("/api/cases/MULE-IND-001/export", params={"scenario": "demo_main", "format": "json"})
    assert rj.status_code == 200
    assert rj.json()["assessment"]["account_id"] == "MULE-IND-001"

    rc = client.get("/api/cases/MULE-IND-001/export", params={"scenario": "demo_main", "format": "csv"})
    assert rc.status_code == 200
    assert "TX-HERO-50000" in rc.text


def test_review_note_persistence():
    r = client.post(
        "/api/cases/MULE-IND-001/note?scenario=demo_main",
        json={"status": "flagged", "note": "Escalated for SAR review."},
    )
    assert r.status_code == 200
    detail = client.get("/api/accounts/MULE-IND-001", params={"scenario": "demo_main"}).json()
    assert detail["assessment"]["review_status"] == "flagged"
    assert detail["assessment"]["review_note"] == "Escalated for SAR review."
    # Reset back to open for clean default demo
    client.post("/api/cases/MULE-IND-001/note?scenario=demo_main", json={"status": "open", "note": ""})
