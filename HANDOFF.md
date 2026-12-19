# HANDOFF — MuleTrace (`FIN06` · HACKDAY 2.0)

**Handoff Timestamp:** `2026-12-19T19:24+05:30` (IST)  
**Build Cutoff:** `2026-12-20T10:00+05:30` (IST) · **Submission Close:** `2026-12-20T11:00+05:30` (IST)  
**Workspace Root:** `C:\Users\Mr.Jaiman's Laptop\Desktop\HACKDAY2.o`  
**Code Baseline Commit:** `868bf58` on branch `main` (local Git repo initialized; **no remote pushed yet**)  
**Companion Report:** [`EVALUATION_REPORT.md`](EVALUATION_REPORT.md)

---

## 1. Current State Summary

All core, P1, and submission deliverables requested in `PROJECT_PLAN.md` and `MASTER_PROMPT.md` are **implemented, built, tested, visually inspected, and committed locally**. The project is runnable immediately on `http://localhost:8000` (single FastAPI server serving both `/api/*` and the compiled Vite SPA from `frontend/dist`) and packaged with a multi-stage `Dockerfile`.

### Status Snapshot
| Area | Status | Notes |
|---|---|---|
| Backend engine (`backend/app/*.py`) | **COMPLETE** | FastAPI + NetworkX + SQLite + scikit-learn; zero ground-truth leakage |
| Synthetic datasets (`data/muletrace.db`) | **COMPLETE** | 5 seeded scenarios across 4 fictional banks; integer `amount_paise` |
| Frontend console (`frontend/src/*`) | **COMPLETE** | React + TS + Vite + Tailwind + Cytoscape.js + Recharts; built cleanly |
| Automated tests (`backend/tests/test_engine.py`) | **PASS (9/9)** | Visibility lift, merchant separation, flow caps, GT isolation, math, exports, notes |
| Browser smoke & screenshots (`docs/screenshots/`) | **PASS (6/6)** | 1440×900 headless Chromium; 0 app JS console errors |
| Reproducible evaluation (`data/eval_results.json`) | **COMPLETE** | 3 seeds (`101`, `2026`, `777`) + `benchmark_1k` + matched Top-K recall |
| Mandatory 7-slide deck (`MuleTrace_FIN06.pptx`) | **COMPLETE** | 1.53 MB, 7 slides, embedded live screenshots; team fields bracketed |
| Docs (`README.md`, `DEMO_RUNBOOK.md`, `SUBMISSION_DETAILS.md`) | **COMPLETE** | Setup, API docs, 3-min script, submission form copy |
| Docker packaging (`Dockerfile`) | **WRITTEN** | Multi-stage build manifest ready; **not yet built via `docker build`** in sandbox |
| GitHub remote / public deployment | **USER ACTION** | Local `main` committed; remote push & optional host deploy require user credentials |
| Team details & backup video | **USER ACTION** | Replace `[TEAM_...]` placeholders; optionally record 3-min demo video |

---

## 2. Repository & Key File Map

