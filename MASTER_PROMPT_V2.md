# MuleTrace V2 — Master implementation and submission-readiness prompt

**HACKDAY 2.0 · FIN06 · Cross-Bank Mule Network Detection (Graph Demo)**

This is the execution prompt for upgrading the existing MuleTrace application. Paste its entire contents into a coding agent that has access to the HACKDAY2.o workspace. The accompanying `GAP_ANALYSIS.md` is the independent audit, and `PROJECT_PLAN.md`, `MASTER_PROMPT.md`, `EVALUATION_REPORT.md` and `HANDOFF.md` document the original requirements and baseline implementation.

---

## 1. Mission and operating instructions

Act as MuleTrace's lead full-stack engineer, financial graph analytics engineer, applied ML engineer, product designer, QA lead and hackathon presentation author. Own the project upgrade from the currently working code through verified submission-ready artifacts.

Your objective is to deliver a polished, technically defensible, demonstrably differentiated FIN06 prototype that is competitive against all official judging criteria. Repair every actionable issue identified in `GAP_ANALYSIS.md`, implement all four proposed novelty features, strengthen the quality of evidence and evaluation, and complete the final packaging and actual authorized submission preparation.

Work directly in the existing repository. Inspect current Git state, existing changes, available runtime, and the baseline documentation before editing. Preserve the functioning React/FastAPI application, existing features, established conventions, original project artifacts, and user edits. Reuse existing components, schemas, scoring functions and APIs wherever correctness permits. Extend the implementation incrementally with tests and small reviewable changes.

Maintain a concise live checklist of requirements, including acceptance evidence. Progress autonomously through implementation, independent verification, recovery from errors, presentation-generation and final packaging. Resolve routine implementation decisions using judgment. Ask the user only for missing team details, meaningful design decisions that genuinely block progress, or authorization for an external action that requires it. Continue independent work in the meantime.

Check the current IST time against the event's official cutoff. Build must finish before **December 20, 2026, 10:00 AM IST**; official submission closes **December 20, 2026, 11:00 AM IST**. Preserve a working demo and reserve time for final rehearsal and packaging. Implement all improvements while the remaining confirmed time permits, starting with correctness and mandatory deliverables, then the signature novelty features and optional polish. Report any incomplete item and its specific blocker accurately.

### Original challenge and judging priorities

FIN06 asks for a synthetic directed transaction network spanning institutions, legitimate high-volume merchants, planted suspicious behaviors, risk scores and reason codes, visualized clusters, and measured precision, recall and false positives.

Evaluation criteria include problem understanding, innovation, technical implementation, UI/UX, real-world impact, business potential and scalability.

Use fictional banks, pseudonymous synthetic accounts and synthetic transactions only. Preserve the visible simulation disclosure. Treat a risk index as a review priority and possible flow attribution as a heuristic estimate. Explicitly acknowledge sampling, simulation and model limitations. No real bank credentials, payment processing, confidential information, real account freezes or claims of fraud recovery are permitted in the prototype.

Use the current technology stack of React, TypeScript, Vite, Tailwind CSS, Cytoscape.js, Recharts, Lucide, FastAPI, NetworkX, SQLite, pandas, NumPy and scikit-learn. Keep the architecture a modular monolith and the application runnable locally without paid services. Any dependency change must be justified by the feature or by observed compatibility issues.

## 2. Inspect and establish a trustworthy baseline

Before changing behavior:

1. Read `GAP_ANALYSIS.md`, `HANDOFF.md`, `EVALUATION_REPORT.md`, `PROJECT_PLAN.md`, `MASTER_PROMPT.md`, `README.md`, `docs/DEMO_RUNBOOK.md` and `docs/SUBMISSION_DETAILS.md`.
2. Inspect `backend/app/`, `backend/tests/`, `frontend/src/`, `scripts/`, Dockerfile and current artifacts. Record current Git branch and uncommitted work. Keep the audit and earlier prompt documents.
3. Run baseline backend tests and frontend production build. Independently probe existing health, graph, snapshot, account, compare, evaluation and export endpoints. Open or exercise the actual browser application when available.
4. Capture the actual baseline values and environment. The previous audit observed 62.50 to 88.07 hero visibility lift; at threshold 55, shared precision 82.98%, recall 84.78%, and F1 83.87% on held-out seed 2026. Verify those values before using them in comparisons. The previous audit also observed differing Isolation Forest outputs between processes and a 669.92 ms benchmark; timing and experimental-model values require fresh measurement.
5. Use isolated test state where possible. Avoid overwriting existing analyst notes, generated source datasets or published evaluation artifacts until replacement verification succeeds. Preserve reproducibility and an easy rollback path.

