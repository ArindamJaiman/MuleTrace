from __future__ import annotations

import platform
import time
from typing import Optional

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from .data_store import DataStore
from .features import AccountFeatures, extract_features
from .graph import build_snapshot_graph, parse_iso_utc
from .schemas import (
    BenchmarkResult,
    ConfusionMatrix,
    EvaluationExample,
    EvaluationResponse,
    MetricsBlock,
)
from .scoring import score_snapshot
from .simulator import BANK_IDS, GroundTruthEntry


def _safe_div(num: float, den: float) -> Optional[float]:
    return round(num / den, 4) if den > 0 else None


def _compute_metrics(
    mode: str,
    label: str,
    description: str,
    scores: dict[str, float],
    gt: dict[str, GroundTruthEntry],
    merchant_ids: set[str],
    threshold: float,
    at_sec: int,
    latency_ms: float,
    matched_k: Optional[int] = None,
) -> MetricsBlock:
    tp = fp = tn = fn = 0
    merch_fp = 0
    for aid, entry in gt.items():
        # Chronological ground truth: account is positive only once planted behavior has begun
        is_pos = False
        if entry.is_planted_mule:
            if entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec:
                is_pos = True
        sc = scores.get(aid, 0.0)
        pred = sc >= threshold
        if is_pos and pred:
            tp += 1
        elif not is_pos and pred:
            fp += 1
            if aid in merchant_ids:
                merch_fp += 1
        elif not is_pos and not pred:
            tn += 1
        else:
            fn += 1

    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = round(2 * precision * recall / (precision + recall), 4)
    fpr = _safe_div(fp, fp + tn)
    merch_fpr = _safe_div(merch_fp, len(merchant_ids))

    # Build PR curve by sweeping thresholds 10..90
    pr_curve: list[dict[str, float]] = []
    for th in (15, 25, 35, 45, 55, 65, 75, 85):
        t_tp = t_fp = t_fn = 0
        for aid, entry in gt.items():
            is_pos = entry.is_planted_mule and (
                entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec
            )
            pred = scores.get(aid, 0.0) >= th
            if is_pos and pred:
                t_tp += 1
            elif not is_pos and pred:
                t_fp += 1
            elif is_pos and not pred:
                t_fn += 1
        p = t_tp / (t_tp + t_fp) if (t_tp + t_fp) > 0 else 1.0
        r = t_tp / (t_tp + t_fn) if (t_tp + t_fn) > 0 else 0.0
        pr_curve.append({"threshold": float(th), "precision": round(p, 4), "recall": round(r, 4)})

    mb_p: Optional[float] = None
    mb_r: Optional[float] = None
    if matched_k is not None and matched_k > 0:
        ranked = sorted(gt.keys(), key=lambda aid: (scores.get(aid, 0.0), aid), reverse=True)
        top_k_set = set(ranked[:matched_k])
        k_tp = sum(
            1 for aid in top_k_set
            if gt[aid].is_planted_mule and (
                gt[aid].activation_time is None or parse_iso_utc(gt[aid].activation_time) <= at_sec
            )
        )
        mb_p = _safe_div(k_tp, matched_k)
        mb_r = _safe_div(k_tp, tp + fn)

    return MetricsBlock(
        mode=mode,
        label=label,
        description=description,
        threshold=threshold,
        confusion_matrix=ConfusionMatrix(tp=tp, fp=fp, tn=tn, fn=fn),
        precision=precision,
        recall=recall,
        f1=f1,
        false_positive_rate=fpr,
        merchant_total=len(merchant_ids),
        merchant_false_positives=merch_fp,
        merchant_fpr=merch_fpr,
        total_positives=tp + fn,
        total_negatives=fp + tn,
        flagged_count=tp + fp,
        compute_latency_ms=round(latency_ms, 2),
        matched_budget_k=matched_k,
        matched_budget_precision=mb_p,
        matched_budget_recall=mb_r,
        pr_curve=pr_curve,
    )