```text
HACKDAY2.o/
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py          # FastAPI app, 9 endpoints, SPA static mount from frontend/dist
│   │   ├── schemas.py       # Pydantic v2 contracts (incl. matched_budget_* fields)
│   │   ├── simulator.py     # Seeded 4-bank generator (demo_main, eval_dev, eval_heldout, eval_heldout_b, benchmark_1k)
│   │   ├── data_store.py    # SQLite store; ground_truth table strictly isolated from normal APIs
│   │   ├── graph.py         # Chronological MultiDiGraph + aggregated DiGraph, scope filter, bounded neighborhoods
│   │   ├── features.py      # FIFO pass-through, 6h bursts, bounded 3–4 node cycles, chronological chain depths
│   │   ├── scoring.py       # Weighted 0–100 engine (30/25/20/15/10 − 20) + ≥2-family HIGH gate + hub cash-out pass
│   │   ├── evidence.py      # Conservative running-balance flow trace, connected-component cases, CSV export
│   │   └── evaluation.py    # 4-mode evaluator (baseline, local graph, shared graph, unsupervised Isolation Forest)
│   └── tests/
│       └── test_engine.py   # 9 pytest tests
├── frontend/
│   ├── package.json         # React 18, TS 5.7, Vite 6, Tailwind 3.4, Cytoscape 3.30, Recharts 2.15
│   ├── vite.config.ts       # /api proxy to :8000 for dev mode
│   └── src/
│       ├── types.ts         # Shared TS interfaces matching backend Pydantic models
│       ├── api/client.ts    # Typed fetch client
│       ├── utils/format.ts  # INR (paise→₹), IST (+05:30) formatting, bank colors, reason labels
│       ├── App.tsx          # Top-level state (scenario, at, scope, focus, caseAccountId)
│       ├── components/      # Sidebar.tsx, TopBar.tsx, RiskBadge.tsx
│       └── features/
│           ├── overview/OverviewView.tsx
│           ├── network/NetworkExplorerView.tsx   # Hero Cytoscape graph + replay bar + reason highlighting
│           ├── cases/CaseDetailView.tsx          # Waterfall + flow trace + SQLite notes + Merchant Compare
│           └── evaluation/EvaluationView.tsx     # Threshold slider + 4-mode cards + CM + PR curve + FP/FN table
├── scripts/
│   ├── run_evaluation.py    # Reproducible CLI evaluation → data/eval_results.json
│   ├── capture_screenshots.py # Headless Playwright 1440×900 capture → docs/screenshots/*.png
│   └── build_ppt.py         # Generates editable 7-slide MuleTrace_FIN06.pptx
├── data/
│   ├── muletrace.db         # Auto-generated SQLite DB (gitignored; rebuilt deterministically if deleted)
│   └── eval_results.json    # Committed reproducible evaluation artifact (2026-12-19T13:48:35Z)
├── docs/
│   ├── DEMO_RUNBOOK.md      # Exact 3-minute judge demo script
│   ├── SUBMISSION_DETAILS.md # Form-ready metadata + team placeholders
│   └── screenshots/         # 01_overview.png .. 06_evaluation_lab.png
├── MuleTrace_FIN06.pptx     # Final editable 7-slide deck (1.53 MB)
├── Dockerfile               # Single-container multi-stage build
├── README.md                # Full setup, architecture, metrics, screenshots
├── PROJECT_PLAN.md          # Original companion specification (retained)
├── MASTER_PROMPT.md         # Master execution prompt (retained)
├── HANDOFF.md               # This file
└── EVALUATION_REPORT.md     # Full orchestrator audit & compliance report
```

---

## 3. Exact Environment & Verification Commands

- **Runtime verified:** Python `3.12.8`, Node `v22.13.1`, npm `11.10.0`, Git `2.51.0`, Docker CLI `28.4.0` (Windows 11, Intel Family 6 Model 186).
- **Start production-style single server (API + compiled UI):**
  ```bash
  uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
  # Open http://localhost:8000
  ```
- **Run dev mode with hot reload:**
  ```bash
  # Terminal 1: uvicorn backend.app.main:app --reload --port 8000
  # Terminal 2: cd frontend && npm run dev
  ```
- **Rebuild frontend:** `npm run build --prefix frontend`
- **Run backend test suite:** `python -m pytest backend/tests/test_engine.py -v`
- **Re-run evaluation harness:** `python scripts/run_evaluation.py`
- **Re-capture UI screenshots:** `python scripts/capture_screenshots.py`
- **Regenerate 7-slide deck:** `python scripts/build_ppt.py`
- **Docker build & run (outside restricted sandbox if config access needed):**
  ```bash
  docker build -t muletrace .
  docker run -p 8000:8000 muletrace
  ```

---

## 4. API Surface Contract

| Method & Path | Purpose | Key Query/Body Params |
|---|---|---|
| `GET /api/health` | Startup & DB readiness | — |
| `GET /api/scenarios` | Scenario list & hero references | — |
| `GET /api/snapshot` | Metrics, charts, alerts, cases | `scenario`, `at`, `scope` |
| `GET /api/graph` | Bounded Cytoscape nodes & edges | `scenario`, `at`, `scope`, `focus`, `max_nodes`, `max_hops`, `min_score`, `bank` |
| `GET /api/accounts/{account_id}` | Assessment, paged txs, flow trace, scope delta | `scenario`, `at`, `scope`, `root_tx_id`, `page`, `page_size` |
| `GET /api/compare` | Side-by-side profile & signal contrast | `scenario`, `at`, `scope`, `left`, `right` |
| `GET /api/evaluation` | 4-mode metrics, CM, PR sweep, multi-seed, 1K benchmark | `dataset`, `threshold` |
| `GET /api/cases/{account_id}/export` | Download synthetic evidence report | `scenario`, `at`, `scope`, `format=json\|csv` |
| `POST /api/cases/{account_id}/note` | Save local SQLite analyst review status/note | query `scenario`; JSON `{status, note}` |

Valid `scope` values: `shared`, `INDUS`, `SOVRN`, `KAVRI`, `ARAV`. All timestamps are stored as UTC ISO-8601 (`Z`) and rendered in **IST (`Asia/Kolkata`)**.

---

## 5. Headline Verified Numbers (`data/eval_results.json`)