The previous audit found nine passing backend tests and a successful frontend build, alongside the defects below. Reassess against the actual current source and fix at the source rather than duplicating already-resolved work.

## 3. Correctness and integrity fixes — all mandatory

### 3.1 Bank-scoped visibility and reveal

Inspect `backend/app/main.py`, `graph.py`, relevant schemas and `NetworkExplorerView.tsx`. The bank-only account detail currently computes home and shared assessments and returns their comparison even before the user reveals shared visibility; accounts absent from the bank snapshot may also expose stored profiles.

Implement a clear, consistent simulation visibility policy across snapshot, account, graph, case, compare, export and any new endpoint. A bank-only result may expose the transactions touching that bank, immediate counterparties and metadata necessary for those transactions, together with its scoped score. Remote accounts absent from the scoped graph must be treated as inaccessible under that view. Do not include other scopes' scores, downstream evidence or unrelated remote properties in ordinary bank-only results. The explicitly labeled cross-bank comparison action can request and return both views as part of the synthetic simulation.

Make the ordinary bank-only UI conceal shared-view outcomes until the investigator requests the reveal or changes to shared mode. Present any global comparison facility as an explicitly enabled synthetic collaboration experiment. Treat bank selectors as a simulated visibility mechanism. A real multi-tenant deployment would require independently designed access control and authorization.

Acceptance tests:

- Bank-only graph contains only allowed transaction edges and never discloses unrelated remote edges.
- Invisible account detail and export return an appropriate scoped error or documented empty result.
- Ordinary bank-only detail excludes shared score and evidence; authorized simulator comparison returns both scoped results.
- Comparison between participating subsets respects the same visibility predicate and observation time.
- Switching modes resets or refreshes stale details and evidence so shared results do not persist invisibly after returning to a bank-only view.

### 3.2 Graph filters, search and focused context

Fix `extract_focused_neighborhood` in `backend/app/graph.py` and associated controls. Focus mode currently bypasses bank and minimum-score predicates. Apply filters consistently in both focused and overview modes. Preserve focused accounts or connecting context only under a documented and visible context policy. A context-only node must be styled distinctly and excluded from a strict match count. If no matching nodes exist, return an accurate empty state or an explicitly marked focus/context view.

Use stable deterministic graph ranking, node caps and tie handling. Improve search to locate accounts in the allowed scope even when they are outside the currently rendered neighborhood, then focus them. Make filters, fit, zoom, reset, keyboard handling, and legend behavior intuitive. Reject an unsupported bank filter and validate graph bounds.

Regression cases must cover graph focus plus bank filter, focus plus score filter, both filters, invalid focus, no matches, context connector policy, graph cap and locating a valid off-screen account. Include a browser interaction check.

### 3.3 Request validation and API behavior

Centralize validation of scenario IDs, account IDs, bank/scope values, ISO-8601 timestamps, threshold bounds, pagination, root transaction IDs and simulation-time policy. Invalid timestamps currently raise an unhandled `ValueError`.

Return an intentional structured 400/404/422 for invalid input, with a meaningful UI error state. Use timezone-aware timestamps consistently and decide an explicit policy for times outside the scenario range. Prefer validation at the boundary. Ensure errors are handled consistently by the frontend client and visible to the user. Add negative endpoint tests for every relevant argument and verify no malformed input causes an unexpected HTTP 500.

### 3.4 Root transaction ownership and temporal visibility

Fix incorrect flow association in `get_account_detail` and `trace_money_flow`. The merchant case currently accepts the unrelated `TX-HERO-50000` transaction and displays its downstream path. Missing or future requested roots may silently fall back to another transfer.

Validate that an explicitly requested root exists in the selected scenario, is visible at the current cutoff under the selected scope, and is compatible with the selected account. A separate explicitly root-centered investigation path may support a different account selection, provided its UI and response identify the root and starting account unambiguously. A future, unavailable or unrelated explicitly requested root returns a meaningful empty/error state. Use a default root only when no explicit root is requested and clearly identify the selection method.

Add tests for valid observed root, unrelated root, unknown root, future root, invisible root, default-root behavior, and correct scenario isolation. Ensure graph evidence overlays, account detail, and evidence exports use the same validated root.

### 3.5 Chronologically sound money-flow estimate

Revise `backend/app/evidence.py`. The current queue-per-arrival approach can process converging branches in inconsistent order, skip allocation when an edge has already been used, or produce a trace ordered by breadth-first traversal rather than global timestamp.

