# MuleTrace V2 — Cross-Bank Fraud Intelligence Platform

**HACKDAY 2.0 · FinTech for Social Good · FIN06**

**Team Caffeine · Arindam Jaiman**

**Live demo:** [muletrace-five.vercel.app](https://muletrace-five.vercel.app) — verified public Vercel Hobby deployment.

Follow suspicious money flows across fictional banks, quantify exactly what cross-bank visibility reveals, explain every risk point with transaction evidence, and distinguish coordinated mule rings from everyday commerce.

> **Disclaimer:** Every bank, account, transaction, and evaluation metric in MuleTrace is generated from reproducible **synthetic fictional data**. Risk scores prioritize human review; flow attribution uses a clearly labeled heuristic running-balance estimate; packet SHA-256 digests demonstrate canonical checksum integrity only (not encryption, signatures, or production authorization).

## Four Signature Novelties (V2)

1. **Cross-Bank Evidence Reveal (`GET /api/reveal`)** — Bank-only mode conceals shared scores until reveal. Triggering Reveal computes exact paired deltas, clipping reconciliation (`err=0`), per-family changes, newly visible transaction/account counts, and highlights newly revealed edges (dashed teal) on both force and **Bank Swimlane** layouts. Supports **partial bank collaboration subsets** (`Shift+Click` bank chips).
2. **Early Detection Timeline (`GET /api/timeline/detection`)** — Evaluates the frozen operational policy (`≥65` + `≥2` independent signal families) chronologically to compare first qualifying alert times under home-bank vs. shared visibility (never coercing undetected/censored cases to fake lead times).
3. **Blind Merchant Challenge Lab (`challenge_blind`, seed `314159`)** — Independent stress cohort with new sparse merchants, rapid-settlement flash sales, concentrated B2B wholesale vendors, aged compromised mules, and merchant-fronted loops. Conceals names, account types, and labels until the analyst chooses, with a live **Merchant-Context Ablation** toggle.
4. **Minimal Collaborative Evidence Packet (`POST /api/packets/{account_id}`)** — Allowlisted bank-to-bank JSON packet stripping names, session notes, and unrelated accounts by default, with opt-in toggles (amounts, expanded paths, timestamps, review status), recipient-side preview, and canonical SHA-256 checksum digest.

## Verified V2 Evaluation Outcomes (`data/eval_results.json`)

- **Two-process determinism (`PYTHONHASHSEED=1` vs `424242`):** **PASS** (100% identical outputs including Isolation Forest).
- **Hero Visibility Lift (`demo_main`, opaque ID `MT-I-5816`):** `INDUS` **`62.5 (MONITOR)`** → `shared` **`88.07 (HIGH)`** (**`+25.57 pt`**, **`685` hidden external tx**).
- **Operational Alert Policy (`≥65.0 + ≥2 independent families`, frozen from `eval_dev`):**

| Dataset | Local Behavioral R / F1 | Local Graph R / F1 | **Shared Graph P / R / F1** | Shared Merch FP | Shared-Only Detections |
|---|---:|---:|---:|---:|---:|
| `eval_dev` (`101`) | 45.2% / 58.5% | 38.1% / 54.2% | **94.6% / 83.3% / 88.6%** | 0/21 | 19/42 |
| `eval_heldout` (`2026`) | 50.0% / 65.7% | 39.1% / 56.2% | **100.0% / 82.6% / 90.5%** | 0/24 | 19/46 |
| `eval_heldout_b` (`777`) | 41.9% / 52.9% | 34.9% / 51.7% | **92.3% / 83.7% / 87.8%** | 0/23 | 21/43 |
| `challenge_blind` (`314159`) | 72.0% / 73.5% | 56.0% / 71.8% | **78.1% / 100.0% / 87.7%** | 1/25 | 10/25 |
| **Pooled (Held-Out + Blind)** | — | — | **90.8% / 86.8% / 88.8%** | **1/72** | — |

- **10K-tx Scale Benchmark (`benchmark_1k`, 3 trials):** `1,006` accounts / `10,285` tx → **`309.53 ms` median** (`p95 = 390.12 ms`, under the 2,000 ms target in the final evaluation run).
- **Historical V1 archive:** preserved at `data/eval_results_v1_historical.json`.

## Live V2 Screenshots (`1440×900`, 0 Console Errors)

| Cross-Bank Evidence Reveal | Bank Swimlanes Layout |
|---|---|
| ![Evidence Reveal](docs/screenshots/03_network_reveal.png) | ![Bank Swimlanes](docs/screenshots/04_network_swimlanes.png) |

| Blind Merchant Challenge Lab | Evaluation Lab V2 |
|---|---|
| ![Blind Challenge](docs/screenshots/08_blind_challenge.png) | ![Evaluation Lab](docs/screenshots/09_evaluation_lab.png) |

## Quick Start

```bash
# Single-server production run (serves API + compiled SPA at http://localhost:8000)
pip install -r backend/requirements.txt
npm install --prefix frontend && npm run build --prefix frontend
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

## Verification & Artifact Scripts

```bash
pip install playwright python-pptx
python -m playwright install chromium
python -m pytest backend/tests/test_engine.py -v   # 15 backend regression & novelty tests
python scripts/run_evaluation.py                    # Two-process determinism + 4-cohort eval + 10K benchmark
python scripts/capture_screenshots.py               # 13 Playwright E2E checks + 9 fresh PNGs (0 console errors)
python scripts/build_ppt.py                         # Regenerates the cover + seven mandatory topics in MuleTrace_FIN06.pptx
python scripts/verify_deployment.py https://muletrace-five.vercel.app
python scripts/capture_screenshots.py --url https://muletrace-five.vercel.app --output-dir deployed-screenshots
```

## Deliverables

- **Presentation (introductory cover + seven mandatory topics):** [`MuleTrace_FIN06.pptx`](MuleTrace_FIN06.pptx)
- **3-minute demo runbook:** [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md)
- **Submission details sheet:** [`docs/SUBMISSION_DETAILS.md`](docs/SUBMISSION_DETAILS.md)
- **Orchestrator evaluation report:** [`EVALUATION_REPORT.md`](EVALUATION_REPORT.md)
- **Final submission verification:** [`FINAL_VERIFICATION.md`](FINAL_VERIFICATION.md)
- **Handoff guide:** [`HANDOFF.md`](HANDOFF.md)
- **Container packaging:** [`Dockerfile`](Dockerfile)

## Vercel deployment

The React build is served as static assets and all `/api/*` requests reach the existing FastAPI application through a Python Vercel Function. The seeded graph, explainable scoring, Isolation Forest experiment, and evaluation execute on the backend. `vercel.json` and the root runtime `requirements.txt` configure the deployment; Vercel builds with Python 3.12.

The public URL passed all 13 Playwright checks and nine live API check groups. Under Vercel's Hobby runtime the synthetic SQLite store uses instance-local temporary storage, so analyst notes and challenge choices can reset after instance recycling or routing to a different instance. The seeded dataset and scoring are deterministic and don't depend on those notes. A production integration would require shared durable storage.

## Primary References

- [RBIH MuleHunter](https://emtechrepository.rbihub.in/projects/mulehunter)
- [BIS Project Aurora](https://www.bis.org/project/aurora)
- [BIS Project Hertha](https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems)
