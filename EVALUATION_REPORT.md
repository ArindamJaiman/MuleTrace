# EVALUATION REPORT (V2) — MuleTrace (`FIN06` · HACKDAY 2.0)

**Audit Timestamp:** `2026-12-19T20:15+05:30` (IST)  
**Build Cutoff:** `2026-12-20T10:00+05:30` (IST) · **Submission Close:** `2026-12-20T11:00+05:30` (IST)  
**Authoritative Artifact:** `data/eval_results.json` (schema `v2.0`, policy `v2.0`)  
**Historical V1 Archive:** `data/eval_results_v1_historical.json`

---

## 1. Audit Gap Resolution Matrix (`GAP_ANALYSIS.md` → V2)

| Priority | Gap Identified in V1 Audit | V2 Resolution & Verification |
|---|---|---|
| **P0** | Bank-only `account_detail` leaked shared score (`88.07`) & invisible accounts returned profiles | **RESOLVED:** `GET /api/accounts/{id}` strictly returns 404 for invisible accounts and omits `scope_comparison`/shared data; explicit collaboration comparison lives exclusively in `GET /api/reveal`. Verified by `test_strict_bank_visibility_and_no_shared_leak` & Playwright. |
| **P0** | Focused graph bypassed `bank` and `min_score` filters | **RESOLVED:** `extract_focused_neighborhood` applies filters uniformly in focused & overview modes, flags context anchors as `is_context_only`, and adds `/api/accounts/search` for off-screen lookup. Verified by `test_graph_filters_respected_in_focus_mode_and_search`. |
| **P0** | `at=invalid` raised unhandled `ValueError` (HTTP 500) | **RESOLVED:** Centralized `backend/app/validation.py` enforces timezone-aware ISO-8601 UTC bounds, scopes, bank filters, safe IDs, and session IDs → structured 400/404/422. Verified by `test_validation_rejects_malformed_inputs_without_500`. |
| **P0** | Merchant accepted unrelated `TX-HERO-50000`; missing/future roots silently fell back | **RESOLVED:** Explicit `root_tx_id` strictly validated for visibility, cutoff, and account ownership (`400`/`404`). Verified by `test_root_transaction_ownership_and_temporal_validation`. |
| **P0** | `trace_money_flow` queue-per-arrival skipped repeated edges & lacked conservation | **RESOLVED:** Rewritten as a single globally time-ordered integer parcel ledger (`conservation_delta_paise == 0`, strict no-zero-minute relay, handles splits, convergence, loops, repeated edges). Verified by `test_chronological_flow_ledger_conservation_and_convergence`. |
| **P0** | Operational high-risk gate (`≥65 + ≥2 fam`) differed from eval cutoff (`55` no gate) | **RESOLVED:** Single shared `backend/app/policy.py::classify_risk` used by both runtime scoring & evaluation; Evaluation Lab exposes **both** `Operational (≥65 + ≥2 fam)` and `Score Cutoff (slider)`. Verified by `test_shared_operational_policy_gate`. |
| **P0** | Isolation Forest nondeterminism across hash seeds; role-coded IDs (`MULE-`, `MERCH-`) | **RESOLVED:** Canonical sorted iteration everywhere + sorted IF training matrix + opaque role-free IDs (`MT-I-5816`, etc.) + neutral SHA-256 tie-breaking. **Two-process determinism (`PYTHONHASHSEED=1` vs `424242`): PASS!** |
| **P0** | GitHub remote, team fields, Docker smoke test | **Team confirmed:** Team Caffeine, Arindam Jaiman. Public repository destination `ArindamJaiman/MuleTrace` confirmed. Docker engine unavailable; local production run verified. |
| **P1** | Overlapping blind challenge cohort beyond single generator | **RESOLVED:** Added independent `challenge_blind` (`seed 314159`) with new sparse merchants, rapid-settlement flash sales, concentrated B2B wholesale, aged mules & merchant-fronted loops. |
| **P1** | Stronger behavioral local baseline + feature ablations | **RESOLVED:** Added `local_behavioral_baseline` + 6 zeroed feature-family ablations under frozen operational policy. |
| **P1** | Automated E2E browser suite | **RESOLVED:** `scripts/capture_screenshots.py` executes **13 Playwright checks** across all views, reveal, alternate-scope concealment, swimlanes, timeline, packet preview/download, blind lab, evaluation, narrow viewport and two-session isolation — **0 console errors**. |
| **P1** | Overlapping graph labels / dense layout | **RESOLVED:** Default `40`-node cap, key-node-only labeling, **Bank Swimlanes** horizontal layout mode, dashed teal newly revealed edges. |
| **P1** | Shared reviewer notes & mutable cached assessments | **RESOLVED:** Immutable cached assessments (`attach_session_notes` copy-on-read) + `session_analyst_notes` keyed by `(session_id, scenario_id, account_id)`. Verified by pytest & Playwright. |
| **P2** | 1.13 MB monolithic JS bundle & remote Google Fonts | **RESOLVED:** `React.lazy` + `Suspense` reduced initial chunk **`1,130.77 kB → 596.58 kB` (`171.24 kB` gzip)**; Google Fonts removed → **zero offline console errors**. |

---

## 2. Four Signature Novelties — Acceptance Summary