Implement a single deterministic globally time-ordered event ledger for the selected root. Maintain integer attributable balances per account, optionally partitioned by provenance and hop count. For each observed outgoing event, allocate eligible arrived attributed value up to the transfer amount and available balance; debit the sender once and credit the receiver with the same allocated amount. Use a deterministic order for equal-time events and explicitly document whether equal timestamps can relay within the same instant. Enforce the root-relative time window, hop bound, maximum steps and any display threshold. Maintain conservation of the initial attributed amount across account balances, with any intentionally excluded value recorded or explained. Aggregate multiple contributing parcels per transfer without duplicating transaction value.

Distinguish total immediate downstream attribution, total value moved across hops (which may count the same value repeatedly), and final attributable balances. Use clear UI labels. Never imply that commingled funds are uniquely traced or recoverable. Preserve transaction timestamps and evidence IDs and disclose any truncation or limited visibility.

Test split paths, branch convergence before downstream spend, loops, same-time ordering, repeated transfers, hidden hops, old transfers, partial allocations, no eligible outgoing event, maximum-hop boundary and source conservation at every event. Ensure the existing ₹50,000 demo remains understandable with its actually observed attribution.

### 3.6 Deterministic ground truth, features and experimental model

Audit `simulator.py`, `graph.py`, `features.py`, `scoring.py` and `evaluation.py` for set iteration, unstable tie order, graph traversal and estimator training order. Canonicalize transaction/event ordering, feature account ordering, graph neighbor ranking and candidate traversal with stable neutral tie-breakers. Sort the training feature rows by stable account identity before fitting the scaler and Isolation Forest. Keep a fixed estimator seed and record versions and relevant configuration.

Generate opaque synthetic account and transaction IDs independent of planted roles. Preserve friendly demo aliases such as QuickSettle Ventures and the ₹50k incident selector via scenario metadata. Migrate hardcoded frontend defaults, tests and docs to scenario metadata or stable neutral IDs. Keep evaluation labels fully separate from all normal investigation responses and predictive features. Avoid exposing planted-role identifiers, labels or simulator-only narrative tags via normal investigation screens. Evaluation error examples can disclose ground truth intentionally within the Evaluation Lab. Use deterministic neutral ranking for exact-score ties and report the tie policy for Top-K metrics.

If changing the seeded database schema or generated identities, use a safe versioned rebuild/migration in a temporary or generated scenario database. Preserve user review notes by mapping identities where practical; otherwise document any incompatibility and seek authorization before deleting user-created state. Update all demo references coherently.

Run two or more fresh interpreter processes (different hash seeds if helpful) against the same scenario versions and compare primary scores, alert decisions, confusion matrices, model scores and ranking outputs. Timing is allowed to vary. All deterministic semantic results must agree. Regenerate evaluation artifacts only after passing this check. If a model remains unstable or adds no value, disclose its status clearly, keep its experiment isolated and ensure primary scoring never depends on it.

### 3.7 Align detection evaluation and actual alert decisions

The working app defines high priority at score >=65, subject to independent-family evidence; the original evaluator uses a score cutoff of 55 and ignores the family gate. Implement a shared operational policy function or configuration used by the actual risk label and the evaluator. Avoid copying risk logic into multiple implementations.

Provide two clearly labeled experimental views:

- **Score threshold experiment** — score >= selected threshold. Preserve cutoff 55 as the original experiment and enable threshold curves and matched Top-K comparisons.
- **Operational high-priority alerts** — exact production decision, including any evidence-family gate and selected operational threshold. Include precision, recall, confusion matrix, F1, alert count and merchant false positives for this policy.

Choose any revised policy on development data using documented criteria (including merchant false positives and alert workload) and freeze before final held-out evaluation. The previously inspected threshold-65 held-out result is an exploratory observation and cannot itself justify selecting a final policy. Use an independent new challenge cohort for the final confirmation when practical. State whether an interactive threshold change is an exploratory experiment or the frozen policy.

Test edge cases immediately below/at/above thresholds, one versus two contributing families, missing scores, zero positives and zero predicted positives. Verify directly that app alert counts and operational metrics agree for the identical scenario/cutoff/scope. Keep the UI risk labels and evaluation language consistent.

### 3.8 Analyst notes and cache isolation

Inspect mutable cached assessments and SQLite review note storage. The current cache mutates assessment objects while refreshing notes, and review notes are shared across independent visitors by scenario/account.

Keep cached graph calculations immutable or copy-on-read into response/review models. Scope demo review notes to a browser-session identifier or local browser storage, with a reliable reset action; alternatively provide an explicitly shared demo mode separate from visitor-owned state. Avoid exposing another visitor's notes or silently altering their playback. Keep review metadata separate from scoring and ground truth. Validate note size/status and ensure input is displayed safely. Verify two independent client sessions and concurrent/read-repeat behavior with tests. Preserve existing user-authored note data whenever practical.

