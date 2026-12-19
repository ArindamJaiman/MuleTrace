# HANDOFF (V2) — MuleTrace (`FIN06` · HACKDAY 2.0)

**Updated:** `2026-12-19T20:15+05:30` (IST) · **Build Cutoff:** `2026-12-20T10:00+05:30` · **Submission Close:** `2026-12-20T11:00+05:30`  
**Workspace:** `C:\Users\Mr.Jaiman's Laptop\Desktop\HACKDAY2.o` · **Branch:** `main`  
**Companion Audit Report:** [`EVALUATION_REPORT.md`](EVALUATION_REPORT.md)

## Quick Status
- **14/14** backend regression & novelty tests (`pytest backend/tests/test_engine.py -v`) — **PASS**
- **Two-process determinism** (`PYTHONHASHSEED=1` vs `424242`) — **PASS**
- **Frontend V2 build** (`npm run build --prefix frontend`) — **PASS** (initial chunk cut 48% to `596.58 kB`, lazy tabs, offline-clean!)
- **11/11 Playwright E2E checks** (`python scripts/capture_screenshots.py`) — **PASS** (**0 console errors**, 9 fresh `1440×900` PNGs in `docs/screenshots/`)
- **7-slide editable PPT** (`MuleTrace_FIN06.pptx`) — **GENERATED** (100% V2 metrics + live screenshots `03_network_reveal.png`, `09_evaluation_lab.png`, `08_blind_challenge.png`)
- **Historical V1 eval preserved:** `data/eval_results_v1_historical.json`

## Key V2 Commands
```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000   # Serve API + compiled SPA on :8000
python -m pytest backend/tests/test_engine.py -v         # 14 backend tests
python scripts/run_evaluation.py                         # Determinism + 4 cohorts + 10K benchmark → data/eval_results.json
python scripts/capture_screenshots.py                    # 11 Playwright E2E checks + 9 fresh PNGs
python scripts/build_ppt.py                              # Rebuild MuleTrace_FIN06.pptx
```

## Remaining User-Owned Actions
1. Fill `[TEAM NAME / MEMBERS / REGISTRATION ID]` in `MuleTrace_FIN06.pptx` and `docs/SUBMISSION_DETAILS.md`.
2. Push `main` to a judge-accessible GitHub repository (`git remote add origin <URL> && git push -u origin main`).
3. Optionally test `docker build -t muletrace . && docker run -p 8000:8000 muletrace` outside the sandbox and/or deploy publicly.
4. Visually review `MuleTrace_FIN06.pptx` in PowerPoint/LibreOffice and optionally record a 3-min backup demo following `docs/DEMO_RUNBOOK.md`.
5. Submit the official HACKDAY 2.0 form before **11:00 AM IST, Dec 20, 2026**.
