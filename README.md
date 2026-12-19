# MuleTrace — Cross-Bank Fraud Intelligence Platform

**HACKDAY 2.0 · FinTech for Social Good · FIN06**

Follow suspicious money flows across fictional banks, explain the transaction evidence behind each alert, and help fraud analysts distinguish coordinated mule activity from everyday commerce.

> **Disclaimer:** Every bank, account, transaction, and metric in MuleTrace is generated from reproducible **synthetic fictional data**. No real credentials, bank records, or personal information are used. Risk scores prioritize human review; heuristic flow traces are approximate running-balance estimates.

## Key Capabilities

- **Multi-Bank Synthetic Simulator** (`demo_main`, `eval_dev`, `eval_heldout`, `eval_heldout_b`, `benchmark_1k`): deterministic seeded transactions in integer `amount_paise` across four fictional banks (`INDUS`, `SOVRN`, `KAVRI`, `ARAV`), including a hero ₹50,000 cross-bank pass-through chain, fan-in/fan-out consolidation hub, 3-bank closed loop, high-volume legitimate retail merchant, weekend flash-sale stress merchant, and low-signal mule pairs.
- **Bank-Only vs. Shared Cross-Bank Visibility**: switch seamlessly between any single bank's view (where external-to-external hops are hidden) and the shared cross-bank view to observe how risk scores and network motifs change (`MULE-IND-001` jumps from **62.5 MONITOR** in `INDUS`-only to **88.1 HIGH** in `shared` view).
- **Explainable Detection Engine (0–100)**:
  - Pass-through behavior (max 30 pts)
  - Network structure: multi-hop chains, bounded 3–4 node chronological loops, and linked downstream hub payouts (max 25 pts)
  - Counterparty concentration / fan motifs (max 20 pts)
  - Velocity / behavioral spikes (max 15 pts)
  - Cross-bank context (max 10 pts)
  - Supported retail context reduction (up to −20 pts, earned solely from observable payer diversity, tenure, and batched settlement cadence — never blind whitelisting by account type)
  - High-priority alerts (`≥ 65`) require at least two independent signal families.
- **Interactive Network Explorer (Cytoscape.js)**: stable layout across timeline replay, zoom/pan/search/filters, external counterparty dashed borders, clickable reason-code evidence highlighting, live ₹50,000 hero flow path overlay, and play/pause/scrub timeline replay displayed in **IST**.
- **Case Detail, Merchant Comparison & Exports**: signal waterfall bars, time-ordered conservative running-balance downstream flow trace, side-by-side comparison (`MULE-IND-001` vs. `MERCH-KAV-001` or `MERCH-IND-004`), persistent SQLite analyst review notes, and JSON/CSV evidence exports.
- **Transparent Evaluation Lab**: strictly isolated ground truth evaluated across four modes (`local_rules_baseline`, `local_graph_aware`, `cross_bank_graph_aware`, and experimental unsupervised `isolation_forest`), interactive threshold sweep, confusion matrices, multi-seed summary, sample FP/FN/TP cases, and a live 1,000-account / ~8,760-tx benchmark.

## Measured Held-Out Results (`eval_heldout`, seed `2026`, threshold `55`)

| Mode | Precision | Recall | F1 | FPR | Merchant FP | Matched Top-K Recall | Compute Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| Local Rules Baseline | 22.5% | 34.8% | 27.4% | 22.2% | 24 / 24 | 10.9% | ~0.4 ms |
| Local Graph-Aware | 96.4% | 58.7% | 73.0% | 0.4% | 0 / 24 | 63.0% | ~163 ms |
| **Cross-Bank Graph-Aware** | **83.0%** | **84.8%** | **83.9%** | **3.2%** | **0 / 24** | **84.8%** | **~41 ms** |
| Isolation Forest (Exp.) | 48.4% | 32.6% | 39.0% | 6.5% | 7 / 24 | 50.0% | ~7 ms |

**Scale Benchmark (`benchmark_1k`):** `1,005` accounts / `8,760` transactions scored in **~232–276 ms** (well under the 2,000 ms target).

Reproduce full multi-seed metrics and export `data/eval_results.json`:
```bash
python scripts/run_evaluation.py
```

## Screenshots & Presentation Deliverables

- **Mandatory 7-slide PPT:** [`MuleTrace_FIN06.pptx`](MuleTrace_FIN06.pptx) (regenerate via `python scripts/build_ppt.py`)
- **Three-Minute Judge Demo Runbook:** [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md)
- **Official Submission Details Sheet:** [`docs/SUBMISSION_DETAILS.md`](docs/SUBMISSION_DETAILS.md)
- **Live UI Screenshots (`1440×900`):** `docs/screenshots/01_overview.png` through `06_evaluation_lab.png` (regenerate via `python scripts/capture_screenshots.py`)

| Overview | Network Explorer (Shared View) |
|---|---|
| ![Overview](docs/screenshots/01_overview.png) | ![Network Explorer](docs/screenshots/03_network_shared.png) |

| Merchant Comparison | Evaluation Lab |
|---|---|
| ![Merchant Compare](docs/screenshots/05_merchant_compare.png) | ![Evaluation Lab](docs/screenshots/06_evaluation_lab.png) |

## API Endpoints

- `GET /api/health`
- `GET /api/scenarios`
- `GET /api/snapshot?scenario=...&at=...&scope=...`
- `GET /api/graph?scenario=...&at=...&scope=...&focus=...`
- `GET /api/accounts/{account_id}?scenario=...&at=...&scope=...`
- `GET /api/compare?scenario=...&left=...&right=...`
- `GET /api/evaluation?dataset=...&threshold=...`
- `GET /api/cases/{account_id}/export?format=json|csv`
- `POST /api/cases/{account_id}/note?scenario=...`

## Running Locally

### Quick Single-Server Run (Recommended)

```bash
# 1. Install backend dependencies
pip install -r backend/requirements.txt

# 2. Build the frontend
cd frontend
npm install
npm run build
cd ..

# 3. Start FastAPI (serves both API and compiled UI on http://localhost:8000)
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

### Development Mode (Hot Reload)

```bash
# Terminal 1 — Backend
uvicorn backend.app.main:app --reload --port 8000

# Terminal 2 — Frontend (proxies /api to :8000)
cd frontend && npm run dev
```

### Docker (Single Container)

```bash
docker build -t muletrace .
docker run -p 8000:8000 muletrace
```

## Running Tests

```bash
python -m pytest backend/tests/test_engine.py -v
```

## Three-Minute Judge Demo Flow

1. Start in **Overview** or **Network Explorer** with scope set to **`INDUS`** — note hidden external transactions and `MULE-IND-001` scored at **62.5 (MONITOR)**.
2. Click **Shared View** — observe connected accounts across all 4 banks light up and `MULE-IND-001` escalate to **88.1 (HIGH)**.
3. Click **Replay ₹50k Transfer** to inspect `TX-HERO-50000` hopping across banks, click a reason code to highlight evidence edges, and press **Play Replay** to watch activity build chronologically.
4. Click **Compare Merchant** to contrast `MULE-IND-001` side by side against `MERCH-KAV-001` (`BazaarMart Retail Hub`, **0.0 LOW**) and `MERCH-IND-004` (`Solstice Flash Apparel`, **0.05 LOW**).
5. Open **Evaluation Lab** to verify real held-out precision, recall, zero merchant false positives, confusion matrices, multi-seed consistency, and the `~244 ms` 1K-account benchmark.

## References

- [Reserve Bank of India — MuleHunter.ai initiative](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23636)
- [Bank for International Settlements — Project Aurora](https://www.bis.org/project/aurora)