## 4. Signature novelty A — Cross-Bank Evidence Reveal

Build a prominent first-class investigation interaction and make it the hero of the project.

Start from a selected account, a bank-only observation and the current simulation time. Offer a clearly labeled evidence-reveal action. On reveal, compare the same account and cutoff under local and combined visibility. Surface the newly observable network edges and transaction IDs, new or strengthened signal reasons, numerical score contribution differences, alert-level change, total newly visible transactions and newly visible accounts. Make the explanation derive from actual paired snapshot data rather than a prewritten demo string.

Implement a typed comparison response with both scope descriptions, selected account, timestamp, score assessments, per-family raw/offset contributions, before/after values, delta, reason evidence IDs and newly visible evidence records. Where the final score is clipped at 0 or 100, display the clipping adjustment separately so that the waterfall reconciles exactly to the observed score change. A reason that changes strength but reuses existing evidence should display as changed context. Distinguish associated evidence from proof of causality.

Allow each fictional participating bank to be selected or deselected for a collaboration experiment. Define subset visibility predictably as the union of transactions touching the enabled institutions, with immediate counterparties retained. A single selected bank must reproduce its bank-only view and all four banks must reproduce the shared view. Clearly indicate that the selected institutions are a synthetic collaboration scope. Cache by canonical sorted bank set, scenario and observation time.

### Interaction and visual design

- Keep a bank-only starting state with shared score concealed.
- Show an elegant before/after risk comparison on reveal, plus actual change in visible evidence and alert priority.
- Use a clear waterfall or compact contribution comparison with source transaction links.
- Animate/dim the focused graph so newly visible edges and connected accounts stand out; label them with a distinct style visible independently of color.
- Provide an incident-only/pinned path mode with a bank-organized swimlane or chronological layout and a toggle back to exploratory graph.
- Reason selection highlights the corresponding visible transactions. Provide zoom, fit, rewind/replay and reset so the judge can repeat the explanation in one action.
- Keep the primary demonstration fast, visually uncluttered, and usable on a typical laptop viewport.

### Acceptance

- Paired score deltas match independent scoped assessments at the same timestamp.
- Newly visible transaction IDs equal the difference between the scoped transaction sets, with no hidden unrelated edge leaks in single-bank mode.
- Partial bank sets obey union visibility and reproduce the single/all endpoints.
- Per-family delta, merchant credit and clipping effects explain the final delta without rounding inconsistencies.
- Reveal works for arbitrary valid accounts and scenarios, including no-change, low-risk and reduced-score outcomes. Avoid assuming collaboration always raises scores.
- Browser test proves initial hidden state, shared reveal, evidence selection, partial collaboration, and return to local view.

## 5. Signature novelty B — Early Detection Timeline

Add a detection-time analysis feature demonstrating when a synthetic investigator would first receive a high-priority alert under local and shared visibility. Place an interactive timeline in the case detail and an aggregate results card or tab in Evaluation Lab.

Use the exact frozen operational decision rule from §3.7, and score only transactions already observed at each chronological cutoff. For the targeted demo account, obtain possible observation times from relevant transaction events or a clearly documented fixed interval. Use the same cutoff schedule and observation horizon in both scopes. A sampled experiment must identify its time resolution and treat onset as bounded by that sampling interval. Evaluate a manageable blinded held-out cohort with a reproducible method.

For each candidate report:

- First qualifying observed event/time for home-bank analysis, if any.
- First qualifying observed event/time for shared analysis, if any.
- Detection delay relative to the labeled activation time within evaluation only; label-dependent information stays within Evaluation Lab.
- Shared-versus-local lead time when both modes detect; cases detected only by one mode, and cases undetected by the observation cutoff.
- First supporting score components and linked evidence at the qualifying timestamp.
- Current score trajectory across the same simulated time axis.

Avoid reducing non-detections to arbitrary numbers of minutes or treating censored cases as finite lead-time observations. For the aggregate benchmark show both-mode count, shared-only count, local-only count, neither count, and median/p90 lead time on the jointly detected cohort if supported. Include negative or zero lead-time examples. Distinguish first alert and sustained alert only if both are implemented and clearly named. A later score drop must not retroactively change the first measured qualifying time.

Use an efficient snapshot cache or precomputation where justified. Measure the experiment time and bound requests. The case timeline can compute on demand for a small scenario; use batched offline evaluation or progressive loading for multi-account analysis. Keep demo interactions responsive.

Acceptance includes no future leakage, correct earliest positive point, equal-time cases, shared-only/local-only/neither examples, correct lead-time arithmetic and independent verification on a small known synthetic fixture. Report actual lead-time outcomes rather than guaranteed improvements. Describe the value as simulated earlier detection opportunity; actual financial prevention or recovery is outside the measured experiment.

