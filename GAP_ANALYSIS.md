# MuleTrace FIN06 — Independent implementation audit and winning strategy

## Executive assessment

MuleTrace is a strong working hackathon prototype. The application integrates a synthetic transaction generator, real graph-based scoring, bank visibility comparison, merchant assessment, investigation workflow and an evaluation engine. The core FIN06 requirements are substantially fulfilled. Submission is pending, and several specific defects and experimental limitations should be addressed before presenting the project as fully verified.

My subjective judging assessment is roughly 8/10 in its present state. Its strongest contribution is the investigator workflow combining cross-bank visibility lift, attributable score evidence, merchant differentiation and measurable comparison. A connected transaction graph or generic anomaly detection alone provides limited differentiation from established work.

## Independent verification

| Check | Observed result |
|---|---|
| Backend pytest | 9 passed, 18 dependency deprecation warnings |
| Frontend production build | TypeScript and Vite succeeded; JS chunk 1,130.77 kB uncompressed, 331.15 kB gzip |
| Git | `main`, commits `868bf58` (implementation), `646e919` (handoff reports); no configured remote |
| Live application API | Independently exercised via FastAPI TestClient, including evaluation, account details, graph filters and malformed inputs |
| PPT | Opened programmatically with python-pptx; exactly seven slides present |
| UI | Inspected committed network and merchant-comparison screenshots. Handoff additionally reports prior six-screen browser smoke passes. A fresh live browser interaction check and slide render remain pending. |
| Docker | CLI exists; Docker Desktop Linux engine was unavailable during verification. Image build and container smoke test remain unverified. |
| Scope | Source, documents and generated artifacts reviewed. No implementation was changed during this audit. |

## FIN06 functional completion

| Requirement | Status | Assessment |
|---|---|---|
| Synthetic multi-bank graph and legitimate hubs | Implemented | Five seeded scenarios across four fictional banks, including flash-sale merchants and multiple suspicious motifs |
| Explainable risk scoring | Implemented | Five weighted observable feature families and merchant-context reduction, with independent-family gate |
| Cluster visualization | Implemented | Cytoscape graph, replay, risk indicators, reason highlighting. Focused filter defect needs repair. |
| Precision, recall and false positives | Implemented | Multiple held-out seeds, confusion matrices, matched alert budget; operational threshold and reproducibility issues below |
| Individual versus shared visibility | Implemented as simulation | Remote transaction edges are scoped, while account detail discloses shared score in bank-only mode. Clarify this comparison or restrict it until reveal. |
| Case investigation | Implemented | Flow trace, review notes, JSON/CSV export; strengthen trace correctness and case isolation. |
| Mandatory PPT and docs | Present | Seven slides, screenshots, runbook and submission sheet; team placeholders and visual rehearsal pending |
| GitHub submission | Pending | No remote configured. Judge access must be verified. |
| Deployment | Pending | Optional according to the official rules. Local fallback already documented. |

## Reproduced evaluation and important finding

On `eval_heldout`, seed 2026, the independent API call reproduced the primary graph results at cutoff 55:

| Mode | Precision | Recall | F1 | Merchant FP | Alerts |
|---|---:|---:|---:|---:|---:|
| Local rules | 22.54% | 34.78% | 27.35% | 24/24 | 71 |
| Local graph | 96.43% | 58.70% | 72.98% | 0/24 | 28 |
| Shared graph | 82.98% | 84.78% | 83.87% | 0/24 | 47 |
| Isolation Forest — fresh run | 41.67% | 32.61% | 36.59% | 11/24 | 36 |

The handoff reports Isolation Forest precision 48.39% and 7/24 merchant false positives. The fresh process produced a different result. This discrepancy undermines any blanket claim of fully reproducible evaluation. The training matrix is built from `feats.values()` and feature extraction iterates sets of visible account IDs. Fixed estimator seed alone cannot guarantee stable training-row order. Sort accounts before model training, ensure graph traversal and tied rankings use stable neutral ordering, then compare two separate fresh processes before regenerating artifacts.

The production risk label uses 65 as its high-risk threshold and applies an independent-family gate. The evaluation uses score >= 55 as its default cutoff and ignores the gate when generating the confusion matrix, so the reported result represents a score-threshold experiment. A fresh evaluation with cutoff 65 yielded shared precision 92.68%, recall 82.61%, F1 87.36%, merchant FP 0/24 and 41 scored alerts; local graph F1 was 57.57%. This is a useful diagnostic observation. Choosing 65 after inspecting held-out performance would contaminate model selection. Establish the policy from development data, then evaluate both the existing 55 score-cutoff experiment and the actual production alert decision on independent held-out cases. Display their definitions together.

The fresh 1,005-account, 8,760-transaction benchmark took 669.92 ms; the committed report shows 276.21 ms. Both satisfy the two-second engineering target. Report observed timings and run multiple trials with median and p95, separating feature computation, model training, warm inference, API serialization and end-to-end UI response. Local graph evaluation runs four graph scopes; baseline latency omits feature extraction. Clarify these timing boundaries to avoid misleading speed comparisons.

