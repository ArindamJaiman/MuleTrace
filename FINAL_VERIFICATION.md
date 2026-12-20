# MuleTrace V2 — Final submission verification

**HACKDAY 2.0 · FIN06 · Team Caffeine · Arindam Jaiman**

Submission repository — [ArindamJaiman/MuleTrace](https://github.com/ArindamJaiman/MuleTrace).

Public live demo — [https://muletrace-five.vercel.app](https://muletrace-five.vercel.app) (Vercel Hobby, active plan verified).

## Final acceptance checks

| Check | Result |
|---|---|
| Backend regression and novelty suite | **15 passed** |
| Fresh SQLite initialization | Six scenarios seeded; temporary database can be removed with no open-connection lock |
| TypeScript and Vite production build | **Pass**; initial JavaScript chunk approximately 597 kB, with a nonblocking bundle-size warning |
| Browser production-server verification | **13 checks passed, zero application console errors**; includes narrow viewport and independent sessions |
| Vercel public deployment | **Ready**; public HTML and API returned HTTP 200. The production alias requires no sign-in. |
| Live Vercel browser and HTTP verification | **13 browser checks passed, zero application console errors; 9 API check groups passed.** All four innovations and pooled evaluation results reproduced. |
| Additional deployed interactions | Transaction replay and pause, graph filtering, legitimate-merchant and flash-sale comparison verified directly in the browser. |
| Reproducible evaluation | Two fresh hash-seed processes matched aggregate outcomes; independent per-account scores, risk levels, reasons, evidence and Isolation Forest scores also matched |
| PPT | Introductory cover plus all seven mandatory titles in official order, Team Caffeine and Arindam Jaiman included; all eight slides rendered in Microsoft PowerPoint and visually inspected |
| Verification screenshots | Nine current application screenshots captured directly from the public production deployment and retained in `docs/screenshots/` |
| Docker | Build/run unverified because Docker Desktop Linux engine was unavailable; native production-style application verified |

## Four verified innovations

| Feature | Verified behavior |
|---|---|
| Cross-Bank Evidence Reveal | Initial local scope conceals shared outcomes; switching scope exposes additional evidence and reconciles the score delta. Switching to another local bank clears the earlier reveal. |
| Early Detection Timeline | Operational risk policy is applied to chronological observations; the case view now ends at its selected replay cutoff, including start-time and invalid-cutoff regression checks. |
| Blind Merchant Challenge | Independent synthetic cohort and concealed pair profiles; selecting an account reveals the evaluation label, reset restores the challenge, and merchant ablation is evaluated. |
| Collaborative Evidence Packet | JSON preview and download work; opaque token and checksum present; amounts are omitted by default and names and notes are excluded. |

Additional final fixes include SQLite connection closure, replay-cutoff validation, clearing shared reveal state when changing local bank, and guarding stale case responses. The submission description, README, evaluation report, screenshots, deck and runbook were updated with the final V2 metrics and confirmed team identity.

## Final observed results

Frozen operational rule — risk index at least 65 with at least two independent evidence families. Synthetic cohorts only.

| Evaluation cohort | Precision | Recall | F1 | Merchant false alerts |
|---|---:|---:|---:|---:|
| Held-out seed 2026 | 100.0% | 82.6% | 90.5% | 0/24 |
| Held-out seed 777 | 92.3% | 83.7% | 87.8% | 0/23 |
| Blind seed 314159 | 78.1% | 100.0% | 87.7% | 1/25 |
| Pooled, excluding dev | **90.8%** | **86.8%** | **88.8%** | **1/72** |

Pooled confusion matrix: TP 99, FP 10, TN 686, FN 15. The final evaluation benchmark measured median 309.53 ms and p95 390.12 ms across three trials on 1,006 accounts and 10,285 transfers. Investigation scoring is synthetic and does not establish production performance. In the held-out 12-hour timeline experiment, 19 of 46 planted accounts were alerted exclusively under shared visibility; 19 triggered in both views, eight in neither, and none in local-only. Median lead time for jointly detected accounts was zero minutes at this sampling resolution.

## Submission package

- [PowerPoint](MuleTrace_FIN06.pptx) — requested introductory cover and seven mandatory topic slides.
- [Project README](README.md) — setup, architecture, screenshots and reproducibility.
- [Demo runbook](docs/DEMO_RUNBOOK.md) — suggested three-minute live demonstration.
- [Submission form copy](docs/SUBMISSION_DETAILS.md) — team and project fields to enter directly; no separate attachment required.
- [Evaluation report](EVALUATION_REPORT.md) and [raw evaluation artifact](data/eval_results.json).

Local run after installing dependencies and building the frontend:

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000 for a local fallback. For submission use the public Vercel production URL above and the GitHub repository. The free-tier function uses instance-local SQLite temporary storage; analysis remains reproducible and demo session notes and choices may reset when an instance recycles. The official submission form opens at 10:00 AM IST and closes at 11:00 AM IST. Submit the repository URL, deployed link, presentation, and basic project/team information directly in the official form.