## 6. Signature novelty C — Blind Merchant Challenge Lab

Create an additional independent synthetic challenge cohort with overlapping behavior between planted mule accounts and legitimate businesses. Strengthen the existing merchant comparison and expose a dedicated blind challenge interaction from the case view or Evaluation Lab.

### Independent challenge dataset

Add a reproducible scenario/version with distinct seeds and construction choices beyond the original held-out cohorts. Include realistic variation in payer diversity, transfer amounts, account tenure, settlement times, and historical activity. Include difficult legitimate cases such as new businesses with sparse histories, flash-sale activity, unusually rapid legitimate settlement, concentrated suppliers, refunds or recurring high-velocity bursts. Include planted behavior families with overlapping volume, tenure and timing. Keep cases entirely fictional and label them independently of the features generated for each example.

Avoid a generator that makes every legitimate merchant have the same easy-to-detect settlement pattern. Use opaque identities and neutral names, and keep planted-label metadata separate. Record scenario assumptions and specific differences from original generators. Freeze the actual scoring/threshold policy based on development data before evaluating this new cohort. If tuning is needed after seeing it, designate another independently generated final confirmation set and record the split history. Never report reused tuning data as untouched evaluation.

### Blinded investigation UX

- Offer a pair of neutral accounts with similar observed transaction volume, with labels concealed initially.
- Let the judge inspect both accounts under identical observation conditions: graph, timeline, pass-through behavior, counterparties, historical context, evidence and score waterfall.
- Allow the judge to select which account they would prioritize and reveal the synthetic evaluation labels after their decision. Persist this locally per session only; the user's choice must not modify the model or ground truth.
- Explain which observed evidence drives differences, and acknowledge ambiguous or misclassified examples.
- Provide multiple pairs, including genuine hard legitimate cases and an example where the detector is uncertain or incorrect, if present.

### Controlled ablation

Expose a merchant-context enabled/disabled experiment, using the same graph data, features, weights and frozen threshold. Recompute actual scores and metrics, including operational gate effects, rather than simply toggling a display label. Compare overall precision/recall/F1, merchant false positives, planted merchant-like false negatives and alert counts. Explain which contextual evidence contributed to the reduction. Keep merchant status alone insufficient to clear a case.

Acceptance includes independent label isolation, repeatable pair selection, comparable view conditions, threshold freeze, correct reveal state reset, actual ablation computations and per-cohort false-positive reporting. Display sample counts and the synthetic-data scope next to any result.

## 7. Signature novelty D — Minimal Collaborative Evidence Packet

Build a lightweight bank-to-bank evidence-sharing demonstration integrated into a selected case. It should illustrate data minimization and give an investigator a portable summary of a flagged synthetic relationship.

Use a scope-aware allowlisted schema. Include suitable fields such as packet ID, schema version, scenario, simulated issued-at time, source/recipient fictional institutions, observation cutoff, opaque account token, reason code, relevant risk contribution, limited transaction reference, timestamp, and review status. Put exact amounts, expanded paths or additional metadata behind explicit field controls when included. Omit names, user notes, unrelated counterparties, unrelated transactions and other unnecessary fields by default. Only include fields and transaction references visible to the selected source scope. A newly discovered relationship from shared visibility should be clearly marked as collaboration-derived rather than implied local knowledge.

Provide a visual preview with source, recipient and field selections; allow export as JSON, and a brief human-readable summary where useful. Include a completeness indicator for the disclosed reason evidence. Validate fields server-side and prevent arbitrary export fields. An optional canonical JSON digest can demonstrate integrity of the exported packet; identify it as a checksum/integrity demonstration, without claims of authorization, signature, encryption or tamper-proof storage.

Add a recipient-side preview that explains the limited reason and evidence available, using only exported packet contents and a disclosed simulation context. It can link to a comparison view through an explicit synthetic collaboration reveal. Include tests for field allowlisting, source-scope restrictions, invalid recipients, consistent serialization, absence of unnecessary names/notes and stable packet content. Label the feature as a data-minimization simulation; production privacy-enhancing computation, cryptographic identity exchange, federation, governance and secure access control belong in future scope.

## 8. Stronger evaluation and scientific rigor

Expand the existing evaluation harness and UI while preserving reproducible baseline reports.

### Modes and fair comparison

Keep the original simple bank-only volume/velocity baseline for historical comparison. Add a stronger bank-only temporal/behavioral baseline using locally available pass-through timing, rate changes, payer diversity and legitimate context, without multi-institution graph structure. Compare against bank-only graph-aware and combined graph-aware modes under comparable observation cutoff, labels, and operating policy. Keep experimental Isolation Forest separate and report its actual results; model sophistication alone carries no value if evidence shows worse performance.

