# MuleTrace — Cross-Bank Fraud Intelligence Platform

HACKDAY 2.0 · FinTech for Social Good · FIN06

**Pitch:** Follow suspicious money flows across fictional banks, explain the transaction evidence behind each alert, and help fraud analysts distinguish coordinated mule activity from everyday commerce.

## 1. Product strategy

### Official challenge

FIN06 asks for a synthetic cross-bank transaction graph containing legitimate high-volume merchants and suspicious activity. The application should identify risky accounts and networks, explain its scoring, visualize clusters, and quantify precision, recall and false positives.

Financial institutions may see different portions of a payment chain. An individual merchant or account can appear unusually active for entirely legitimate reasons. MuleTrace helps an investigator connect these observations, assess their context, and prioritize cases for review.

### Real-world relevance and positioning

The RBI Innovation Hub's MuleHunter.ai uses behavioral and transactional features to help identify suspected mule accounts. BIS Project Aurora has investigated machine learning, network analytics and collaboration across financial institutions using synthetic payment data. These initiatives establish the relevance of the challenge. MuleTrace's proposed contribution is an interactive, explainable investigation workflow that demonstrates the incremental value of cross-bank visibility and evaluates the treatment of legitimate merchants.

- [Reserve Bank of India — MuleHunter.ai initiative](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23636)
- [Bank for International Settlements — Project Aurora](https://www.bis.org/project/aurora)

### Target users

| User | Need | Prototype outcome |
|---|---|---|
| Bank fraud analyst | Prioritize suspicious accounts | Ranked investigation queue with reason codes |
| Anti-money-laundering investigator | Understand related money flows | Time-ordered, cross-bank graph and evidence |
| Fraud operations lead | Understand detection quality | Precision, recall, false positives and review workload |
| Smaller financial institution | Understand the benefit of collaborative monitoring | Bank-specific and cross-bank comparison |

### Success definition

One coherent application lets a judge replay a seeded transaction scenario, investigate a flagged cross-bank network, inspect supporting transactions, compare a legitimate merchant, change the visibility between bank-specific and shared views, and verify the actual measured performance. Every screen uses fictional accounts, institutions and transactions.

## 2. Features and priorities

| Priority | Feature | Acceptance criteria |
|---|---|---|
| P0 | Synthetic multi-bank simulator | Seeded generator produces realistic-enough normal transactions, legitimate merchants and labeled planted behavior across four fictional banks. The demo is reproducible. |
| P0 | Cross-bank graph | Directed account network with bank colors, transaction direction, aggregate edge amounts, time filters, and an expandable selected investigation. |
| P0 | Explainable detection engine | Accounts receive a 0–100 risk index and transaction-backed reason codes. Investigators can access the contributing evidence. |
| P0 | Bank-only versus cross-bank view | The same chronological data is evaluated with different visibility. The interface shows what each bank can see and how the shared view exposes additional relationships. |
| P0 | Legitimate merchant assessment | A legitimate high-volume merchant and a suspicious account can be inspected side by side. Their score contributions and graph context are visible. |
| P0 | Evaluation lab | Actual account-level confusion matrix, precision, recall, F1, false-positive rate and scoring latency for reproducible held-out synthetic data. |
| P1 | Live incident replay | Pause, play, restart and adjust speed. Alerts and graph edges appear as simulated time advances. |
| P1 | Money-flow evidence | A selected transaction expands into a time-ordered, bounded investigation path with estimated attributable amounts and transaction identifiers. |
| P1 | Analyst review and case export | Mark a case for review or dismissal with a local note. Download a readable JSON or CSV evidence report. |
| P2 | Anomaly model | Add an Isolation Forest over behavioral and graph features and report its independent evaluation. Integrate its output only if validated before the demo freeze. |
| P2 | Advanced conveniences | Scenario comparison charts, downloadable PDF reports and keyboard shortcuts. |

### Differentiating demonstrations

**Cross-bank visibility.** Start from a single bank and show the limits of its local transaction view. Enable the shared view, reveal related accounts at other fictional banks and compare how the detection result changes. This makes the core FIN06 problem observable.

**Merchant comparison.** Select a busy legitimate merchant whose transaction volume resembles that of a suspicious candidate. Compare the history, repeated pass-through behavior, timing, counterparties and downstream graph motifs. Merchant status alone never clears a risk alert.

**Traceable evidence.** Clicking a reason code highlights its contributing nodes, edges and transactions. Analysts can inspect the reasons and form their own judgment.

**Evaluation transparency.** The application displays results calculated on held-out synthetic scenarios, including examples of false-positive and false-negative cases. This supports the technical and responsible-use story.

## 3. User interface

Design a focused, desktop-first investigation workspace with a dark navy or charcoal palette, high-contrast account and transaction indicators, a clear visual hierarchy and accessible labels. Keep a persistent simulation label and use neutral institution colors. Use amber/red for risk and textual labels or icons alongside color.

| Screen | Contents and interaction |
|---|---|
| Overview | Key counts, active simulated incidents, transaction activity, score distribution and a prioritized investigation queue |
| Network Explorer | Large interactive graph, visibility selector, timeline replay, risk and bank filters, zoom, legend, account search and a details panel |
| Case detail | Selected account or cluster, transaction timeline, score contributions, supporting transactions, related paths, comparison and analyst review |
| Evaluation | Dataset and seed, baseline and network-aware metrics, confusion matrix, threshold, merchant false positives and latency |

The Network Explorer is the main demo screen. Use a selected incident neighborhood of around 30–80 nodes to keep the relationship map legible. The full synthetic graph remains available to the detection engine. Graph layout should stay stable as additional transactions appear during playback.

## 4. Technology stack

| Layer | Choice | Rationale |
|---|---|---|
| Frontend | React, TypeScript, Vite | Familiar, rapid development and typed UI state |
| UI and charts | Tailwind CSS, Lucide React, Recharts | A consistent analyst dashboard with fast visual iteration |
| Network visualization | Cytoscape.js | Directed graph rendering, layout, selection and graph styling |
| API | Python, FastAPI, Pydantic, Uvicorn | Simple validated graph, simulator and evaluation endpoints |
| Graph analytics | NetworkX | In-memory directed multigraphs, neighborhoods, connectivity and graph features on synthetic data |
| Data and metrics | NumPy, pandas, scikit-learn | Reproducible generation, feature analysis and evaluation metrics; model experimentation if capacity permits |
| Storage | SQLite via Python standard library | Local seeded accounts and transactions, durable demo notes if needed. The database can be rebuilt from the original generator. |
| Testing | pytest, Vitest if time permits | Detection correctness, API contracts, scenario repeatability and key UI interactions |
| Hosting | Docker, single FastAPI container serving the compiled Vite frontend | One deployment process and origin, simple local fallback. Choose a compatible public host after the build. |
| Source control | Git and GitHub | Incremental commits, setup instructions and submission evidence |

No external AI API is needed for the primary detection pipeline. A network-aware explainable rules engine can be implemented and evaluated in the remaining timeframe. An optional statistical anomaly detector may be added after the core demo is complete.

## 5. Architecture

### Component diagram

```mermaid
flowchart TD
    A[Seeded synthetic transaction generator] --> B[(SQLite and scenario metadata)]
    B --> C[Transaction window and bank visibility]
    C --> D[NetworkX transaction graph]
    D --> E[Behavioral and graph features]
    E --> F[Risk scoring and evidence extraction]
    F --> G[Case grouping and investigation paths]
    F --> H[Evaluation against held-out labels]
    G --> I[FastAPI]
    H --> I
    I --> J[React analyst workspace]
    J --> K[Cytoscape graph and replay]
    J --> L[Alerts and case detail]
    J --> M[Evaluation dashboard]
```

### Data responsibilities

The generator produces a reproducible, time-ordered set of transactions. The graph and features are built only from events visible within the requested time window and institution scope. The score, evidence and case groups are derived from the graph. Evaluation separately reads the synthetic labels and calculates metrics. The frontend orchestrates the simulation clock and renders the server's derived results.

### Architecture decisions

| Decision | Trade-off and rationale |
|---|---|
| Modular backend in one process | Keeps integration and debugging manageable in the hackathon. Independent ingestion or scoring workers are plausible later as volume grows. |
| NetworkX and SQLite | Supports small graph experiments and reproducibility. Large production workloads would need incremental graph processing and an evaluated persistence strategy. |
| HTTP snapshots with a browser-owned replay clock | Enables reliable pause, replay and independent browser sessions without shared mutable playback state. Server push could be introduced for real transaction streams. |
| Graph-derived heuristics first | Provides score attribution directly from transactions. Anomaly learning can improve prioritization if evaluation supports it. |
| One deployable container | Avoids coordinating separate origins and services on submission night. Deployment can be split if the hosting environment warrants it. |

### API contract

| Endpoint | Responsibility |
|---|---|
| `GET /api/health` | Startup and deployment check |
| `GET /api/scenarios` | Fictional scenario metadata, starting time, event count and supported banks |
| `GET /api/snapshot?scenario=...&at=...&scope=...` | Visible transaction aggregates, score distribution, alerts and current playback state |
| `GET /api/graph?scenario=...&at=...&scope=...&focus=...` | Focused nodes and directed edges with transaction references |
| `GET /api/accounts/{account_id}?scenario=...&at=...&scope=...` | Account summary, risk contributions, evidence and related transactions |
| `GET /api/compare?scenario=...&at=...&left=...&right=...` | Compare two selected account profiles and score contributions under shared visibility |
| `GET /api/evaluation?dataset=...&threshold=...` | Reproducible metrics, confusion matrix, evaluation scope and measured latency |
| `GET /api/cases/{account_id}/export?...` | Download the selected investigation evidence as JSON or CSV |

Treat an account ID as an identifier within a scenario. Validate query parameters, bound graph responses and page long transaction lists. Cache derived snapshots by scenario, event time and scope if required. All times are simulated UTC and displayed consistently in IST for the demo.

### Proposed repository structure

```text
MuleTrace/
  frontend/
    src/
      components/
      features/overview/
      features/network/
      features/cases/
      features/evaluation/
      api/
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
    scenarios/
  README.md
  PROJECT_PLAN.md
  Dockerfile
```

## 6. Synthetic data design

### Core entities

| Entity | Required fields |
|---|---|
| Bank | `bank_id`, `display_name` |
| Account | `account_id`, `bank_id`, `account_type`, `opened_at`, scenario ID |
| Transaction | `transaction_id`, `sender_id`, `receiver_id`, `amount_paise`, `timestamp`, scenario ID |
| Risk assessment | `account_id`, `score`, `level`, `reason_codes`, `evidence_transaction_ids`, time and visibility scope |
| Ground truth | `scenario_id`, `account_id`, `is_planted_mule`, `pattern_id`, activation time |

Use integer paise to avoid currency rounding errors. Represent repeated transfers as distinct transaction edges internally and aggregate them for display. Account IDs and bank names are fictional. Keep the evaluation labels separate from features, scoring, and the normal investigation API.

Generate the demonstration with a fixed seed and about 120–250 accounts and 800–2,000 transactions distributed across four banks. Aim for a larger benchmark of about 1,000 accounts and 10,000 transactions if the timeline and hardware permit. These are engineering targets and will be adjusted after profiling.

### Simulated scenarios

| Pattern | Synthetic behavior |
|---|---|
| Normal personal payments | Recurring, varied and generally stable transfers with ordinary account histories |
| Legitimate merchant or settlement hub | High inbound volume from many customers, with regular settlement and plausible operating history |
| Cross-bank pass-through chain | Linked accounts passing related funds onward in close time windows |
| Fan-in and fan-out cluster | Rapid consolidation or distribution across multiple counterparties |
| Closed transfer loop | Time-ordered cycles or repeated related transfers across accounts |
| Low-signal planted activity | Variation in transaction amounts and timing to test missed detections |
| Difficult legitimate case | Burst activity and new counterparties for a sale or settlement day to test false positives |

Create development and held-out evaluation seeds with overlapping behavioral distributions and differing amounts, timestamps, account IDs and graph structure. Record all generator assumptions and evaluate at a specified simulated time. A seeded mule account enters ground truth as active when its planted behavior begins. Other accounts in the same scenario remain negative unless explicitly planted. This supports chronological evaluation.

## 7. Detection engineering

### Explainable signals

Each signal outputs a bounded strength in [0, 1], a reason code, and transaction IDs or graph evidence. Signal thresholds are provisional and tuned on development scenarios.

| Signal family | Feature examples | Max points |
|---|---|---:|
| Pass-through behavior | Rapid outgoing transfers following inbound transfers, proportion of eligible inbound value passed onward | 30 |
| Network structure | Temporally valid multi-hop paths, bounded cycle discovery, linked suspicious neighborhoods | 25 |
| Concentration / counterparties | Rapid fan-in or fan-out, unusually dense shared counterparties | 20 |
| Velocity / change | Transaction rate spike relative to history, unusual activity concentration | 15 |
| Cross-bank context | Supporting suspicious structure that connects accounts across multiple banks | 10 |
| Merchant context | Stable recurring activity, varied counterparties and expected settlement patterns supported by prior history | Up to 20-point reduction |

```text
risk_index = clamp(sum(weight × signal_strength) - supported_context_reduction, 0, 100)
```

Proposed risk levels are under 35 low, 35–64 monitor, and 65 or above high priority. High-priority alerts require two independent contributing signal families. Record the exact score and contribution breakdown. Cap overlapping evidence contributions and tune thresholds on development data.

### Graph analysis and temporal correctness

- Use a `MultiDiGraph` for exact transactions and an aggregated `DiGraph` for efficient connectivity and display.
- Calculate features from the current chronological snapshot. Bank-only scope sees transactions touching accounts at that bank and their immediate counterparties. Shared scope sees all simulated participating banks.
- Discover relevant investigation groups by building connected components from risk-evidence edges. Bound graph expansion (for example, to three or four hops) and avoid unrestricted cycle enumeration.
- Require chronological transfer ordering when identifying paths or potential loops. Preserve event identifiers and timestamps for auditability.
- For a selected root transfer, estimate possible onward flow conservatively by allocating incoming attributed value to subsequent outgoing events within a declared time window, subtracting allocations from a running balance, and capping attribution at each event's amount. Clearly label the result as a heuristic estimate because money can be commingled.
- Evaluate only observed transactions. Historical features and merchant context must use observations available by the snapshot cutoff. The model must handle previously unseen accounts and sparse history.

### Optional machine learning experiment

Train an Isolation Forest on normalized account-level behavioral and graph features from the development data without ground-truth features. Measure its held-out outcomes against the graph-based score. Label model output as an anomaly score, explain the feature evidence separately and integrate only if the demonstration benefits measurably.

Risk scores are investigation priorities, and heuristic trace estimates are approximate. Every case remains subject to human review. The application operates on synthetic data throughout.

## 8. Evaluation and acceptance

### Experiments

| Mode | Purpose |
|---|---|
| Local rules baseline | Simple volume and velocity signals on an account's home-bank view |
| Local graph-aware scoring | Assess the impact of graph and behavioral signals available to the home bank |
| Cross-bank graph-aware scoring | Evaluate the additional visibility through the same detection method at its development-calibrated threshold |
| Optional anomaly model | Measure the incremental value of the experimental learner |

Evaluate the same set of accounts and time cutoffs for the three main modes. Aggregate the home-bank score once per account. Compare at the declared thresholds and optionally at matched alert count, with precision-recall plots if time allows. Include positive and negative counts and preserve the thresholds during held-out evaluation.

Report account-level precision `TP/(TP+FP)`, recall `TP/(TP+FN)`, F1, false-positive rate `FP/(FP+TN)`, merchant-specific false positives, confusion matrix, and latency. Handle zero denominators explicitly. Record dataset size, seed, threshold, runtime hardware and timing definition with the results. Distinguish pipeline compute time from API response time. Use multiple independent seeds if feasible and report their results.

### Aspirational engineering targets

- Recall of at least 80% and precision of at least 80% on the held-out synthetic scenario set.
- Reduce merchant false positives and improve detection in shared-view mode relative to local baselines.
- Score a benchmark of roughly 1,000 accounts and 10,000 transactions in under two seconds on the development machine, or report the measured limit.
- Provide interactive filtering and smooth replay on the smaller demo dataset.

These are targets. Report the observed outcomes even when they fall short, and explain the synthetic-data limitations. A complete reproducible evaluation carries more credibility than an ambitious unsupported metric.

### Functional acceptance checklist

- [ ] A clean environment can start the application using the documented commands.
- [ ] The selected scenario resets reproducibly and transactions appear at the correct simulated time.
- [ ] Bank-specific visibility correctly limits external transaction information.
- [ ] Cross-bank risk evidence links to the correct transactions, timestamps and accounts.
- [ ] Merchant comparison works with visible reasons and actual scores.
- [ ] Ground-truth labels are available only to evaluation and explicit benchmark results.
- [ ] Path traversal respects time order, allocation limits and graph expansion bounds.
- [ ] Evaluation counts and metric calculations are verified on known examples.
- [ ] The UI handles loading, empty graphs, missing accounts, and API errors.
- [ ] The deployed or locally packaged demo works without paid external services or real bank credentials.
- [ ] The public repository or judge-accessible private repository and final seven-slide PPT are ready by the hackathon deadline.

## 9. Remaining-time roadmap (IST)

The planning time is approximately 4:05 PM on December 19. The official build cutoff is December 20 at 10:00 AM IST, and submission closes at 11:00 AM IST. Allow at least one hour before the cutoff for final checks, demo recording, and packaging. Rehearse the primary story before freezing features.

| Time | Milestone | Exit condition |
|---|---|---|
| Dec 19, 16:15–17:00 | Bootstrap and contracts | Git initialized locally, app skeleton starts, shared API schemas and sample graph fixed. |
| 17:00–19:00 | Synthetic dataset and graph | Reproducible sample bank events and account neighborhoods are available through an endpoint. |
| 19:00–21:30 | Detection and evidence | First score, stable reason codes, bank visibility and merchant comparison pass basic tests. |
| 21:30–00:00 | Integrated investigator UI | Risk queue, graph, account detail and filters point to real backend data. |
| Dec 20, 00:00–02:00 | Evaluation and core demo | Held-out labels, baselines, confusion matrix and actual demo metrics are computed. |
| 02:00–04:00 | Replay and interaction polish | Simulation replay, evidence highlighting and the main scripted incident work end to end. |
| 04:00–06:00 | Deployment and reliability | Deployment smoke test, local fallback, core test suite and instructions work. |
| 06:00–07:30 | Seven-slide PPT and demo assets | Required slide sequence authored, actual metric screenshots inserted, repository prepared. |
| 07:30–09:00 | Rehearsal and feature freeze | Three-minute demonstration succeeds from fresh start, with fallback recording ready. |
| 09:00–10:00 | Final checks and packaging | Final code before build cutoff, commit/tag, accessible artifact links and project details prepared. |
| 10:00–11:00 | Submission window | Submit official form as soon as available, verify receipt and judge access before 11:00 AM. |

If time gets tight, finish dataset, graph-aware scoring, shared visibility, merchant comparison, evaluation and PPT first. Anomaly learning and case export are optional. Deployment is desirable under the official rules, and the local version must remain easy to run.

### Team ownership

This plan assumes one to four builders, using a shared contract. If working alone, follow the roadmap sequentially. For a team, split responsibilities among graph/scoring, simulator/evaluation, frontend/UX, and integration/deployment/presentation. Merge small increments and keep a known-working demo throughout. Declare actual contributions in the project details.

## 10. Three-minute judge demonstration

| Time | Action |
|---|---|
| 0:00–0:30 | Explain the challenge and open a preloaded fictional cross-bank case. Show the bank-only visibility and its alerts. |
| 0:30–1:00 | Switch to shared visibility and reveal connected accounts across multiple banks. |
| 1:00–1:40 | Replay an illustrative ₹50,000 transfer and inspect the downstream evidence, risk score, and timestamped transactions. |
| 1:40–2:10 | Compare a legitimate high-volume merchant with the flagged candidate. Explain evidence that contributes to the difference. |
| 2:10–2:40 | Open Evaluation and compare measured precision, recall, merchant false positives and latency across experiments. |
| 2:40–3:00 | Summarize the analyst workflow, social impact and possible pilot/enterprise integration roadmap. |

Prepare a deterministic demo URL or start state and rehearse it on the deployed environment. Capture a short backup recording once the demo is reliable. Use actual screenshots and observed metrics in the presentation.

## 11. Mandatory seven-slide PPT

1. **Problem Statement** — FIN06, fragmented transaction visibility and legitimate merchants resembling suspicious accounts. Show a simple multi-bank flow visual.
2. **Proposed Solution** — MuleTrace, the shared graph, explainable evidence, merchant comparison and live demo screenshot.
3. **Target Users** — Bank fraud teams, payment-fraud operations, AML investigators and smaller financial institutions. Describe how their decisions improve.
4. **Technical Approach** — Synthetic generator, graph analytics, risk features, evidence extraction, API and UI. Include actual comparative evaluation outcomes.
5. **Market & Business Potential** — Conceptual B2B analytics SaaS or institution-hosted deployment, with licensing and integration/support options. Explain potential analyst time savings and prioritization value. Validate assumptions before making market-size or ROI claims.
6. **Scalability & Future Scope** — Event ingestion, incremental graph processing, bank-local feature extraction, access controls, authorized participation and institution pilots. Describe privacy-preserving data collaboration as a future research/design problem.
7. **If We Had More Time** — Blind tests with more synthetic scenarios, drift monitoring, stronger calibration, investigator feedback, independent control evaluation and an authorized partner-led pilot.

Keep slides concise. Use the live graph and merchant comparison as the main visual proof. Cite primary references and distinguish prototype results from future opportunities.

## 12. Business and impact measurement

The product thesis is an investigation analytics service for financial institutions, with banks or payment service providers as potential buyers. A future pilot would measure time to investigate, review workload, analyst agreement, false-positive burden, detection coverage and integration costs. The social-good outcome is reducing harm from payment fraud while treating legitimate people and businesses fairly.

To investigate the added value of institution collaboration, measure the number of distinct planted mule accounts and networks surfaced in shared mode, the difference in merchant false-positive rate, and the time an investigator needs to understand the evidence in the demo. The prototype produces synthetic experiment results. A real deployment would require appropriate authority, governance, access controls, data quality validation, privacy engineering and independent model evaluation.

## 13. Final submission checklist

- [ ] Official problem ID FIN06 and project name MuleTrace included in project details and repository README.
- [ ] Original implementation and external references appropriately attributed.
- [ ] Repository link and instructions tested from a clean checkout; judges have access if private.
- [ ] Mandatory seven-slide PPT with correct titles and verified screenshots/metrics.
- [ ] Deployed link tested, if available; reproducible local run included.
- [ ] Team names, registration details and contributions ready for the official form.
- [ ] All application data and recorded demo content are fictional; no real credentials, OTPs, PINs or sensitive evidence.
- [ ] Final build complete before 10:00 AM IST on December 20.
- [ ] Submission confirmed before 11:00 AM IST on December 20.

Source for challenge and event requirements — HACKDAY 2.0 Official Problem Statements, pages 2 and 6, and the DECODEP guideline update provided by the participant.
