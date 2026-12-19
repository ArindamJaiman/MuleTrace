from __future__ import annotations

import platform
import time
from statistics import median
from typing import Optional

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from .data_store import DataStore
from .features import AccountFeatures, extract_features
from .graph import build_snapshot_graph, neutral_tie_key, parse_iso_utc
from .novelties import compute_cohort_detection_summary
from .policy import (
    OPERATIONAL_HIGH_THRESHOLD,
    OPERATIONAL_MONITOR_THRESHOLD,
    POLICY_VERSION,
    SCORE_EXPERIMENT_DEFAULT_THRESHOLD,
    classify_risk,
)
from .schemas import (
    AblationRow,
    BenchmarkResult,
    ConfusionMatrix,
    EvaluationExample,
    EvaluationResponse,
    MerchantAblationResult,
    MetricsBlock,
)
from .scoring import is_settlement_batched, score_snapshot
from .simulator import BANK_IDS, GroundTruthEntry


def _safe_div(num: float, den: float) -> Optional[float]:
    return round(num / den, 4) if den > 0 else None


def _compute_metrics(
    mode: str,
    label: str,
    description: str,
    scores: dict[str, float],
    indep_families: dict[str, int],
    gt: dict[str, GroundTruthEntry],
    merchant_ids: set[str],
    threshold: float,
    at_sec: int,
    latency_ms: float,
    use_family_gate: bool = False,
    matched_k: Optional[int] = None,
) -> MetricsBlock:
    tp = fp = tn = fn = 0
    merch_fp = 0
    for aid in sorted(gt.keys()):
        entry = gt[aid]
        is_pos = entry.is_planted_mule and (
            entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec
        )
        sc = scores.get(aid, 0.0)
        if use_family_gate:
            pred = classify_risk(
                sc,
                indep_families.get(aid, 0),
                high_threshold=threshold,
                monitor_threshold=OPERATIONAL_MONITOR_THRESHOLD,
                require_multi_family_gate=True,
            ).is_high_alert
        else:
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

    pr_curve: list[dict[str, float]] = []
    for th in (15, 25, 35, 45, 55, 65, 75, 85):
        t_tp = t_fp = t_fn = 0
        for aid in sorted(gt.keys()):
            entry = gt[aid]
            is_pos = entry.is_planted_mule and (
                entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec
            )
            sc = scores.get(aid, 0.0)
            pred = (
                classify_risk(sc, indep_families.get(aid, 0), high_threshold=float(th), require_multi_family_gate=True).is_high_alert
                if use_family_gate
                else sc >= th
            )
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
        # Neutral deterministic tie-breaker hash (never relies on role-coded ID order)
        ranked = sorted(gt.keys(), key=lambda aid: (-scores.get(aid, 0.0), neutral_tie_key(aid)))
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
        policy_type="operational_alert" if use_family_gate else "score_threshold",
        threshold=threshold,
        family_gate_applied=use_family_gate,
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


def _local_rules_baseline_scores(features_by_home: dict[str, AccountFeatures]) -> tuple[dict[str, float], dict[str, int]]:
    """Simple local volume & velocity baseline (no graph context or retail offsets)."""
    scores: dict[str, float] = {}
    fams: dict[str, int] = {}
    for aid in sorted(features_by_home.keys()):
        f = features_by_home[aid]
        vol_pts = min((f.in_amount_paise + f.out_amount_paise) / 14000000.0, 1.0) * 45.0
        tx_pts = min(f.total_tx_count / 26.0, 1.0) * 25.0
        burst_pts = min(max(f.max_total_burst_6h - 1, 0) / 8.0, 1.0) * 30.0
        scores[aid] = round(min(vol_pts + tx_pts + burst_pts, 100.0), 2)
        fams[aid] = (1 if vol_pts >= 15 else 0) + (1 if burst_pts >= 10 else 0)
    return scores, fams