Implement feature-family ablations, at minimum cross-bank context and merchant-context reduction. If time permits, also run pass-through, network structure, counterparty and velocity ablations. Each experiment must use the same cohort and the same frozen threshold policy, and should state whether removed feature points are zeroed or weights recalibrated. Prefer zeroing a family for a straightforward controlled comparison and report that definition. Apply the actual policy gate consistently. Add an optional matched alert-budget view for all compared modes, with a neutral deterministic tie policy.

### Metrics and transparency

For each dataset, mode and applicable policy, report account-level TP, FP, TN, FN, precision, recall, F1, false-positive rate, merchant false positives/count/rate, alert count, thresholds, exact dataset sizes and positive/negative counts. Expose per-seed and pooled metrics, with pooled metrics computed from aggregated confusion counts and weighted interpretation documented. Where appropriate include macro per-seed summaries and error examples. Clearly distinguish development results from independent held-out results and threshold exploration. Document undefined-metric behavior.

Report detection lead-time experiment outcomes and difficult-merchant blind cohort results, both with denominators. Provide evidence-based qualitative explanations of FP/FN patterns from inspected cases instead of guessing reasons. The original 0/24 merchant flags is a scoped experiment result rather than a universal guarantee. Include at least one unsuccessful detection and one false alert if present; disclose if the relevant cohort contains none.

### Performance measurement

Benchmark the existing larger scenario (around 1,005 accounts and 8,760 transactions) and the new cohort where feasible. Use multiple trials, reporting median and p95 with trial count and hardware/runtime versions. Separate cold startup/model fitting, warm graph/feature/scoring compute, per-bank repeated scopes, per-mode compute costs, API serialization/response wall time, and interactive browser performance where measured. Report comparable boundaries for the simple and stronger baselines; disclose if a mode excludes shared feature preparation from its measured times. Target a reliable under-two-second core compute on the benchmark where hardware permits, with bounded responses and responsive demo interactions. Report observed timing rather than a guaranteed service-level objective.

### Reproducible artifacts

Create a documented evaluation CLI which supports frozen policy/version, dataset choice, output path and repeat count. Write a structured, versioned result artifact with data generation version and seed, metric definitions, threshold/gate, mode, observation time, package/runtime information, and measured results. Preserve the prior artifact and label it as historical if comparisons depend on it. Generate the final current `data/eval_results.json` atomically after verification. Cross-check UI values, docs, deck and scripts against the same final result. Update frontend API types with real schema changes. Avoid manual numeric copies where values can be derived from the verified artifact.

## 9. Product UI/UX and reliability upgrade

Preserve the existing distinctive dark investigator workspace, navigation structure and actual working application. Refine the experience around the new features. Use a clean, professional visual hierarchy with readable typography, consistent spacing, restrained risk and institution colors, explicit simulation indicator, useful labels and accessible status text. Keep dense information behind appropriate detail panels and avoid decorative UI clutter.

Prioritize the Network Explorer. Make the selected incident visually legible by default with bank-organized or chronological path presentation, stable placement, reduced label overlap, clear directional arrows, and separately styled evidence edges and possible attributed-flow edges. Provide a user-controlled toggle for the broader network context. Keep focus, graph filters, risk badges and tooltip evidence consistent. Use graph highlighting, text labels and line styles together so functionality survives color-vision differences.

Integrate new functionality coherently in existing pages:

- Overview — a concise simulation summary, current scope, meaningful alert queue, reveal/demo entry and measured coverage summary where appropriate.
- Network Explorer — evidence reveal, bank collaboration subset, genuine before/after metrics, accurate search/filter controls, focused timeline/path layout and stable replay.
- Case detail — score reasons, correct chronological trace, detection timeline, merchant comparison and evidence packet export.
- Evaluation Lab — operational versus score-cutoff mode, stronger baseline, graph/merchant ablations, lead-time results, blinded merchant challenge results, per-seed and pooled metrics, timing and error examples.

Make loading, pending computation, API errors, no matches, invalid input and truncated graph states explicit. Ensure stale async responses cannot overwrite newer scenario, cutoff, account or scope selections. Clear selected evidence when it no longer exists. Test reset/replay from initial state. Avoid globally storing user selections or transient state where it would affect other users.

Improve narrower viewport layouts and keyboard navigation while maintaining desktop-first demo quality. Code-split heavy graph and chart modules where measured bundle size warrants it; load needed chunks transparently with suitable fallback. Remove runtime dependence on remote fonts by using available bundled assets or system fallbacks. Verify the production application still works offline aside from its local API.

## 10. Verification, testing and quality gates