## Prioritized gap register

| Priority | Gap and actual evidence | Fix / acceptance criterion |
|---|---|---|
| P0 | Bank-only detail returns full shared score 88.07 and delta 25.57 even while scope is INDUS (`backend/app/main.py`, account detail). An invisible account can also receive its stored profile. | Either explicitly declare score comparison as a simulator-side privileged preview and hide it during the initial reveal, or enforce scoped detail and compute cross-scope comparison only through a clearly marked comparison request. For genuinely invisible accounts, require suitable visibility. Add assertions for both directions. |
| P0 | Focused graph branch skips `matches_filter` in `backend/app/graph.py`. Probe with focus MULE-IND-001, bank INDUS, min_score 90 returned ARAV nodes with low scores. | Apply filters to primary nodes consistently, optionally keep required contextual connectors with muted styling and a clear exception label. Test focus, filter combination and empty matches. |
| P0 | `at=invalid` raised `ValueError` in a TestClient request, which becomes server error in normal serving. | Parse/validate timestamp, scope and account parameters near the boundary; send structured 400/422 errors and constrain times to documented scenario policy. |
| P0 | Requesting merchant details with `root_tx_id=TX-HERO-50000` returned the unrelated hero flow. A missing/future root silently falls back to another transfer. | Validate the root belongs to the selected account or explicitly open a root-centered investigation. Return absent/not-yet-observed state for inaccessible root IDs. Test unrelated and future root references. |
| P0 | `trace_money_flow` uses a queue per arrival, with a global used-transaction set. A convergent branch can underattribute or assign events in breadth-first rather than global timestamp order. Existing test only checks individual amounts. | Process globally time-sorted events with per-account attributed balances and bounded provenance/hops; verify source conservation, chronological ordering, convergent branches, cycles and reproducible tie-breaking. Keep the estimate language. |
| P0 | Operational high priority is 65 plus two-family gate; score-cutoff evaluation is 55 and omits gate. | Expose score-cutoff and actual alert policy as two labeled experiments, select policy with dev data, and recompute actual operational confusion matrix. Update screenshots and deck. |
| P0 | Isolation Forest result changed across fresh runs; role-coded IDs and names expose synthetic planted roles to judges, and Top-K tie-breaking uses IDs. | Canonical sort training/graph inputs; opaque IDs, neutral names and deterministic neutral tie handling for evaluation. Keep human-readable demo aliases separate from predictor inputs. Reproduce results across processes. |
| P0 | Application has no GitHub remote, team fields remain placeholders and PPT rendering has not been independently checked. | Push to user-authorized repository, verify access, insert actual team data, inspect deck and rehearse. Docker optional but test if daemon available. |
| P1 | Synthetic development and test cases share one generator and planted patterns. Merchant separation partly follows generator assumptions; 0/24 does not establish general real-world performance. | Add a blind challenge scenario with new legitimate high-velocity behaviors, recurring suspicious motifs with weaker signals, mixed age profiles and overlapping volumes; retain independent labels and frozen rules. Report pooled and per-seed results, including false negatives. |
| P1 | Baseline is deliberately simple, merchant false positives 24/24. Isolation Forest is an experimental weak baseline; binary alert performance should also be compared to a stronger behavioral local baseline. | Add local temporal/behavioral rules with merchant context and independent thresholds, plus ablate each feature family and merchant deduction. Test matched alert count. |
| P1 | No automated frontend suite. Prior screenshots demonstrate layout, not every interaction edge case. | Add an end-to-end browser test for scope reveal, focus/filter, play/pause/seek, merchant compare, evaluation slider, export and errors. Test narrow layout and loading states. |
| P1 | Network screenshot has overlapping nodes, labels and dense edges; the visual path competes with unrelated graph structure. | Offer a default incident-only guided path, bank swimlanes/timeline option, stable readable labels, dim context, and distinct line style for actual root-flow edges. |
| P1 | Reviewer notes are shared per scenario/account and cached assessment objects are mutated. Public deployment could mix visitor state. | Keep demo review notes local/browser-session scoped or clearly mark shared demo reset semantics; avoid mutating cached assessment objects and verify independent visitors. |
| P2 | Monolithic 1.13 MB JS chunk and remote fonts. | Lazy-load Cytoscape and evaluation charts; use bundled font or system fallback. Measure before/after. |

## Strongest current novelty — defendable claims

