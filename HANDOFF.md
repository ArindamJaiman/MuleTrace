# HANDOFF (V2) — MuleTrace (`FIN06` · HACKDAY 2.0)

**Updated:** `2026-12-19T20:15+05:30` (IST) · **Build Cutoff:** `2026-12-20T10:00+05:30` · **Submission Close:** `2026-12-20T11:00+05:30`  
**Workspace:** `C:\Users\Mr.Jaiman's Laptop\Desktop\HACKDAY2.o` · **Branch:** `main`  
**Companion Audit Report:** [`EVALUATION_REPORT.md`](EVALUATION_REPORT.md)

## Quick Status
- **15/15** backend regression & novelty tests (`pytest backend/tests/test_engine.py -v`) — **PASS**, including replay-cutoff and fresh SQLite startup/file-release checks.
- **Two-process determinism** (`PYTHONHASHSEED=1` vs `424242`) — **PASS**
- **Frontend V2 build** (`npm run build --prefix frontend`) — **PASS** (initial chunk cut 48% to `596.58 kB`, lazy tabs, offline-clean!)
- **13/13 Playwright E2E checks** (`python scripts/capture_screenshots.py`) — **PASS** (**0 console errors**, 9 fresh `1440×900` PNGs, including scope concealment and packet download)
- **Editable PPT** (`MuleTrace_FIN06.pptx`) — **GENERATED** (requested introductory cover plus seven mandatory topics in order, four innovations integrated, V2 metrics and public deployment screenshots)
- **Historical V1 eval preserved:** `data/eval_results_v1_historical.json`
- **Public Vercel Hobby app:** [https://muletrace-five.vercel.app](https://muletrace-five.vercel.app) — 13 live browser checks and 9 live API groups passed independently.

## Key V2 Commands
```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000   # Serve API + compiled SPA on :8000
python -m pytest backend/tests/test_engine.py -v         # 15 backend tests
python scripts/run_evaluation.py                         # Determinism + 4 cohorts + 10K benchmark → data/eval_results.json
python scripts/capture_screenshots.py                    # 13 Playwright E2E checks + 9 fresh PNGs
python scripts/build_ppt.py                              # Rebuild MuleTrace_FIN06.pptx
```

## Remaining User-Owned Actions
1. Team details are confirmed and included in the final deck and submission sheet — Team Caffeine, Arindam Jaiman.
2. Repository destination is public: [ArindamJaiman/MuleTrace](https://github.com/ArindamJaiman/MuleTrace).
3. Use the verified public Vercel app for the submission's deployment link. Local production mode remains available as fallback. Vercel instance-local SQLite may reset demo session state on recycling.
4. Optionally record a three-minute backup demo following `docs/DEMO_RUNBOOK.md`.
5. Submit the official HACKDAY 2.0 form before **11:00 AM IST, Dec 20, 2026**.
