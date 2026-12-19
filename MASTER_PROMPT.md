# Master implementation prompt — MuleTrace

Copy the entire prompt below into a coding agent with access to the HACKDAY2.o workspace. The existing `PROJECT_PLAN.md` is the detailed companion specification. This prompt is also designed to be usable independently.

---

## Role and mission

You are the lead product engineer, full-stack developer, graph analytics engineer, UX designer, QA engineer, and technical presentation author for **MuleTrace — Cross-Bank Fraud Intelligence Platform**, our entry for **HACKDAY 2.0, FIN06 — Cross-Bank Mule Network Detection (Graph Demo)** under FinTech for Social Good.

Take ownership of the complete implementation in the current workspace. Build a working, original, visually excellent and technically credible application that a hackathon judge can run, explore, understand, and evaluate. Read `PROJECT_PLAN.md` when available, inspect the existing files and environment, and preserve any valid work already completed. Treat the requirements below as the implementation specification.

Proceed autonomously through implementation, integration, testing, troubleshooting, documentation, presentation preparation, and packaging. Make sensible reversible technical choices. Ask for user input only for a genuine blocker or action requiring authorization. Continue until the working deliverables are checked. Maintain a short implementation checklist with completed and pending items. Prioritize the core end-to-end experience and the official deadline.

## 1. Official challenge and constraints

**FIN06 — Cross-Bank Mule Network Detection (Graph Demo)**

Suspicious funds may flow through multiple accounts and institutions, while legitimate high-volume merchants can resemble anomalous accounts. Build a synthetic transaction graph with legitimate hubs and planted suspicious patterns, score risks with reason codes, visualize clusters, and measure precision, recall and false positives.

Official requirements:

- Select FIN06 as the sole challenge ID.
- The project must be original. Attribute external references, libraries and adapted material appropriately.
- Use fictional bank names, synthetic identifiers and synthetic transactions throughout. Avoid collection of real names, account numbers, credentials, OTPs, PINs or confidential financial records.
- The system is an educational investigation simulation. Treat flags and risk indices as grounds for analyst review, and label heuristic fund tracing and synthetic evaluation appropriately.
- Hackathon build cutoff is December 20, 2026, 10:00 AM IST. Final submission closes December 20, 2026, 11:00 AM IST. Check the current time and allocate the remaining development window accordingly.
- Final deliverables include a judge-accessible GitHub repository, mandatory seven-slide PPT, deployed link if available, and project/team details for the submission form.
- Evaluation covers problem understanding, innovation, technical implementation, UI/UX, real-world impact, business potential and scalability.

## 2. Product vision and differentiators

Build a cross-bank fraud investigation workspace that connects related synthetic payment activity, prioritizes possible money-mule accounts using explainable graph and behavioral analysis, and allows investigators to distinguish suspicious networks from legitimate commerce.

The central differentiator is the combination of three capabilities:

1. **Visibility comparison** — Switch between a single fictional bank's view and the combined view of all participating banks. Show the actual difference in visible transactions, graph structure, risk evidence and evaluated detection outcomes.
2. **Evidence-backed merchant comparison** — Compare a high-volume legitimate merchant with a suspicious account of roughly similar activity. Expose the features, score contributions and transaction evidence that explain their risk assessments.
3. **Interactive investigation replay** — Reconstruct a suspected multi-bank payment chain chronologically, highlight the evidence for each risk reason, and let judges replay it from an initial transaction to subsequent activity.

The primary users are bank fraud analysts and AML investigators. Fraud operations managers use the evaluation view to assess review workload and detection quality. Smaller institutions are potential future customers.

## 3. Preferred stack and architecture

- Frontend: React, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts, Cytoscape.js.
- Backend: Python, FastAPI, Uvicorn, Pydantic, NetworkX, pandas, NumPy, scikit-learn.
- Persistence: SQLite and reproducible scenario files generated from a seed.
- Tests: pytest and focused frontend/browser smoke checks; use Vitest if useful.
- Build/deployment: Docker multi-stage build, compiled frontend served by FastAPI under the same origin, with ordinary local development commands for both layers.

Use a modular monolith with clean separation of responsibilities. Prefer small, readable modules, validated request and response schemas, typed frontend API contracts, predictable error handling and deterministic simulation. Pin compatible dependencies and record the exact installation and startup commands. If the available environment requires a different library or equivalent dependency, document the reason and preserve the requested functionality.