def _local_behavioral_baseline_scores(features_by_home: dict[str, AccountFeatures]) -> tuple[dict[str, float], dict[str, int]]:
    """Stronger bank-only temporal/behavioral baseline (pass-through, bursts, payer diversity,
    retail context offset — NO multi-bank graph structure or cycle/chain propagation)."""
    scores: dict[str, float] = {}
    fams: dict[str, int] = {}
    for aid in sorted(features_by_home.keys()):
        f = features_by_home[aid]
        batched = is_settlement_batched(f)
        pt = 0.0
        if not batched and f.in_count > 0 and f.out_count > 0 and f.out_amount_paise >= 1000000:
            ratio_p = max(0.0, min(1.0, (f.pass_through_ratio - 0.35) / 0.55))
            dwell_p = 1.0 if (f.median_dwell_minutes or 9999) <= 90 else 0.55 if (f.median_dwell_minutes or 9999) <= 240 else 0.2
            pt = 45.0 * (0.5 * ratio_p + 0.5 * dwell_p)
        vel = 0.0
        if f.total_tx_count >= 3:
            if f.age_days <= 90 and f.out_amount_paise >= 2000000:
                vel = 28.0
            elif f.burst_ratio >= 2.2 and f.total_volume_paise >= 2500000:
                vel = 16.0 if batched else 24.0
        conc = 0.0
        if not batched and f.in_count >= 2 and f.out_count >= 2 and (f.max_in_burst_6h >= 3 or f.top_receiver_share >= 0.7):
            conc = 22.0
        offset = 0.0
        if f.unique_senders >= 8 and f.avg_in_paise <= 650000 and f.out_to_in_count_ratio <= 0.30:
            offset = 20.0
        sc = max(0.0, min(100.0, pt + vel + conc - offset))
        scores[aid] = round(sc, 2)
        fams[aid] = (1 if pt >= 12 else 0) + (1 if vel >= 10 else 0) + (1 if conc >= 10 else 0)
    return scores, fams