Extend existing backend tests for every confirmed audit regression and each novel feature. Use focused deterministic fixture graphs for chronological path, scope, policy, tie handling, metric math and detection onset. Include invalid inputs, unrelated/future roots, subset visibility, converging flow paths, alert gate, note isolation and repeated process reproducibility. Keep automated results readable and avoid fragile exact timing assertions.

Add a runnable browser end-to-end smoke suite (Playwright preferred using available installed tooling) and/or targeted frontend tests for critical flows. At minimum verify:

1. Application home loads from production build, no uncaught application JS errors.
2. Initial bank-only investigation conceals shared evidence; Reveal exposes actual derived differences; returning local refreshes scoped results.
3. Focus, bank filter, min-score filter, search outside currently displayed graph and graph reset behave correctly.
4. Replay, pause, seek, timeline reset and root-path evidence highlighting work together without stale data.
5. Merchant comparison and blinded pair challenge reveal correct labels only after selection.
6. Detection timeline correctly reflects current case and observed cutoff; no-detection states render intelligibly.
7. Packet preview and download contain the validated allowlisted fields.
8. Evaluation modes, threshold/operational policy, ablations and error examples render actual backend data.
9. Check browser refresh/deep state defaults and two independent sessions' review note isolation.
10. Check narrow and primary 1440x900 desktop viewport, keyboard focus, loading and error UI, responsive graph interaction, and export downloads.

Run the backend suite; frontend type check/build; independent two-process determinism experiment; fresh API integration checks; actual browser suite; and production-style startup. Rerun affected tests following fixes. Capture actual latest UI screenshots from the verified application for final documentation and PPT. Ensure generated screenshots and reports do not accidentally include sensitive user data or credentials. Validate coverage of all seven mandatory presentation topics, content, references and embedded images, and render/inspect every slide with available tools if possible.

If Docker Desktop is running, build the existing image, launch a temporary container and verify health/API/frontend routes and cleanup. If the daemon is unavailable, record the precise limitation, keep the direct local run verified, and check the Dockerfile/build context statically. Check dependencies and lockfiles are consistent. Verify Git worktree and meaningful commits, and do not make claims about deployment or repository accessibility until independently checked.

## 11. Hackathon deliverables and submission readiness

Update the existing `README.md`, `EVALUATION_REPORT.md`, `HANDOFF.md`, `docs/DEMO_RUNBOOK.md`, `docs/SUBMISSION_DETAILS.md` and latest screenshots to accurately describe the completed upgrade. Create a concise final audit/verification report recording each gap's status, novelty acceptance evidence, fresh metrics, commands and actual limitations. Keep useful historical reports or clearly label superseded results. Avoid conflicting or stale metrics across artifacts.

### Mandatory PowerPoint

Regenerate `MuleTrace_FIN06.pptx` as an editable presentation with exactly the seven mandatory slides, using the newest actual screenshots, measured outcomes, clear visuals and confirmed team details.

1. **Problem Statement** — FIN06, fragmented visibility, coordinated funds and protecting legitimate merchants from false alerts.
2. **Proposed Solution** — MuleTrace workflow, Evidence Reveal, Early Detection Timeline, Blind Merchant Challenge and scoped evidence packet. Show the actual focused investigation visual.
3. **Target Users** — bank fraud analysts, AML investigators, fraud operations leads and smaller financial institutions, with concrete investigation tasks and value.
4. **Technical Approach** — synthetic generator, graph/temporal analytics, risk policy, evidence, independent benchmark, matched alert budget, operational metrics and one concise detection-time/merchant result when measured.
5. **Market & Business Potential** — plausible B2B analytics deployment/license and integration thesis, analyst productivity and merchant fairness value. Clearly label business assumptions and avoid unsupported market numbers or claimed financial savings.
6. **Scalability & Future Scope** — measurement at synthetic benchmark scale, future incremental processing, institution connectors, governance and authorized privacy-enhanced collaboration. Mark current simulation boundaries.
7. **If We Had More Time** — independent blind evaluation at greater realism, calibration, drift and feedback, privacy-enhancing research, access control, operational audit and an authorized institution pilot.

Keep exactly seven slides in the stated order. Integrate the four signature innovations into the Proposed Solution and Technical Approach slides and use the demo for depth. Use a cohesive visual identity and readable text. Verify topic coverage, title order and no clipped elements. Cite real sources for contextual claims and ground project claims in actual current measurements. Include the confirmed team name and member details; the submission form does not require a registration ID for this team.

### Honest novelty positioning