| Novelty | Endpoint / View | Key Verified Result |
|---|---|---|
| **A. Cross-Bank Evidence Reveal** | `GET /api/reveal` · Network Explorer | `MT-I-5816`: `INDUS` **`62.5`** → `shared` **`88.07`** (**`+25.57`**), `+685 tx`, `+25 accts`, `clip_adj=0.00`, **`reconciliation_error=0`**. Partial bank subsets verified (`INDUS,SOVRN`). |
| **B. Early Detection Timeline** | `GET /api/timeline/detection` · Case & Eval | Frozen policy `v2.0` (`≥65 + ≥2 fam`): on `eval_heldout` (12h grid), `19` both, **`19` shared-only**, `0` local-only, `8` neither (never coerced). On `challenge_blind`: `15` both, **`10` shared-only**. |
| **C. Blind Merchant Challenge Lab** | `/api/challenge/*` · Merchant Lab | 4 volume-matched pairs from independent `challenge_blind` (`314159`), names/types/labels concealed until decision, live merchant-context ablation toggle, session-scoped reset. |
| **D. Minimal Collaborative Evidence Packet** | `POST /api/packets/{id}` · Case Detail | Field-allowlisted JSON stripping names, notes, unrelated accounts & opt-in amounts by default, `TOK-*` pseudonym, recipient resolvability count, canonical SHA-256 checksum demo. |

---

## 3. Verbatim V2 Benchmark Metrics (`data/eval_results.json`)

- **Determinism check:** `PYTHONHASHSEED=1` vs `PYTHONHASHSEED=424242` → **`PASS` (byte-identical)**
- **Hero demo (`demo_main`, `MT-I-5816`):** `INDUS=62.5 (monitor, 685 hidden)` → `shared=88.07 (high)` | `MERCH` retail hub `0.0 (low)` | flash-sale merchant `0.05 (low)`
- **Scale benchmark (`benchmark_1k`, 3 trials, final rerun):** `1,006` accounts / `10,285` tx → `cold=309.53 ms`, **`median=309.53 ms`**, **`p95=390.12 ms`** (`< 2,000 ms` target)

### 3.1 Operational Alert Policy (`≥65.0 + ≥2 independent families`, frozen from `eval_dev`)
| Dataset (Seed) | Local Behavioral (P / R / F1 / mFP) | Local Graph (P / R / F1 / mFP) | **Cross-Bank Graph (P / R / F1 / mFP / Alerts)** |
|---|---|---|---|
| `eval_dev` (`101`) | 82.6% / 45.2% / 58.5% / 0/21 | 94.1% / 38.1% / 54.2% / 0/21 | **94.6% / 83.3% / 88.6% / 0/21 / 37** |
| `eval_heldout` (`2026`) | 95.8% / 50.0% / 65.7% / 0/24 | 100.0% / 39.1% / 56.2% / 0/24 | **100.0% / 82.6% / 90.5% / 0/24 / 38** |
| `eval_heldout_b` (`777`) | 72.0% / 41.9% / 52.9% / 1/23 | 100.0% / 34.9% / 51.7% / 0/23 | **92.3% / 83.7% / 87.8% / 0/23 / 39** |
| `challenge_blind` (`314159`) | 75.0% / 72.0% / 73.5% / 4/25 | 100.0% / 56.0% / 71.8% / 0/25 | **78.1% / 100.0% / 87.7% / 1/25 / 32** |
| **Pooled (Held-Out + Blind)** | — | — | **90.8% / 86.8% / 88.8% / 1/72 (TP=99 FP=10 TN=686 FN=15)** |

### 3.2 Score-Cutoff Experiment (`55.0`, no family gate — historical comparison)
| Dataset | Local Rules | Local Behavioral | Local Graph | **Cross-Bank Graph** | Isolation Forest (Exp.) |
|---|---|---|---|---|---|
| `eval_heldout` (`2026`) | P 29.5% / R 50.0% / mFP 24/24 | P 70.6% / R 52.2% / mFP 0/24 | P 93.1% / R 58.7% / mFP 0/24 | **P 86.7% / R 84.8% / F1 85.7% / mFP 0/24** | P 44.9% / R 47.8% / mFP 19/24 |
| `eval_heldout_b` (`777`) | P 26.9% / R 48.8% / mFP 23/23 | P 60.6% / R 46.5% / mFP 1/23 | P 100.0% / R 53.5% / mFP 0/23 | **P 77.1% / R 86.1% / F1 81.3% / mFP 0/23** | P 34.0% / R 37.2% / mFP 18/23 |
| `challenge_blind` (`314159`) | P 28.6% / R 64.0% / mFP 22/25 | P 52.5% / R 84.0% / mFP 4/25 | P 69.2% / R 72.0% / mFP 4/25 | **P 54.4% / R 100.0% / F1 70.4% / mFP 4/25** | P 43.1% / R 88.0% / mFP 18/25 |

---

## 4. Disclosed Limitations & Honest Reporting

- **`challenge_blind` precision:** On the deliberately difficult blind cohort, operational precision is **`78.1%`** (1.9 pp below the 80% aspirational mark) with **`100.0%` recall** and **`1/25` merchant FP** — demonstrating genuine behavioral overlap.
- **Detection timeline `median_lead_time_minutes = 0.0m`:** On the coarse 12h sampling grid, jointly detected relay hubs crossed `≥65` in the same 12h bucket under both scopes — while **`19` of `46` (`eval_heldout`) and `10` of `25` (`challenge_blind`)** planted mules were **never detected locally** (`shared_only`).
- **Isolation Forest:** Deterministically reproduced, but weaker (`F1 34–58%`, `15–19` merchant FPs). Kept strictly isolated as an experimental benchmark.
- **Docker build & OS PPTX render:** `Dockerfile` is ready for single-container deployment, but Docker engine access was unavailable in the sandbox. Recommend a 30-second PowerPoint visual check before presenting.
- **External citations:** [RBIH MuleHunter](https://emtechrepository.rbihub.in/projects/mulehunter) · [BIS Project Aurora](https://www.bis.org/project/aurora) · [BIS Project Hertha](https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems).