class EvaluationEngine:
    """Deterministic multi-mode evaluation engine with canonical row ordering."""

    def __init__(self, store: DataStore):
        self.store = store
        self._if_model: Optional[IsolationForest] = None
        self._if_scaler: Optional[StandardScaler] = None
        self._if_score_range: tuple[float, float] = (-0.2, 0.2)
        self._if_fit_ms: float = 0.0
        self._benchmark_cache: Optional[BenchmarkResult] = None

    def _ensure_if_model(self) -> None:
        if self._if_model is not None:
            return
        t0 = time.perf_counter()
        dev_meta = self.store.get_scenario("eval_dev")
        if not dev_meta:
            return
        dev_accs = self.store.get_accounts("eval_dev")
        dev_txs = self.store.get_transactions("eval_dev")
        snap = build_snapshot_graph("eval_dev", dev_accs, dev_txs, dev_meta.end_time, scope="shared")
        feats = extract_features(snap)
        # Canonical sorted order by account_id guarantees 100% cross-process determinism!
        sorted_ids = sorted(feats.keys())
        X = np.array([feats[aid].to_ml_vector() for aid in sorted_ids], dtype=np.float64)
        scaler = StandardScaler()
        Xs = scaler.fit_transform(X)
        model = IsolationForest(n_estimators=160, contamination=0.14, random_state=42)
        model.fit(Xs)
        raw = -model.decision_function(Xs)
        self._if_model = model
        self._if_scaler = scaler
        self._if_score_range = (float(np.percentile(raw, 5)), float(np.percentile(raw, 99.5)))
        self._if_fit_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    def predict_anomaly_scores(self, features: dict[str, AccountFeatures]) -> dict[str, float]:
        self._ensure_if_model()
        if self._if_model is None or self._if_scaler is None or not features:
            return {}
        ids = sorted(features.keys())
        X = np.array([features[aid].to_ml_vector() for aid in ids], dtype=np.float64)
        Xs = self._if_scaler.transform(X)
        raw = -self._if_model.decision_function(Xs)
        lo, hi = self._if_score_range
        span = max(hi - lo, 1e-6)
        return {
            aid: round(max(0.0, min(1.0, (float(val) - lo) / span)) * 100.0, 2)
            for aid, val in zip(ids, raw)
        }

    def _run_dataset_bundle(
        self,
        dataset_id: str,
        score_threshold: float,
    ) -> dict:
        meta = self.store.get_scenario(dataset_id)
        if not meta:
            raise ValueError(f"Unknown dataset: {dataset_id}")
        at = meta.end_time
        at_sec = parse_iso_utc(at)
        accounts = self.store.get_accounts(dataset_id)
        txs = self.store.get_transactions(dataset_id)
        gt = self.store.get_ground_truth_for_eval_only(dataset_id)
        merchant_ids = {aid for aid, a in accounts.items() if a.account_type == "merchant"}

        # Home-bank scopes
        t0 = time.perf_counter()
        home_features: dict[str, AccountFeatures] = {}
        home_graph_scores: dict[str, float] = {}
        home_graph_fams: dict[str, int] = {}
        for bid in BANK_IDS:
            b_snap = build_snapshot_graph(dataset_id, accounts, txs, at, scope=bid)
            b_feats = extract_features(b_snap)
            b_assess = score_snapshot(b_snap, b_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD)
            for aid in sorted(accounts.keys()):
                if accounts[aid].bank_id == bid:
                    if aid in b_feats:
                        home_features[aid] = b_feats[aid]
                    if aid in b_assess:
                        home_graph_scores[aid] = b_assess[aid].score
                        home_graph_fams[aid] = b_assess[aid].independent_families_triggered
        local_graph_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        base_scores, base_fams = _local_rules_baseline_scores(home_features)
        base_ms = (time.perf_counter() - t1) * 1000.0

        t1b = time.perf_counter()
        beh_scores, beh_fams = _local_behavioral_baseline_scores(home_features)
        beh_ms = (time.perf_counter() - t1b) * 1000.0

        # Shared cross-bank graph
        t2 = time.perf_counter()
        shared_snap = build_snapshot_graph(dataset_id, accounts, txs, at, scope="shared")
        shared_feats = extract_features(shared_snap)
        shared_assess = score_snapshot(shared_snap, shared_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD)
        shared_scores = {aid: shared_assess[aid].score for aid in sorted(shared_assess.keys())}
        shared_fams = {aid: shared_assess[aid].independent_families_triggered for aid in sorted(shared_assess.keys())}
        shared_reasons = {aid: shared_assess[aid].reason_codes for aid in sorted(shared_assess.keys())}
        shared_ms = (time.perf_counter() - t2) * 1000.0

        # Isolation Forest (unsupervised, canonically ordered)
        t3 = time.perf_counter()
        if_scores = self.predict_anomaly_scores(shared_feats)
        if_fams = {aid: 2 for aid in if_scores}  # single-score learner has no multi-family gate
        if_ms = (time.perf_counter() - t3) * 1000.0

        matched_k = sum(1 for aid in gt if shared_scores.get(aid, 0.0) >= score_threshold)
        score_modes = [
            _compute_metrics(
                "local_rules_baseline", "Local Rules Baseline",
                "Volume, tx count, and 6h burst rules on home-bank view (no graph or merchant offset).",
                base_scores, base_fams, gt, merchant_ids, 50.0, at_sec, base_ms, False, matched_k,
            ),
            _compute_metrics(
                "local_behavioral_baseline", "Local Behavioral Baseline",
                "Stronger home-bank pass-through, velocity, concentration & retail offset (no multi-bank graph).",
                beh_scores, beh_fams, gt, merchant_ids, score_threshold, at_sec, beh_ms, False, matched_k,
            ),
            _compute_metrics(
                "local_graph_aware", "Local Graph-Aware",
                "Full explainable graph & behavioral engine evaluated strictly on home-bank visibility.",
                home_graph_scores, home_graph_fams, gt, merchant_ids, score_threshold, at_sec, local_graph_ms, False, matched_k,
            ),
            _compute_metrics(
                "cross_bank_graph_aware", "Cross-Bank Graph-Aware",
                "Same explainable engine with shared cross-bank visibility across all four fictional banks.",
                shared_scores, shared_fams, gt, merchant_ids, score_threshold, at_sec, shared_ms, False, matched_k,
            ),
            _compute_metrics(
                "isolation_forest", "Isolation Forest (Experimental)",
                "Unsupervised anomaly model trained on canonically sorted eval_dev features (zero labels).",
                if_scores, if_fams, gt, merchant_ids, 60.0, at_sec, if_ms, False, matched_k,
            ),
        ]

        # Operational alert policy modes (exact production rule: >=65 AND >=2 independent families)
        op_k = sum(
            1 for aid in gt
            if classify_risk(shared_scores.get(aid, 0.0), shared_fams.get(aid, 0), high_threshold=OPERATIONAL_HIGH_THRESHOLD, require_multi_family_gate=True).is_high_alert
        )
        operational_modes = [
            _compute_metrics(
                "local_behavioral_baseline", "Local Behavioral Baseline",
                "Home-bank behavioral baseline with operational cutoff >=65 and >=2 families.",
                beh_scores, beh_fams, gt, merchant_ids, OPERATIONAL_HIGH_THRESHOLD, at_sec, beh_ms, True, op_k,
            ),
            _compute_metrics(
                "local_graph_aware", "Local Graph-Aware",
                "Home-bank graph engine with exact production alert gate (>=65, >=2 families).",
                home_graph_scores, home_graph_fams, gt, merchant_ids, OPERATIONAL_HIGH_THRESHOLD, at_sec, local_graph_ms, True, op_k,
            ),
            _compute_metrics(
                "cross_bank_graph_aware", "Cross-Bank Graph-Aware",
                "Shared cross-bank engine with exact production alert gate (>=65, >=2 families).",
                shared_scores, shared_fams, gt, merchant_ids, OPERATIONAL_HIGH_THRESHOLD, at_sec, shared_ms, True, op_k,
            ),
        ]

        # Feature-family ablations under frozen operational policy (family points zeroed, no recalibration)
        full_op = operational_modes[2]
        ablations: list[AblationRow] = []
        ablation_defs = [
            ("no_cross_bank", "Without Cross-Bank Context", "Zeroes the 10-pt cross-bank layering family.", frozenset({"cross_bank"})),
            ("no_merchant_context", "Without Merchant Context Offset", "Disables up-to-20-pt retail context reduction.", frozenset({"merchant_context"})),
            ("no_pass_through", "Without Pass-Through Family", "Zeroes the 30-pt rapid pass-through family.", frozenset({"pass_through"})),
            ("no_network_structure", "Without Network Structure", "Zeroes multi-hop chains, loops, and hub payout propagation.", frozenset({"network_structure"})),
            ("no_concentration", "Without Concentration / Fan", "Zeroes fan-in/out and narrow funnel signals.", frozenset({"concentration"})),
            ("no_velocity", "Without Velocity / Change", "Zeroes new-account velocity & burst signals.", frozenset({"velocity"})),
        ]
        merchant_ablation: Optional[MerchantAblationResult] = None

        for ab_id, ab_label, ab_desc, disabled in ablation_defs:
            ab_assess = score_snapshot(shared_snap, shared_feats, threshold_high=OPERATIONAL_HIGH_THRESHOLD, disabled_families=disabled)
            ab_sc = {aid: ab_assess[aid].score for aid in sorted(ab_assess.keys())}
            ab_fm = {aid: ab_assess[aid].independent_families_triggered for aid in sorted(ab_assess.keys())}
            bm_m = _compute_metrics(ab_id, ab_label, ab_desc, ab_sc, ab_fm, gt, merchant_ids, OPERATIONAL_HIGH_THRESHOLD, at_sec, 0.0, True, None)
            df1 = round((bm_m.f1 - full_op.f1), 4) if (bm_m.f1 is not None and full_op.f1 is not None) else None
            ablations.append(
                AblationRow(
                    ablation_id=ab_id,
                    label=ab_label,
                    description=ab_desc,
                    precision=bm_m.precision,
                    recall=bm_m.recall,
                    f1=bm_m.f1,
                    merchant_false_positives=bm_m.merchant_false_positives,
                    merchant_total=bm_m.merchant_total,
                    flagged_count=bm_m.flagged_count,
                    delta_f1_vs_full=df1,
                )
            )
            if ab_id == "no_merchant_context":
                merchant_ablation = MerchantAblationResult(
                    dataset_id=dataset_id,
                    seed=meta.seed,
                    policy_version=POLICY_VERSION,
                    threshold=OPERATIONAL_HIGH_THRESHOLD,
                    enabled_precision=full_op.precision,
                    enabled_recall=full_op.recall,
                    enabled_f1=full_op.f1,
                    enabled_merchant_fp=full_op.merchant_false_positives,
                    merchant_total=full_op.merchant_total,
                    enabled_alerts=full_op.flagged_count,
                    disabled_precision=bm_m.precision,
                    disabled_recall=bm_m.recall,
                    disabled_f1=bm_m.f1,
                    disabled_merchant_fp=bm_m.merchant_false_positives,
                    disabled_alerts=bm_m.flagged_count,
                    delta_merchant_fp=bm_m.merchant_false_positives - full_op.merchant_false_positives,
                    delta_f1=df1,
                )

        return {
            "meta": meta,
            "score_modes": score_modes,
            "operational_modes": operational_modes,
            "ablations": ablations,
            "merchant_ablation": merchant_ablation,
            "shared_scores": shared_scores,
            "shared_fams": shared_fams,
            "shared_reasons": shared_reasons,
            "acc_cnt": len(accounts),
            "tx_cnt": len(txs),
            "merch_cnt": len(merchant_ids),
            "gt": gt,
            "at_sec": at_sec,
        }

    def get_benchmark(self, trials: int = 3) -> Optional[BenchmarkResult]:
        if self._benchmark_cache is not None:
            return self._benchmark_cache
        meta = self.store.get_scenario("benchmark_1k")
        if not meta:
            return None
        accs = self.store.get_accounts("benchmark_1k")
        txs = self.store.get_transactions("benchmark_1k")
        timings: list[float] = []
        high_cnt = 0
        for _ in range(max(1, trials)):
            t0 = time.perf_counter()
            snap = build_snapshot_graph("benchmark_1k", accs, txs, meta.end_time, scope="shared")
            feats = extract_features(snap)
            assess = score_snapshot(snap, feats)
            timings.append((time.perf_counter() - t0) * 1000.0)
            high_cnt = sum(1 for a in assess.values() if a.is_high_alert)
        cold_ms = timings[0]
        med_ms = float(median(timings))
        p95_ms = sorted(timings)[-1] if len(timings) < 20 else sorted(timings)[int(0.95 * len(timings))]
        res = BenchmarkResult(
            dataset_id="benchmark_1k",
            account_count=len(accs),
            transaction_count=len(txs),
            trials=len(timings),
            cold_ms=round(cold_ms, 2),
            pipeline_compute_ms=round(med_ms, 2),
            p95_compute_ms=round(p95_ms, 2),
            under_2s_target=(med_ms < 2000.0),
            high_risk_count=high_cnt,
        )
        self._benchmark_cache = res
        return res

    def evaluate(
        self,
        dataset_id: str = "eval_heldout",
        threshold: float = SCORE_EXPERIMENT_DEFAULT_THRESHOLD,
        include_benchmark: bool = True,
        include_detection_timeline: bool = True,
    ) -> EvaluationResponse:
        t_api = time.perf_counter()
        bundle = self._run_dataset_bundle(dataset_id, threshold)
        meta = bundle["meta"]
        gt = bundle["gt"]
        at_sec = bundle["at_sec"]
        accounts = self.store.get_accounts(dataset_id)

        # Concrete FP / FN / TP examples under shared operational policy
        fps: list[EvaluationExample] = []
        fns: list[EvaluationExample] = []
        tps: list[EvaluationExample] = []
        for aid in sorted(gt.keys()):
            entry = gt[aid]
            acc = accounts.get(aid)
            if not acc:
                continue
            is_pos = entry.is_planted_mule and (
                entry.activation_time is None or parse_iso_utc(entry.activation_time) <= at_sec
            )
            sc = bundle["shared_scores"].get(aid, 0.0)
            fm = bundle["shared_fams"].get(aid, 0)
            pred = classify_risk(sc, fm, high_threshold=OPERATIONAL_HIGH_THRESHOLD, require_multi_family_gate=True).is_high_alert
            ex = EvaluationExample(
                account_id=aid,
                display_name=acc.display_name,
                bank_id=acc.bank_id,
                account_type=acc.account_type,
                pattern_id=entry.pattern_id,
                is_planted_mule=is_pos,
                score=sc,
                independent_families=fm,
                predicted_positive=pred,
                reason_codes=bundle["shared_reasons"].get(aid, []),
                classification="TP" if (is_pos and pred) else "FP" if pred else "FN" if is_pos else "TN",
                note=(
                    "Legitimate account triggered >=65 operational alert gate." if (not is_pos and pred)
                    else "Planted mule stayed below operational alert threshold/gate." if (is_pos and not pred)
                    else "Detected coordinated mule account with evidence-backed signals."
                ),
            )
            if ex.classification == "FP":
                fps.append(ex)
            elif ex.classification == "FN":
                fns.append(ex)
            elif ex.classification == "TP":
                tps.append(ex)

        fps.sort(key=lambda e: (-e.score, neutral_tie_key(e.account_id)))
        fns.sort(key=lambda e: (-e.score, neutral_tie_key(e.account_id)))
        tps.sort(key=lambda e: (-e.score, neutral_tie_key(e.account_id)))
        examples = fps[:4] + fns[:4] + tps[:4]

        # Multi-seed + pooled held-out summary across eval_heldout, eval_heldout_b, challenge_blind
        multi_seed: list[dict[str, float | str | int | None]] = []
        pool_tp = pool_fp = pool_tn = pool_fn = pool_mfp = pool_mtot = 0
        for s_id in ("eval_dev", "eval_heldout", "eval_heldout_b", "challenge_blind"):
            s_meta = self.store.get_scenario(s_id)
            if not s_meta:
                continue
            b_s = bundle if s_id == dataset_id else self._run_dataset_bundle(s_id, threshold)
            loc_op = b_s["operational_modes"][1]
            cb_op = b_s["operational_modes"][2]
            cb_55 = b_s["score_modes"][3]
            multi_seed.append({
                "dataset_id": s_id,
                "seed": s_meta.seed,
                "split": "dev" if s_id == "eval_dev" else ("blind_challenge" if s_id == "challenge_blind" else "heldout"),
                "local_op_recall": loc_op.recall,
                "shared_op_precision": cb_op.precision,
                "shared_op_recall": cb_op.recall,
                "shared_op_f1": cb_op.f1,
                "shared_55_f1": cb_55.f1,
                "merchant_fp_shared_op": cb_op.merchant_false_positives,
                "merchant_total": cb_op.merchant_total,
            })
            if s_id != "eval_dev":
                pool_tp += cb_op.confusion_matrix.tp
                pool_fp += cb_op.confusion_matrix.fp
                pool_tn += cb_op.confusion_matrix.tn
                pool_fn += cb_op.confusion_matrix.fn
                pool_mfp += cb_op.merchant_false_positives
                pool_mtot += cb_op.merchant_total

        pp = _safe_div(pool_tp, pool_tp + pool_fp)
        pr = _safe_div(pool_tp, pool_tp + pool_fn)
        pf1 = round(2 * pp * pr / (pp + pr), 4) if (pp and pr and (pp + pr) > 0) else None
        pooled_summary: dict[str, float | int | None] = {
            "cohorts": "eval_heldout + eval_heldout_b + challenge_blind (excludes eval_dev)",
            "tp": pool_tp, "fp": pool_fp, "tn": pool_tn, "fn": pool_fn,
            "precision": pp, "recall": pr, "f1": pf1,
            "merchant_fp": pool_mfp, "merchant_total": pool_mtot,
        }

        det_summary = compute_cohort_detection_summary(self.store, dataset_id, interval_hours=12.0) if include_detection_timeline else None
        benchmark = self.get_benchmark(trials=3) if include_benchmark else None
        cb_score_mode = bundle["score_modes"][3]
        api_ms = (time.perf_counter() - t_api) * 1000.0

        return EvaluationResponse(
            dataset_id=dataset_id,
            seed=meta.seed,
            at=meta.end_time,
            threshold=threshold,
            is_exploratory_threshold=(abs(threshold - SCORE_EXPERIMENT_DEFAULT_THRESHOLD) > 0.01),
            operational_threshold=OPERATIONAL_HIGH_THRESHOLD,
            policy_version=POLICY_VERSION,
            account_count=bundle["acc_cnt"],
            transaction_count=bundle["tx_cnt"],
            total_positives=cb_score_mode.total_positives,
            total_negatives=cb_score_mode.total_negatives,
            merchant_count=bundle["merch_cnt"],
            runtime_info={
                "python": platform.python_version(),
                "platform": f"{platform.system()} {platform.release()}",
                "processor": platform.processor() or "x86_64",
                "if_fit_ms": str(self._if_fit_ms),
                "timing_note": "pipeline_compute_ms isolates graph+feature+scoring; api_response_ms includes ablations, multi-seed, timeline & serialization.",
            },
            api_response_ms=round(api_ms, 2),
            modes=bundle["score_modes"],
            operational_modes=bundle["operational_modes"],
            ablations=bundle["ablations"],
            examples=examples,
            multi_seed_summary=multi_seed,
            pooled_summary=pooled_summary,
            detection_timeline_summary=det_summary,
            merchant_ablation=bundle["merchant_ablation"],
            benchmark=benchmark,
        )