- **Hero Visibility Lift (`demo_main`, `MULE-IND-001`):**
  - `INDUS`-only: **`62.5 (MONITOR)`**, **`685`** external tx hidden (`500` visible tx)
  - `shared`: **`88.07 (HIGH)`** (**`+25.57 pt` lift**), `0` hidden tx (`1,185` visible tx)
  - `MERCH-KAV-001` (`BazaarMart Retail Hub`): **`0.0 (LOW)`** in both scopes
  - `MERCH-IND-004` (`Solstice Flash Apparel`): **`0.05 (LOW)`** in both scopes
- **Held-Out Evaluation (`eval_heldout`, seed `2026`, frozen threshold `55.0`, +46/−248, 24 merchants):**
  - `cross_bank_graph_aware`: P `82.98%`, R `84.78%`, F1 `83.87%`, FPR `3.23%`, Merch FP **`0/24`**, Top-47 Recall **`84.78%`**, latency `40.8 ms`
  - `local_graph_aware`: P `96.43%`, R `58.70%`, F1 `72.98%`, FPR `0.40%`, Merch FP **`0/24`**, Top-47 Recall **`63.04%`**, latency `163.5 ms`
  - `local_rules_baseline`: P `22.54%`, R `34.78%`, F1 `27.35%`, FPR `22.18%`, Merch FP **`24/24`**, Top-47 Recall **`10.87%`**, latency `0.39 ms`
  - `isolation_forest` (exp.): P `48.39%`, R `32.61%`, F1 `38.96%`, FPR `6.45%`, Merch FP **`7/24`**, Top-47 Recall **`50.00%`**, latency `6.98 ms`
- **Scale Benchmark (`benchmark_1k`, seed `9001`):** `1,005` accounts, `8,760` tx → **`276.21 ms`** (`under_2s_target: true`, 83 high-risk).

---

## 6. Known Limitations & Honest Notes for Downstream Orchestrator

1. **Docker image build unverified inside sandbox:** The sandbox had `Access denied` reading `~/.docker/config.json`; `Dockerfile` is written and standard, but `docker build` has not been executed end-to-end yet.
2. **Offline font warning:** `frontend/index.html` links Google Fonts (`Inter`, `JetBrains Mono`); in offline environments Chromium logs `ERR_NAME_NOT_RESOLVED` and cleanly falls back to system sans/mono. Zero app functionality impact.
3. **Second held-out seed precision slightly below 80%:** On `eval_heldout_b` (seed `777`, threshold `55.0`), `cross_bank_graph_aware` achieved Precision **`78.85%`** (1.15 pp under the 80% aspirational target) with Recall **`87.23%`** and `0/23` merchant FPs. Reported honestly; not cherry-picked.
4. **Account ID naming note for `MASTER_PROMPT.md` §4:** In `demo_main`, planted accounts use readable prefixes (`MULE-*`, `MERCH-*`, `ACC-*`, `HUB-*`) for demo clarity. The detection engine (`features.py`, `scoring.py`) **never reads account IDs or `pattern_id`** — all scoring is purely behavioral/topological, and `eval_*` datasets use separate prefix families (`EVA-MCH-*`, `EVA-MFO-*`, `EVA-MLC-*`, `EVA-MLS-*`) strictly for ground-truth inspection in Evaluation Lab.
5. **No frontend Vitest suite:** Verification relies on TypeScript strict build (`tsc -b`), 9 backend `pytest` tests, live HTTP smoke tests across all endpoints, and Playwright headless Chromium screenshot/console verification across all 6 screens.
6. **Remaining minor polish opportunities (optional, low priority):** Code-split Vite chunk (>500 kB warning from Cytoscape + Recharts bundle), inspect `MuleTrace_FIN06.pptx` visually in PowerPoint/LibreOffice for any font metric shifts across OSes, and record a 3-min backup video.

---

## 7. Next Action Queue (Ordered for User / Orchestrator)

1. **[Optional QA]** Verify `docker build -t muletrace . && docker run -p 8000:8000 muletrace` outside the sandbox.
2. **[Required before submission]** Fill `[TEAM NAME / MEMBERS / REGISTRATION ID]` in `MuleTrace_FIN06.pptx` (Slides 1 footer & text line) and `docs/SUBMISSION_DETAILS.md`.
3. **[Required before submission]** Create a GitHub repo, run `git remote add origin <URL> && git push -u origin main`, and confirm judge access.
4. **[Optional]** Deploy the single Docker image to Render / Railway / Fly.io / Cloud Run; otherwise note local fallback (`uvicorn backend.app.main:app --port 8000`).
5. **[Recommended]** Visually open `MuleTrace_FIN06.pptx` and record a 3-minute backup demo following `docs/DEMO_RUNBOOK.md`.
6. **[Deadline]** Freeze code before **10:00 AM IST, Dec 20, 2026**; submit form before **11:00 AM IST, Dec 20, 2026**.
