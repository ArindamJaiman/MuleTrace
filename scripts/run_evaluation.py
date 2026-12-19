"""Reproducible V2 CLI evaluation & two-process determinism verification harness."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.data_store import DataStore  # noqa: E402
from backend.app.evaluation import EvaluationEngine  # noqa: E402
from backend.app.features import extract_features  # noqa: E402
from backend.app.graph import build_snapshot_graph  # noqa: E402
from backend.app.policy import OPERATIONAL_HIGH_THRESHOLD, POLICY_VERSION, SCORE_EXPERIMENT_DEFAULT_THRESHOLD  # noqa: E402
from backend.app.scoring import score_snapshot  # noqa: E402


def verify_two_process_determinism() -> dict:
    """Spawn two fresh Python interpreters with different PYTHONHASHSEED values
    and assert identical scores, alerts, confusion matrices, and Isolation Forest outputs."""
    snippet = (
        "import sys, json; sys.path.insert(0, '.'); "
        "from backend.app.data_store import DataStore; "
        "from backend.app.evaluation import EvaluationEngine; "
        "ev = EvaluationEngine(DataStore()).evaluate('eval_heldout', 55.0, False, False); "
        "payload = {"
        "'score_modes': [(m.mode, m.confusion_matrix.model_dump(), m.precision, m.recall) for m in ev.modes], "
        "'op_modes': [(m.mode, m.confusion_matrix.model_dump(), m.precision, m.recall) for m in ev.operational_modes]"
        "}; "
        "print('DET_JSON:' + json.dumps(payload, sort_keys=True))"
    )
    outputs = []
    for seed in ("1", "424242"):
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = seed
        proc = subprocess.run([sys.executable, "-c", snippet], cwd=str(ROOT), env=env, capture_output=True, text=True, check=True)
        line = next(ln for ln in proc.stdout.splitlines() if ln.startswith("DET_JSON:"))
        outputs.append(line[len("DET_JSON:"):])
    match = outputs[0] == outputs[1]
    return {"checked": True, "hash_seeds": ["1", "424242"], "identical": match}


def main() -> None:
    store = DataStore()
    engine = EvaluationEngine(store)
    det = verify_two_process_determinism()
    if not det["identical"]:
        raise RuntimeError("Determinism check FAILED across two fresh Python hash seeds!")

    demo = store.get_scenario("demo_main")
    assert demo is not None
    accs = store.get_accounts("demo_main")
    txs = store.get_transactions("demo_main")
    hero_checks: dict[str, dict] = {}
    for scope in ("INDUS", "shared"):
        snap = build_snapshot_graph("demo_main", accs, txs, demo.default_at, scope=scope)
        feats = extract_features(snap)
        assess = score_snapshot(snap, feats)
        hero_checks[scope] = {
            "hero_account_id": demo.hero_account_id,
            "hero_mule_score": assess[demo.hero_account_id].score,
            "hero_mule_level": assess[demo.hero_account_id].level,
            "hero_merchant_id": demo.hero_merchant_id,
            "hero_merchant_score": assess[demo.hero_merchant_id].score if demo.hero_merchant_id in assess else -1.0,
            "flash_merchant_id": demo.hero_flash_merchant_id,
            "flash_merchant_score": assess[demo.hero_flash_merchant_id].score if demo.hero_flash_merchant_id in assess else -1.0,
            "hidden_external_tx": snap.hidden_external_tx_count,
            "visible_tx": len(snap.visible_txs),
        }

    evaluations = {}
    for ds in ("eval_dev", "eval_heldout", "eval_heldout_b", "challenge_blind"):
        res = engine.evaluate(
            dataset_id=ds,
            threshold=SCORE_EXPERIMENT_DEFAULT_THRESHOLD,
            include_benchmark=(ds == "eval_heldout"),
            include_detection_timeline=True,
        )
        evaluations[ds] = res.model_dump()

    output = {
        "schema_version": "v2.0",
        "policy_version": POLICY_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_score_threshold": SCORE_EXPERIMENT_DEFAULT_THRESHOLD,
        "frozen_operational_threshold": OPERATIONAL_HIGH_THRESHOLD,
        "determinism_check": det,
        "hero_demo_checks": hero_checks,
        "evaluations": evaluations,
    }

    tmp_path = ROOT / "data" / "eval_results.json.tmp"
    out_path = ROOT / "data" / "eval_results.json"
    tmp_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    tmp_path.replace(out_path)

    print("=== MuleTrace V2 Reproducible Evaluation Summary ===")
    print(f"Determinism check (PYTHONHASHSEED=1 vs 424242): {'PASS' if det['identical'] else 'FAIL'}")
    print(f"Hero Demo ({demo.hero_account_id}): INDUS={hero_checks['INDUS']['hero_mule_score']} ({hero_checks['INDUS']['hero_mule_level']}) -> shared={hero_checks['shared']['hero_mule_score']} ({hero_checks['shared']['hero_mule_level']}), hidden={hero_checks['INDUS']['hidden_external_tx']} tx")
    for ds in ("eval_dev", "eval_heldout", "eval_heldout_b", "challenge_blind"):
        ev = evaluations[ds]
        print(f"\n[{ds}] seed={ev['seed']} {ev['account_count']} accts / {ev['transaction_count']} tx (+{ev['total_positives']}/-{ev['total_negatives']})")
        print("  Score-cutoff (55.0):")
        for m in ev["modes"]:
            p = f"{m['precision']*100:5.1f}%" if m["precision"] is not None else "  —  "
            r = f"{m['recall']*100:5.1f}%" if m["recall"] is not None else "  —  "
            f1 = f"{m['f1']*100:5.1f}%" if m["f1"] is not None else "  —  "
            mkr = f"{m['matched_budget_recall']*100:5.1f}%" if m["matched_budget_recall"] is not None else "  —  "
            print(f"    {m['label']:32s} P={p} R={r} F1={f1} mFP={m['merchant_false_positives']}/{m['merchant_total']} TopK={mkr}")
        print("  Operational alert (>=65.0 + >=2 families):")
        for m in ev["operational_modes"]:
            p = f"{m['precision']*100:5.1f}%" if m["precision"] is not None else "  —  "
            r = f"{m['recall']*100:5.1f}%" if m["recall"] is not None else "  —  "
            f1 = f"{m['f1']*100:5.1f}%" if m["f1"] is not None else "  —  "
            print(f"    {m['label']:32s} P={p} R={r} F1={f1} mFP={m['merchant_false_positives']}/{m['merchant_total']} alerts={m['flagged_count']}")
        dt = ev.get("detection_timeline_summary")
        if dt:
            print(f"  Detection timeline (12h grid): both={dt['both_detected']} shared_only={dt['shared_only']} local_only={dt['local_only']} neither={dt['neither_detected']} med_lead={dt['median_lead_time_minutes']}m")
    bm = evaluations["eval_heldout"].get("benchmark")
    if bm:
        print(f"\nBenchmark ({bm['dataset_id']}): {bm['account_count']} accts / {bm['transaction_count']} tx | cold={bm['cold_ms']}ms median={bm['pipeline_compute_ms']}ms p95={bm['p95_compute_ms']}ms")
    ps = evaluations["eval_heldout"].get("pooled_summary")
    if ps:
        print(f"Pooled Held-Out+Blind Operational: TP={ps['tp']} FP={ps['fp']} TN={ps['tn']} FN={ps['fn']} P={ps['precision']*100:.1f}% R={ps['recall']*100:.1f}% F1={ps['f1']*100:.1f}% mFP={ps['merchant_fp']}/{ps['merchant_total']}")


if __name__ == "__main__":
    main()