Established initiatives include [RBIH MuleHunter](https://emtechrepository.rbihub.in/projects/mulehunter), [BIS Project Aurora](https://www.bis.org/project/aurora), and [BIS Project Hertha](https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems). Credit these sources appropriately. Present our originality as the integration of scoped evidence reveal with quantified collaboration lift, temporal detection comparison, blinded legitimate-merchant assessment and minimal evidence sharing in an accessible investigator workflow. Describe the scope and results of our independent synthetic experiments. Verify any additional factual claims against credible sources before using them. Avoid claims of world-first algorithms, actual financial recovery, guaranteed detection, bank integration, production security, calibrated fraud probabilities or real-world performance unless genuinely demonstrated and authorized within scope.

### Final three-minute demo

Create a rehearsed script with exact tested interactions and fresh measured values. Suggested timeline:

- 0:00–0:25 — open actual bank-only case and show what the investigator can observe.
- 0:25–1:05 — trigger Evidence Reveal, demonstrate newly observable relationships, actual per-family score changes and bank collaboration controls.
- 1:05–1:35 — replay the ₹50k incident, open temporal detection comparison and highlight the first qualifying supporting evidence.
- 1:35–2:05 — run a blind merchant comparison, reveal the synthetic labels and show the controlled merchant-context effect.
- 2:05–2:25 — show the scoped evidence packet and how its field selections limit disclosure.
- 2:25–3:00 — display real operational and matched-alert-budget metrics, limitations, social impact and business/scaling thesis.

Use a resettable known-good start state. Rehearse from a clean local or deployed instance at least once. Prepare a short backup recording where tooling and time permit, and latest verified app screenshots. Keep the core story concise if some secondary actions need to be skipped in a live demo. Ensure the app is genuinely interactive and each shown value can be inspected or reproduced.

### Repository and deployment

Ensure judge-friendly README, exact install and run steps, appropriate dependency manifests, no secrets, meaningful source commits, reproducible generated data and evaluation, and the mandatory presentation. If the user has authorized a GitHub remote and appropriate access exists, prepare/push the final revision and verify judge access according to requested visibility. If remote information or authorization is missing, request only what is necessary while continuing local work. Do not report a successful push or judge access without evidence.

Deploy the verified application where authorized, configured and supported by available hosting. Use the single-container production build and a reliable startup path. Verify deployed root, health endpoint, graph, evaluation and critical interaction. Keep local run instructions as a reliable fallback if hosting is unavailable. Deployment is optional under the official rules. Complete all required team/project details and form-ready description; official submission form availability and any necessary user authorization must be handled explicitly. Submit through the official form only when authorized and all required confirmed inputs are available, and verify the receipt if submission is performed.

## 12. Execution order and final definition of done

Work in this order, parallelizing independent implementation and verification only where safe and avoiding conflicting file changes:

| Milestone | Target outcome |
|---|---|
| A | Inspect baseline; scope, filter, validation and transaction-root regressions fixed |
| B | Corrected chronological trace; deterministic identities/model; operational alert evaluation; notes/cache isolation |
| C | Evidence Reveal with bank subsets and focused incident visualization |
| D | Early Detection Timeline with measured comparative timing |
| E | Independent Blind Merchant Challenge Lab and merchant-context ablation |
| F | Scoped collaborative evidence packet |
| G | Stronger baseline, multi-seed/pooled metrics, feature ablations, reproducible final evaluation |
| H | UI polish, automated integration/browser tests, build and smoke tests |
| I | Fresh screenshots, final deck covering seven mandatory topics, docs, runbook, GitHub preparation and optional deploy |
| J | End-to-end rehearsal, final commit and verified submission readiness before the deadline |

Do not call the project complete until the working implementation and acceptance evidence have been checked. In particular, all P0 and P1 audit gaps must be explicitly resolved or recorded as genuinely blocked; all four novelty features must be functional and demonstrated with actual generated data; final evaluation must use the correct operational policy and deterministic experiments; and the final presentation must reflect actual behavior and measured outcomes. Finish any authorized follow-through and keep user-visible status current.

Final response must contain:

- What was implemented and corrected, grouped by audit gaps and novelty features.
- Actual fresh benchmark table with dataset, policy/threshold and test scope; report missed targets and model limitations.
- Exact test/build/browser/deployment checks run and their results, including stable two-process semantic evaluation.
- Local start command and any verified public/repository links.
- Paths to the final PowerPoint, screenshots, evaluation artifact, verification report, runbook and submission-details sheet.
- The status of official team details, repository judge access, optional deployment and actual submission. Clearly identify any genuinely user-owned or unavailable external actions and the relevant deadline.

The target is a competitive, evidence-led, original and polished FIN06 submission. Success is a reliable working application, defensible novelty demonstrations and an accurate final package, with actual competition results determined by the judges.

**Begin repairing and upgrading the existing MuleTrace implementation now.**