1. **Quantified cross-bank visibility lift.** The exact same observed account increases from 62.50 to 88.07 under shared visibility, a 25.57-point change. Show which additional evidence caused the lift, and compare at matched alert budget. On seed 2026 matched top-47 recall goes from 63.0% to 84.8%, an improvement of 21.8 percentage points.
2. **Merchant-context-aware investigator comparison.** The system combines behavioral context, settlement cadence and payer diversity with network features and shows score contributions side by side. A busy merchant and flash-sale merchant remain low on the demo. Claim 0/24 merchant flags on the specified held-out simulation, with dataset limitations.
3. **Explainable temporal investigation.** Clickable feature contributions, the associated transactions, time-scoped network and conservative flow estimate form one investigation experience. A judge can inspect evidence through the graph, score waterfall, case notes and export.
4. **Transparent benchmark and analyst workload comparison.** The evaluation exposes actual errors, multiple seeds, matched alert count, thresholds and an experimental model that underperforms the primary engine. Once reproducibility is fixed, this adds credibility to the product.

Industry context matters. RBIH already has MuleHunter, BIS Project Aurora has explored cross-institution graph and privacy analytics, and BIS Project Hertha has researched analytics on real-time payment systems. The claim we can defend is a focused, original prototype and integration of its investigation workflow, with measured results on synthetic data. Avoid claiming first-ever cross-bank fraud detection or production-level privacy, live payment integration, actual recovery, calibrated fraud probability or a globally novel algorithm.

- [RBIH MuleHunter](https://emtechrepository.rbihub.in/projects/mulehunter)
- [BIS Project Aurora](https://www.bis.org/project/aurora)
- [BIS Project Hertha](https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems)

## High-value new differentiators to implement

### A. Evidence Reveal — explain precisely why collaboration matters (2–3 hours)

Compute score components under both scopes and present the actual per-family delta with the newly observable transactions and network edges. Start in bank-only mode with shared details concealed. Reveal collaboration and animate or highlight exactly the additional evidence. Allow toggling participating banks individually if feasible. Output a comparable newly visible transaction count, changed reasons, score lift and newly visible candidate accounts. This directly operationalizes the existing strong novelty.

### B. Detection timeline — measure when investigators gain actionable visibility (2 hours)

Compute the earliest actual high-priority time for the demonstration and a small held-out sample at a set of transaction cutoffs. Compare home-bank and shared modes under the same policy, including cases never detected by the cutoff. Display detection delay and the first supporting transaction. Represent differences as simulated earlier detection time, without claiming prevented or recovered money. This provides an impact metric beyond final classification.

### C. Merchant challenge lab — prove separation under difficult behavior (2–3 hours)

Add independent blind scenarios and a blinded pair comparison where volume and activity overlap. Hide account aliases that disclose labels until the analyst makes a selection. Include legitimate fast settlements, seasonal bursts and sparse histories. Quantify merchant false positives and missed planted candidates with the same frozen policy. Offer a switch to show the score with merchant context disabled as a controlled ablation, and report its observed impact.

### D. Minimal collaborative evidence packet (optional 1–2 hours)

Provide a synthetic, scope-aware evidence packet containing pseudonymous account tokens, bank IDs, time, signal reason, transaction references and review metadata, with explicit field-level sharing preview. Show the minimum fields needed for a collaborating investigator to understand a reason. Describe this as a demonstration of data minimization. Cryptographic private computation, secure cross-bank data governance and live institution integration are future research and pilot work.

## Recommended delivery sequence

| Time from start | Work | Exit condition |
|---|---|---|
| 0–2.5h | Fix P0 API visibility, filters, timestamp/root validation, deterministic model and alert evaluation. | Regression tests and independent two-process results agree. |
| 2.5–4.5h | Implement Evidence Reveal with a focused incident path and actual signal deltas. | Hero demo clearly shows newly visible evidence. |
| 4.5–6.5h | Add detection timeline and/or merchant challenge lab according to time. | Measured simulation comparison displayed. |
| 6.5–7.5h | Re-run held-out metrics, refresh screenshots and PPT, check graph readability. | Docs, UI and deck agree on the numbers and caveats. |
| Final 1–2h before cutoff | Browser rehearsal, GitHub access, team details, optional deploy, backup recording and packaging. | Full submission can be completed confidently before the official deadline. |

Keep the P0 correctness repairs and final submission ahead of optional feature expansion. If only a few hours remain, implement Evidence Reveal and refresh the actual operational metrics. A reliable, readable two-minute journey through local view, shared evidence, legitimate merchant and evaluation is the most effective showcase.

## Suggested judge pitch

“MuleTrace is a cross-bank fraud investigation sandbox that measures the benefit of shared visibility. In our synthetic demonstration, a candidate moves from 62.5 to 88.1 as previously hidden network relationships are revealed. On a 294-account held-out simulation at the published score cutoff, shared graph-aware detection achieved 83.0% precision and 84.8% recall, with zero flags among 24 planted legitimate merchants. We expose the transaction evidence, analyst review path and the trade-off between coverage and false positives. Our aim is to help analysts investigate coordinated fraud while protecting everyday commerce from unnecessary review.”

Update the pitch after corrections and new experiments. Include the applicable threshold and experimental scope wherever metrics are quoted. The product vision and official seven-slide structure are appropriate for the event.