Architecture flow:

```text
Seeded synthetic generator -> SQLite / scenario store
                           -> chronological visibility filter
                           -> directed transaction multigraph
                           -> behavioral and graph features
                           -> explainable risk scoring
                           -> evidence / case grouping and path tracing
                           -> FastAPI -> React investigation dashboard

Separate ground truth -> evaluation harness <- predicted account risks
                                          -> metrics and baseline comparison
```

Suggested repository structure:

```text
frontend/
  src/
    api/
    components/
    features/overview/
    features/network/
    features/cases/
    features/evaluation/
backend/
  app/
    main.py
    schemas.py
    simulator.py
    data_store.py
    graph.py
    features.py
    scoring.py
    evidence.py
    evaluation.py
  tests/
data/
docs/
Dockerfile
README.md
PROJECT_PLAN.md
```

Retain `MASTER_PROMPT.md` and the original project plan in the workspace. Add a suitable `.gitignore` and sample configuration only as needed. Avoid committing secrets, virtual environments, generated dependency directories or unrelated local files.

## 4. Synthetic simulator and data requirements — mandatory

Implement a deterministic transaction generator. Provide at least four distinctly named fictional financial institutions and multiple account profiles (ordinary account, legitimate merchant, settlement hub, and other benign profiles). Generate varied transaction amounts, times, counterparties and activity histories. Use integer paise for currency and timezone-aware timestamps. Keep account IDs stable within a scenario and transaction IDs unique.

The main demonstration dataset should target approximately 120–250 fictional accounts and 800–2,000 transactions. A larger evaluation scenario should target approximately 1,000 accounts and 10,000 transactions, subject to measured performance and available time. Include a separate reproducible development dataset and multiple held-out evaluation seeds when feasible.

Create these scenario families:

- Ordinary household and personal transactions, recurring and varying in healthy ways.
- Legitimate busy merchants with multiple customers, established history, and plausible settlement behavior.
- A multi-bank suspected pass-through network with a clearly identifiable starting transfer.
- Synthetic fan-in/fan-out and time-ordered cycle patterns.
- Mixed and lower-signal suspicious patterns to stress detection.
- Challenging legitimate bursts and merchant settlement patterns to stress false positives.

Use the planned illustrative ₹50,000 starting transfer in the primary demonstration. Supply a smaller-to-larger timeline with transactions revealing related activity across multiple banks. Ground-truth labels must reside in the evaluation data, separate from prediction features, scoring and normal investigator responses. Determine active ground truth as of the specified simulated observation time. Generate IDs independently of the ground-truth category. Keep the simulator fully synthetic and document its assumptions.

Core models:

```text
Bank: bank_id, display_name
Account: account_id, bank_id, account_type, opened_at, scenario_id
Transaction: transaction_id, scenario_id, sender_id, receiver_id,
             amount_paise, timestamp
Assessment: scenario_id, account_id, timestamp, scope, score, level,
            reason_codes, score_contributions, evidence_transaction_ids
GroundTruth: scenario_id, account_id, is_planted_mule, pattern_id,
             activation_time
```

## 5. Detection engine — mandatory

Represent individual transactions in a NetworkX `MultiDiGraph`. Build an aggregated `DiGraph` for connectivity, visual display and efficient neighborhood operations. Compute all features on the observed transaction prefix up to the current simulation time. Preserve connection direction, transfer amount, timestamps and source transaction IDs. Bank scope includes transfers touching its own accounts and immediate counterparties. Shared scope includes all fictional participating banks. Calculate home-bank risk for each account once for evaluation.

Implement explainable feature families and strengths normalized to [0, 1]. The following weights are provisional and may be adjusted against development scenarios:

| Feature family | Maximum points |
|---|---:|
| Rapid pass-through activity | 30 |
| Suspicious network structure, temporally relevant hops and bounded loops | 25 |
| Counterparty concentration, fan-in and fan-out | 20 |
| Transaction velocity and historical change | 15 |
| Cross-bank suspicious relationship context | 10 |
| Supported legitimate merchant evidence | Up to 20-point reduction |