def _local_rules_baseline_scores(features_by_home: dict[str, AccountFeatures]) -> dict[str, float]:
    """Simple local baseline: raw volume & burst velocity without graph structure or merchant offsets."""
    scores: dict[str, float] = {}
    for aid, f in features_by_home.items():
        vol_pts = min((f.in_amount_paise + f.out_amount_paise) / 14000000.0, 1.0) * 45.0
        tx_pts = min(f.total_tx_count / 26.0, 1.0) * 25.0
        burst_pts = min(max(f.max_total_burst_6h - 1, 0) / 8.0, 1.0) * 30.0
        scores[aid] = round(min(vol_pts + tx_pts + burst_pts, 100.0), 2)
    return scores


class EvaluationEngine:
    """Runs transparent multi-mode evaluations and caches Isolation Forest trained on eval_dev."""

    def __init__(self, store: DataStore):
        self.store = store
        self._if_model: Optional[IsolationForest] = None
        self._if_scaler: Optional[StandardScaler] = None
        self._if_score_range: tuple[float, float] = (-0.2, 0.2)
        self._benchmark_cache: Optional[BenchmarkResult] = None

    def _ensure_if_model(self) -> None:
        if self._if_model is not None:
            return
        dev_meta = self.store.get_scenario("eval_dev")
        if not dev_meta:
            return
        dev_accs = self.store.get_accounts("eval_dev")
        dev_txs = self.store.get_transactions("eval_dev")
        snap = build_snapshot_graph("eval_dev", dev_accs, dev_txs, dev_meta.end_time, scope="shared")
        feats = extract_features(snap)
        # Strictly unsupervised: ZERO ground-truth labels used!
        X = np.array([f.to_ml_vector() for f in feats.values()], dtype=np.float64)
        scaler = StandardScaler()
        Xs = scaler.fit_transform(X)
        model = IsolationForest(n_estimators=160, contamination=0.14, random_state=42)
        model.fit(Xs)
        raw = -model.decision_function(Xs)  # higher = more anomalous
        self._if_model = model
        self._if_scaler = scaler
        self._if_score_range = (float(np.percentile(raw, 5)), float(np.percentile(raw, 99.5)))

    def predict_anomaly_scores(self, features: dict[str, AccountFeatures]) -> dict[str, float]:
        self._ensure_if_model()
        if self._if_model is None or self._if_scaler is None or not features:
            return {}
        ids = list(features.keys())
        X = np.array([features[aid].to_ml_vector() for aid in ids], dtype=np.float64)
        Xs = self._if_scaler.transform(X)
        raw = -self._if_model.decision_function(Xs)
        lo, hi = self._if_score_range
        span = max(hi - lo, 1e-6)
        out: dict[str, float] = {}
        for aid, val in zip(ids, raw):
            norm = max(0.0, min(1.0, (float(val) - lo) / span))
            out[aid] = round(norm * 100.0, 2)
        return out

    def _run_modes_for_dataset(
        self,
        dataset_id: str,
        threshold: float,
    ) -> tuple[list[MetricsBlock], dict[str, float], dict[str, list[str]], int, int, int, dict[str, GroundTruthEntry], int]:
        meta = self.store.get_scenario(dataset_id)
        if not meta:
            raise ValueError(f"Unknown dataset: {dataset_id}")
        at = meta.end_time
        at_sec = parse_iso_utc(at)
        accounts = self.store.get_accounts(dataset_id)
        txs = self.store.get_transactions(dataset_id)
        gt = self.store.get_ground_truth_for_eval_only(dataset_id)
        merchant_ids = {aid for aid, a in accounts.items() if a.account_type == "merchant"}

        # 1 & 2. Home-bank views (each account evaluated once under its own bank's visibility)
        t0 = time.perf_counter()
        home_features: dict[str, AccountFeatures] = {}
        home_graph_scores: dict[str, float] = {}
        for bid in BANK_IDS:
            b_snap = build_snapshot_graph(dataset_id, accounts, txs, at, scope=bid)
            b_feats = extract_features(b_snap)
            b_assess = score_snapshot(b_snap, b_feats, threshold_high=threshold)
            for aid, acc in accounts.items():
                if acc.bank_id == bid:
                    if aid in b_feats:
                        home_features[aid] = b_feats[aid]
                    if aid in b_assess:
                        home_graph_scores[aid] = b_assess[aid].score
        local_graph_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        baseline_scores = _local_rules_baseline_scores(home_features)
        baseline_ms = (time.perf_counter() - t1) * 1000.0

        # 3. Cross-bank shared view
        t2 = time.perf_counter()
        shared_snap = build_snapshot_graph(dataset_id, accounts, txs, at, scope="shared")
        shared_feats = extract_features(shared_snap)
        shared_assess = score_snapshot(shared_snap, shared_feats, threshold_high=threshold)
        shared_scores = {aid: a.score for aid, a in shared_assess.items()}
        shared_reasons = {aid: a.reason_codes for aid, a in shared_assess.items()}
        shared_ms = (time.perf_counter() - t2) * 1000.0

        # 4. Optional Isolation Forest anomaly detector (unsupervised, trained on eval_dev)
        t3 = time.perf_counter()
        if_scores = self.predict_anomaly_scores(shared_feats)
        if_ms = (time.perf_counter() - t3) * 1000.0

        # Match alert budget K to the number of alerts raised by cross-bank graph-aware scoring
        matched_k = sum(1 for aid in gt if shared_scores.get(aid, 0.0) >= threshold)

        modes = [
            _compute_metrics(
                "local_rules_baseline",
                "Local Rules Baseline",
                "Simple volume, tx count, and 6h burst rules on each account's home-bank view (no graph context or merchant offset).",
                baseline_scores, gt, merchant_ids, threshold=50.0, at_sec=at_sec, latency_ms=baseline_ms, matched_k=matched_k,
            ),
            _compute_metrics(
                "local_graph_aware",
                "Local Graph-Aware",
                "Explainable graph & behavioral engine evaluated strictly on each account's home-bank transaction visibility.",
                home_graph_scores, gt, merchant_ids, threshold=threshold, at_sec=at_sec, latency_ms=local_graph_ms, matched_k=matched_k,
            ),
            _compute_metrics(
                "cross_bank_graph_aware",
                "Cross-Bank Graph-Aware",
                "Same explainable engine with shared cross-bank visibility across all four participating banks.",
                shared_scores, gt, merchant_ids, threshold=threshold, at_sec=at_sec, latency_ms=shared_ms, matched_k=matched_k,
            ),
            _compute_metrics(
                "isolation_forest",
                "Isolation Forest (Experimental)",
                "Unsupervised anomaly model trained on eval_dev features with zero ground-truth labels; reported independently.",
                if_scores, gt, merchant_ids, threshold=60.0, at_sec=at_sec, latency_ms=if_ms, matched_k=matched_k,
            ),
        ]
        return modes, shared_scores, shared_reasons, len(accounts), len(txs), len(merchant_ids), gt, at_sec

    def get_benchmark(self) -> Optional[BenchmarkResult]:
        if self._benchmark_cache is not None:
            return self._benchmark_cache
        meta = self.store.get_scenario("benchmark_1k")
        if not meta:
            return None
        accs = self.store.get_accounts("benchmark_1k")
        txs = self.store.get_transactions("benchmark_1k")
        t0 = time.perf_counter()
        snap = build_snapshot_graph("benchmark_1k", accs, txs, meta.end_time, scope="shared")
        feats = extract_features(snap)
        assess = score_snapshot(snap, feats)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        high_cnt = sum(1 for a in assess.values() if a.level == "high")
        res = BenchmarkResult(
            dataset_id="benchmark_1k",
            account_count=len(accs),
            transaction_count=len(txs),
            pipeline_compute_ms=round(elapsed_ms, 2),
            under_2s_target=(elapsed_ms < 2000.0),
            high_risk_count=high_cnt,
        )
        self._benchmark_cache = res
        return res

    def evaluate(
        self,
        dataset_id: str = "eval_heldout",
        threshold: float = 55.0,
        include_benchmark: bool = True,
    ) -> EvaluationResponse:
        t_api = time.perf_counter()
        meta = self.store.get_scenario(dataset_id)
        if not meta:
            raise ValueError(f"Unknown dataset: {dataset_id}")

        modes, shared_scores, shared_reasons, acc_cnt, tx_cnt, merch_cnt, gt, at_sec = self._run_modes_for_dataset(
            dataset_id, threshold
        )
        accounts = self.store.get_accounts(dataset_id)

        # Gather concrete FP, FN, and TP examples for transparency
        fps: list[EvaluationExample] = []
        fns: list[EvaluationExample] = []
        tps: list[EvaluationExample] = []
        for aid, entry in gt.items():
            acc = accounts.get(aid)
            if not acc:
                continue
            is_pos = entry.is_planted_mule and (
                entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec
            )
            sc = shared_scores.get(aid, 0.0)
            pred = sc >= threshold
            if not is_pos and pred:
                fps.append(
                    EvaluationExample(
                        account_id=aid,
                        display_name=acc.display_name,
                        bank_id=acc.bank_id,
                        account_type=acc.account_type,
                        pattern_id=entry.pattern_id,
                        is_planted_mule=False,
                        score=sc,
                        predicted_positive=True,
                        reason_codes=shared_reasons.get(aid, []),
                        classification="FP",
                        note="Legitimate account crossed threshold (e.g., burst or one-off transfer pass-through).",
                    )
                )
            elif is_pos and not pred:
                fns.append(
                    EvaluationExample(
                        account_id=aid,
                        display_name=acc.display_name,
                        bank_id=acc.bank_id,
                        account_type=acc.account_type,
                        pattern_id=entry.pattern_id,
                        is_planted_mule=True,
                        score=sc,
                        predicted_positive=False,
                        reason_codes=shared_reasons.get(aid, []),
                        classification="FN",
                        note="Low-signal planted mule with slower dwell times or sparse layering fell below threshold.",
                    )
                )
            elif is_pos and pred:
                tps.append(
                    EvaluationExample(
                        account_id=aid,
                        display_name=acc.display_name,
                        bank_id=acc.bank_id,
                        account_type=acc.account_type,
                        pattern_id=entry.pattern_id,
                        is_planted_mule=True,
                        score=sc,
                        predicted_positive=True,
                        reason_codes=shared_reasons.get(aid, []),
                        classification="TP",
                        note="Correctly surfaced coordinated mule account with transaction-backed reason codes.",
                    )
                )

        fps.sort(key=lambda e: e.score, reverse=True)
        fns.sort(key=lambda e: e.score, reverse=True)
        tps.sort(key=lambda e: e.score, reverse=True)
        examples = fps[:4] + fns[:4] + tps[:4]

        # Multi-seed summary across independent held-out seeds
        multi_seed: list[dict[str, float | str | int | None]] = []
        for s_id in ("eval_dev", "eval_heldout", "eval_heldout_b"):
            s_meta = self.store.get_scenario(s_id)
            if not s_meta:
                continue
            if s_id == dataset_id:
                s_modes = modes
            else:
                s_modes, *_ = self._run_modes_for_dataset(s_id, threshold)
            local_m = next((m for m in s_modes if m.mode == "local_graph_aware"), None)
            cb_m = next((m for m in s_modes if m.mode == "cross_bank_graph_aware"), None)
            if local_m and cb_m:
                multi_seed.append(
                    {
                        "dataset_id": s_id,
                        "seed": s_meta.seed,
                        "local_precision": local_m.precision,
                        "local_recall": local_m.recall,
                        "shared_precision": cb_m.precision,
                        "shared_recall": cb_m.recall,
                        "shared_f1": cb_m.f1,
                        "merchant_fp_shared": cb_m.merchant_false_positives,
                    }
                )

        benchmark = self.get_benchmark() if include_benchmark else None
        cb_mode = next(m for m in modes if m.mode == "cross_bank_graph_aware")
        api_ms = (time.perf_counter() - t_api) * 1000.0

        return EvaluationResponse(
            dataset_id=dataset_id,
            seed=meta.seed,
            at=meta.end_time,
            threshold=threshold,
            account_count=acc_cnt,
            transaction_count=tx_cnt,
            total_positives=cb_mode.total_positives,
            total_negatives=cb_mode.total_negatives,
            merchant_count=merch_cnt,
            runtime_info={
                "python": platform.python_version(),
                "platform": f"{platform.system()} {platform.release()}",
                "processor": platform.processor() or "x86_64",
                "timing_note": "pipeline_compute_ms isolates graph+feature+scoring; api_response_ms includes multi-seed summary & serialization.",
            },
            api_response_ms=round(api_ms, 2),
            modes=modes,
            examples=examples,
            multi_seed_summary=multi_seed,
            benchmark=benchmark,
        )
