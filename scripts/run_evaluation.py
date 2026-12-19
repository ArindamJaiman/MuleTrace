"""Reproducible CLI evaluation harness for MuleTrace (FIN06).

Runs the development, held-out, multi-seed, and 1K-account scale benchmarks
without touching normal investigation APIs, exports structured JSON to
data/eval_results.json, and prints a formatted summary table.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.data_store import DataStore  # noqa: E402
from backend.app.evaluation import EvaluationEngine  # noqa: E402
from backend.app.features import extract_features  # noqa: E402
from backend.app.graph import build_snapshot_graph  # noqa: E402
from backend.app.scoring import score_snapshot  # noqa: E402


def main() -> None:
    threshold = 55.0
    store = DataStore()
    engine = EvaluationEngine(store)

    # 1. Verify hero demo scenario visibility lift & merchant behavior
    demo = store.get_scenario("demo_main")
    assert demo is not None
    accs = store.get_accounts("demo_main")
    txs = store.get_transactions("demo_main")

    hero_checks: dict[str, dict[str, float | str]] = {}
    for scope in ("INDUS", "shared"):
        snap = build_snapshot_graph("demo_main", accs, txs, demo.default_at, scope=scope)
        feats = extract_features(snap)
        assess = score_snapshot(snap, feats)
        hero_checks[scope] = {
            "hero_mule_score": assess["MULE-IND-001"].score,
            "hero_mule_level": assess["MULE-IND-001"].level,
            "hero_merchant_score": assess["MERCH-KAV-001"].score if "MERCH-KAV-001" in assess else -1.0,
            "flash_merchant_score": assess["MERCH-IND-004"].score if "MERCH-IND-004" in assess else -1.0,
            "hidden_external_tx": snap.hidden_external_tx_count,
            "visible_tx": len(snap.visible_txs),
        }

    # 2. Evaluate all three seeds at frozen threshold (55.0)
    evaluations = {}
    for ds in ("eval_dev", "eval_heldout", "eval_heldout_b"):
        res = engine.evaluate(dataset_id=ds, threshold=threshold, include_benchmark=(ds == "eval_heldout"))
        evaluations[ds] = res.model_dump()

    output = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_threshold": threshold,
        "hero_demo_checks": hero_checks,
        "evaluations": evaluations,
    }

    out_path = ROOT / "data" / "eval_results.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")

    print("=== MuleTrace Reproducible Evaluation Summary ===")
    print(f"Saved: {out_path}")
    print(f"Frozen threshold: {threshold} (calibrated on eval_dev)")
    print("\nHero Demo (demo_main):")
    for sc, vals in hero_checks.items():
        print(
            f"  scope={sc:6s} | MULE-IND-001={vals['hero_mule_score']} ({vals['hero_mule_level']}) "
            f"| MERCH-KAV-001={vals['hero_merchant_score']} | MERCH-IND-004={vals['flash_merchant_score']} "
            f"| hidden_tx={vals['hidden_external_tx']}"
        )

    for ds, ev in evaluations.items():
        print(f"\nDataset: {ds} (seed={ev['seed']}, {ev['account_count']} accts, {ev['transaction_count']} tx, +{ev['total_positives']}/-{ev['total_negatives']})")
        print(f"  {'Mode':32s} {'P':>7s} {'R':>7s} {'F1':>7s} {'FPR':>7s} {'MerchFP':>8s} {'TopK-R':>8s} {'ms':>8s}")
        for m in ev["modes"]:
            p = f"{m['precision']*100:6.1f}%" if m["precision"] is not None else "   —   "
            r = f"{m['recall']*100:6.1f}%" if m["recall"] is not None else "   —   "
            f1 = f"{m['f1']*100:6.1f}%" if m["f1"] is not None else "   —   "
            fpr = f"{m['false_positive_rate']*100:6.1f}%" if m["false_positive_rate"] is not None else "   —   "
            mfp = f"{m['merchant_false_positives']}/{m['merchant_total']}"
            mkr = f"{m['matched_budget_recall']*100:6.1f}%" if m["matched_budget_recall"] is not None else "   —   "
            print(f"  {m['label']:32s} {p} {r} {f1} {fpr} {mfp:>8s} {mkr} {m['compute_latency_ms']:7.1f}ms")

    bm = evaluations["eval_heldout"].get("benchmark")
    if bm:
        print(
            f"\nScale Benchmark ({bm['dataset_id']}): {bm['account_count']} accounts, "
            f"{bm['transaction_count']} tx, {bm['pipeline_compute_ms']:.2f} ms "
            f"(under_2s_target={bm['under_2s_target']})"
        )


if __name__ == "__main__":
    main()