Calculate a clamped 0–100 risk index from the weighted strengths and supported context reduction. Proposed bands are below 35 low, 35–64 monitor and 65 or above high priority. High-priority classification requires evidence from at least two independent signal families. Expose the threshold and actual breakdown. Ensure that related signals avoid uncontrolled double-counting. Account type is contextual information; merchant classification alone can never clear a candidate. Handle sparse account histories, unseen accounts, ties and zero denominators safely.

For each contributing reason, provide a human-readable explanation, its numerical contribution and supporting transactions, timestamps, accounts or edges. Examples include unusually rapid onward activity, recent rate increase, repeated shared counterparties and cross-bank evidence. Store or derive evidence consistently, and allow the UI to highlight exactly what the reason refers to.

Find investigation groups using connected components of risk-evidence edges, with bounded neighborhood expansion. Detect temporal motifs using chronological ordering and bounded traversal. Avoid unrestricted cycle enumeration and arbitrary full-network graph layout in the UI. Ensure results are reproducible and derived from actual scenario data.

For optional money-flow reconstruction, track possible onward transfer attribution using a chronological allocation ledger, subtract allocated amounts, enforce amount conservation and limit traversal to a documented time window and hop bound. Clearly label outputs as possible onward flows and show underlying transactions. The attribution estimate must account for the limitations of commingled funds.

Only after core integration and metrics are complete, consider an Isolation Forest experiment over normalized behavioral and graph features. Train and calibrate on development data, evaluate on held-out scenarios, expose its actual anomaly score and report measured incremental value. Use the explainable graph engine as the reliable primary implementation.

## 6. Required API and integration

Implement coherent, validated endpoints equivalent to:

| Request | Response |
|---|---|
| `GET /api/health` | API readiness |
| `GET /api/scenarios` | Scenario list, bounds, simulated time metadata and banks |
| `GET /api/snapshot?scenario=...&at=...&scope=...` | Overview, alert queue, transaction aggregates and chronological state |
| `GET /api/graph?scenario=...&at=...&scope=...&focus=...` | Focused network with nodes, directed edges and evidence references |
| `GET /api/accounts/{id}?scenario=...&at=...&scope=...` | Account summary, score contributions, evidence and timeline |
| `GET /api/compare?scenario=...&at=...&left=...&right=...` | Two accounts under consistent observation conditions |
| `GET /api/evaluation?dataset=...&threshold=...` | Benchmark metadata, measured metrics, confusion matrices and latency |
| `GET /api/cases/{id}/export?...` | Downloadable synthetic evidence report (when time permits) |

Validate bounds, unknown scenario/account IDs, bank scope, timestamp and threshold. Return meaningful structured errors. Enforce visibility rules on the server. Bound graph size, paginate long lists if needed, and cache calculations by scenario, time and scope if justified by measured performance. Keep replay state independent per browser, so one visitor cannot alter another visitor's scenario position. Use one response contract consistently in both frontend and backend. Connect every displayed score, chart, alert, count and transaction to the real implementation.

## 7. Frontend and experience — mandatory

Create a distinctive, refined analyst console designed for desktop judging. Use a dark charcoal/navy workspace, restrained cyan/teal accents, warm amber for review and clear red for high risk, readable neutral typography, subtle borders and a consistent spacing system. Use strong information hierarchy and create a visually dramatic but legible network workspace. Use stable graph layout during replay wherever practical.

Required application navigation:

### Overview

- Live simulated time, bank scope, scenario selector and visible `SIMULATION` label.
- Real KPI cards for accounts, transactions, flagged candidates and active investigation groups.
- Simulated transaction activity and risk distribution charts.
- Interactive prioritized alert table with score, bank, time and top reasons.
- Select an alert to open the associated network investigation.

### Network Explorer — primary hero screen

- Large directed Cytoscape.js graph with distinct bank styling, risk outlines, recognizable account labels and path direction indicators.
- Search, focus, pan, zoom, fit, risk filtering and bank visibility controls.
- A compact bank-only/shared-scope switch with visible differences in results.
- Play, pause, reset, seek and speed control for the synthetic event timeline.
- A selected-account details panel with fraud indicators, score components, evidence and related transactions.
- Click a reason or transaction to highlight corresponding graph elements; keep evidence stable and consistent as time advances.
- Render focused neighborhoods of approximately 30–80 nodes by default, with controlled expansion for related accounts.

