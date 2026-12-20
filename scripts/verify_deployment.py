"""Exercise MuleTrace's live public API without Vercel credentials or local fallback."""

from __future__ import annotations

import argparse
from uuid import uuid4

import httpx


def verify(base_url: str) -> None:
    session = f"verify-{uuid4().hex[:16]}"
    other = f"verify-{uuid4().hex[:16]}"
    with httpx.Client(base_url=base_url.rstrip("/"), timeout=65, headers={"X-Session-Id": session}) as client:
        def get(path, **params):
            response = client.get(path, params=params)
            response.raise_for_status()
            return response.json()

        def post(path, **kwargs):
            response = client.post(path, **kwargs)
            response.raise_for_status()
            return response.json()

        root = client.get("/")
        root.raise_for_status()
        assert "MuleTrace" in root.text
        health = get("/api/health")
        assert health["status"] == "ok" and health["scenarios_loaded"] == 6
        meta = next(s for s in get("/api/scenarios") if s["scenario_id"] == "demo_main")
        hero, merchant = meta["hero_account_id"], meta["hero_merchant_id"]
        scenario = meta["scenario_id"]
        at = meta["default_at"]
        print("PASS: Public HTML, API health, six live scenarios")

        local = get(f"/api/accounts/{hero}", scenario=scenario, scope="INDUS", at=at)
        shared = get(f"/api/accounts/{hero}", scenario=scenario, scope="shared", at=at)
        assert local["assessment"]["scope"] == "INDUS" and "scope_comparison" not in local
        assert local["assessment"]["score"] == 62.5 and shared["assessment"]["score"] == 88.07
        assert get("/api/snapshot", scenario=scenario, scope="INDUS", at=at)["scope"] == "INDUS"
        assert client.get("/api/snapshot", params={"at": "invalid"}).status_code == 400
        print("PASS: Scoped snapshot, concealed shared score, input validation")

        graph = get("/api/graph", scenario=scenario, scope="shared", focus=hero, bank="INDUS", min_score=65)
        for node in graph["nodes"]:
            if not node["is_context_only"]:
                assert node["bank_id"] == "INDUS" and node["score"] >= 65
        assert any(row["account_id"] == merchant for row in get("/api/accounts/search", q="BazaarMart", scenario=scenario, scope="shared"))
        one = get("/api/graph", scenario=scenario, scope="INDUS")
        two = get("/api/graph", scenario=scenario, scope="INDUS,SOVRN")
        assert two["total_graph_edges"] >= one["total_graph_edges"]
        print("PASS: Graph focus, filter, search, partial collaboration")

        rev = get("/api/reveal", account_id=hero, scenario=scenario, at=at, from_scope="INDUS", to_scope="shared")
        assert rev["reconciliation_error"] == 0 and rev["newly_visible_tx_count"] == 685
        assert abs(rev["score_delta"] - 25.57) < 0.001
        print("PASS: Cross-Bank Evidence Reveal — 62.5 to 88.07, +685 transfers")

        root_tx = get(f"/api/accounts/{hero}", scenario=scenario, at=at, scope="shared", root_tx_id=meta["hero_tx_id"])
        assert root_tx["flow_trace"]["conservation_delta_paise"] == 0
        assert client.get(f"/api/accounts/{merchant}", params={"scenario": scenario, "root_tx_id": meta["hero_tx_id"]}).status_code == 400
        timeline = get("/api/timeline/detection", account_id=hero, scenario=scenario, at=at)
        earliest = get("/api/timeline/detection", account_id=hero, scenario=scenario, at=meta["start_time"])
        assert timeline["horizon_end"] == at and earliest["status"] == "neither_detected"
        assert all(point["at"] <= earliest["horizon_end"] for point in earliest["points"])
        print("PASS: Conserved money-flow trace and cutoff-aware Detection Timeline")

        compare = get("/api/compare", scenario=scenario, at=at, scope="shared", left=hero, right=merchant)
        assert compare["left"]["score"] > compare["right"]["score"]
        pairs = get("/api/challenge/pairs")
        assert len(pairs) >= 3
        pair = get(f"/api/challenge/pairs/{pairs[0]['pair_id']}")
        assert "display_name" not in pair["left"] and "is_planted_mule" not in pair["left"]
        revealed = post(f"/api/challenge/pairs/{pairs[0]['pair_id']}/reveal", params={"chosen_account_id": pair["left"]["account_id"]})
        assert "left_is_planted_mule" in revealed
        post("/api/challenge/reset")
        print("PASS: Merchant comparison, blinded challenge, label reveal and reset")

        packet = post(f"/api/packets/{hero}", json={"scenario": scenario, "at": at, "source_scope": "INDUS", "recipient_bank": "SOVRN", "include_amounts": False})["packet"]
        assert packet["account_token"].startswith("TOK-") and len(packet["integrity_sha256"]) == 64
        assert all("amount_paise" not in tx for tx in packet["disclosed_tx_refs"])
        expanded = post(f"/api/packets/{hero}", json={"scenario": scenario, "at": at, "source_scope": "shared", "recipient_bank": "SOVRN", "include_amounts": True, "include_expanded_paths": True})["packet"]
        assert any("amount_paise" in tx for tx in expanded["disclosed_tx_refs"])
        assert expanded["collaboration_derived"] and expanded["integrity_sha256"] != packet["integrity_sha256"]
        print("PASS: Scoped Evidence Packet, default omissions, opt-in details, integrity digest")

        try:
            post(f"/api/cases/{hero}/note", params={"scenario": scenario}, json={"status": "flagged", "note": "Synthetic deployment verification"})
            review = get(f"/api/accounts/{hero}", scenario=scenario, scope="shared", at=at)["assessment"]
            independent = client.get(f"/api/accounts/{hero}", params={"scenario": scenario, "scope": "shared", "at": at}, headers={"X-Session-Id": other})
            independent.raise_for_status()
            assert review["review_status"] == "flagged" and independent.json()["assessment"]["review_status"] == "open"
        finally:
            post("/api/cases/reset-notes", params={"scenario": scenario})
        for fmt in ("json", "csv"):
            exported = client.get(f"/api/cases/{hero}/export", params={"scenario": scenario, "scope": "shared", "at": at, "format": fmt})
            exported.raise_for_status()
            assert "attachment" in exported.headers["content-disposition"] and len(exported.content) > 500
        print("PASS: Session-isolated review, reset and JSON/CSV exports")

        ev = get("/api/evaluation", dataset="eval_heldout", threshold=55)
        pooled = ev["pooled_summary"]
        assert (pooled["tp"], pooled["fp"], pooled["tn"], pooled["fn"]) == (99, 10, 686, 15)
        assert pooled["merchant_fp"] == 1 and pooled["merchant_total"] == 72
        print(f"PASS: Evaluation Lab — pooled precision {pooled['precision']:.1%}, recall {pooled['recall']:.1%}, F1 {pooled['f1']:.1%}")
        print("ALL 9 LIVE API CHECK GROUPS PASSED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    verify(parser.parse_args().url)