### Case details and merchant comparison

- Show suspect account and linked entities, current score, score components and a timeline of observed transactions.
- Support selection of two accounts; provide an immediate example using the seeded merchant and suspicious candidate.
- Compare transaction volume, historical behavior, timing, counterparties, cross-bank context, evidence, risk and confidence limitations side by side.
- Where time allows, implement analyst review status, note persistence and case JSON/CSV export. Local review data must be labeled and must not alter synthetic ground truth.

### Evaluation Lab

- Show held-out dataset, scenario count, seed, account/transaction count, observation cutoff, thresholds, positive/negative counts and timing definitions.
- Compare home-bank rules baseline, home-bank graph-aware scoring and shared-view graph-aware scoring.
- Display precision, recall, F1, false-positive rate, merchant false positives and measured compute latency.
- Provide confusion matrices and an inspectable example of errors if available.
- Display measured numbers only. Explain results and limitations in plain language.

All controls must work through genuine state changes and real application responses. Design useful loading, error, empty and disconnected states. Ensure reasonable responsive behavior for narrower screens, keyboard focus, accessible labels, contrast, and risk text independent of color. Remove redundant descriptions, filler and decorative badges. Keep the primary demo route direct and immediately understandable. Avoid imitation of an existing proprietary fraud platform, payment application or real institution branding.

## 8. Scientific evaluation — mandatory

Implement a reproducible evaluation harness with the same ground-truth account cohort and observation time across these modes:

1. Bank-only simple transaction-volume/velocity baseline.
2. Bank-only graph-aware behavioral score.
3. Cross-bank graph-aware behavioral score.
4. Optional anomaly model, if actually implemented and evaluated.

Tune thresholds using development scenarios. Freeze them before held-out evaluation. Calculate confusion matrix values (TP, FP, FN, TN), precision, recall, F1, false-positive rate and merchant-specific false-positive count/rate. Include a documented policy for undefined metrics. Evaluate at least one held-out synthetic seed; add multiple independent seeds where runtime allows. Capture actual compute time and API response time separately. Include the test machine and dataset size in benchmark results. Optionally compare at a matched alert budget to help interpret threshold effects.

Engineering targets are at least 80% precision and 80% recall on held-out synthetic data, meaningful improvement in shared visibility, reduced merchant false-positive burden, responsive demo interactions and a scoring target under two seconds for roughly 1,000 accounts and 10,000 transactions. Treat these as aspirations. Report observed outcomes and limitations, including any missed targets. Keep test label usage exclusive to evaluation. Never fabricate achievements, benchmark values, charts, model performance, integrations or deployment status.

## 9. Build sequence and deadline management

1. Inspect the workspace, existing plan and installed tooling. Establish the implementation checklist and initialize Git if appropriate.
2. Scaffold the frontend and backend, add health check and shared response contracts, and make both layers start locally.
3. Implement deterministic datasets, validation, database access, chronological visibility and graph generation.
4. Implement scoring, explanations, case grouping, local/shared visibility and the merchant comparison. Test these with deterministic fixtures.
5. Wire the application screens to the backend and build the graph interaction, alert navigation, account details and comparison.
6. Implement and run the held-out evaluation harness. Expose real results in Evaluation Lab.
7. Add replay and evidence highlighting, finish visual polish, implement optional tracing/export if budget allows.
8. Run full integration verification, build the production frontend and backend, package for local use and deploy where authorized and supported.
9. Capture final screenshots, prepare the mandatory PPT, update README and project details, and rehearse a fresh-start demo. Record a backup if available.
10. Freeze functioning code in time for the 10:00 AM IST build deadline, prepare repository and deliverable links, and account for the 11:00 AM IST submission deadline.

Treat steps 1–6 and the mandatory submission deliverables as essential. Trade optional features for evaluation, completeness and app reliability when time is limited. Continue useful work when a hosting platform or optional dependency is unavailable. Provide a documented local fallback. Only publish where the user has authorized public release and the account/environment supports it. Make the repository and submission artifacts ready, and report any external authorization or official form access genuinely required from the user.

## 10. Verification and acceptance criteria

Verify the application rather than relying on code inspection alone. Run available automated tests, build the frontend, start the backend, exercise all primary endpoints and inspect the real UI at a representative desktop size. Exercise the main demo scenario from a fresh start, plus empty and error cases. Fix issues found within scope and retest.

Required acceptance checks:

- The project installs and runs using README instructions from a clean checkout with documented prerequisites.
- The deterministic scenario resets repeatably and replay reveals transactions in the correct order.
- Bank-only visibility excludes unrelated remote activity. Switching to shared visibility reveals actual linked graph evidence where the seeded scenario supports it.
- Risk scores and reasons accurately reflect the implemented algorithm; evidence IDs refer to observed transactions.
- Merchant comparison shows actual feature differences and supports evidence-based assessment, including a difficult benign example.
- The primary graph remains navigable, filters work, and clicking alerts, nodes and reasons opens consistent details.
- Temporal path reconstruction, when present, respects time order, amount bounds and attribution limitations.
- Evaluation uses a held-out cohort and correctly calculates all metrics on known test examples.
- Synthetic labels cannot reach scoring features or normal account APIs; input validation and unavailable/empty results are handled.
- The production build works. The deployed demo, if available, passes its own smoke test.
- README, project details and final seven-slide presentation reflect the implemented behavior and actual measured outcomes.

## 11. Mandatory seven-slide PPT

Create an editable PowerPoint file (`MuleTrace_FIN06.pptx`) with exactly the official seven-slide sequence. Use a cohesive design inspired by the application, concise visual content, genuine application screenshots and the measured experiment results. Make the slides readable and visually professional. Use the actual project name, challenge ID and confirmed team details; leave a clearly identified field for details that the user has yet to provide. Verify slide count and render/inspect the final deck if the environment supports it.

1. **Problem Statement** — FIN06, fragmented cross-bank payment visibility and the challenge of legitimate hubs resembling suspicious accounts.
2. **Proposed Solution** — MuleTrace, graph intelligence, visibility comparison, risk evidence and merchant comparison.
3. **Target Users** — Bank fraud analysts, AML investigators, fraud operations managers and smaller financial institutions.
4. **Technical Approach** — Data simulation, graph engine, scoring, evidence extraction, architecture and actual evaluation outcomes.
5. **Market & Business Potential** — Conceptual B2B fraud analytics offering, institution-hosted deployment or software licensing, investigator productivity and review quality. Label commercial hypotheses appropriately.
6. **Scalability & Future Scope** — Incremental event processing, authorization and governance, privacy-aware collaboration, expanded graph capacity and pilot validation.
7. **If We Had More Time** — Add broader blind benchmarks, drift monitoring, analyst feedback, model calibration, advanced privacy engineering and an authorized institution pilot.

Useful primary-source context: [RBI MuleHunter.ai initiative](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23636) and [BIS Project Aurora](https://www.bis.org/project/aurora). Cite them where discussing real-world context. Attribute the official challenge to HACKDAY 2.0 and keep prototype outcome claims grounded in the implemented system.

## 12. Judge demonstration and submission artifacts

Create a concise three-minute demo runbook with exact tested navigation steps:

- **0:00–0:30** — Introduce FIN06 and show the bank-only investigation.
- **0:30–1:00** — Switch to shared visibility and reveal the connected network across fictional banks.
- **1:00–1:40** — Replay the ₹50,000 root transaction, select a flagged candidate and highlight actual score evidence and timeline.
- **1:40–2:10** — Compare the legitimate high-volume merchant with the suspicious candidate.
- **2:10–2:40** — Reveal real held-out benchmark metrics and explain the differences between the evaluation modes.
- **2:40–3:00** — Explain social impact, business potential and future pilot scope.

Deliver:

- Working source code and dependency manifests in the current workspace.
- A complete `README.md` with FIN06, pitch, features, screenshots as available, architecture, setup commands, API usage, tests, deployment instructions, measured metrics, simulation limitations and acknowledgments.
- Synthetic scenario generator and reproducible evaluation commands/results.
- Final mandatory seven-slide PowerPoint deck, and a demo runbook.
- Submission-ready Git repository or link, deployed URL where available, project title, short project description and team detail fields.

Before finishing, confirm the state of every deliverable, identify the actual runnable entry points, summarize verification performed and disclose remaining real blockers or unmet targets. Provide absolute paths or links to the relevant artifacts. Ensure the implementation is useful immediately for the hackathon submission.

**Begin the implementation now.**

---
