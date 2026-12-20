# MuleTrace — Official Submission Details Sheet

> Team Caffeine · Arindam Jaiman. Registration ID is not required. Use this sheet as copy-ready reference for the official form; no separate team-details attachment is required.
> **Deadlines:** Build cutoff **Dec 20, 2026, 10:00 AM IST** · Submission closes **Dec 20, 2026, 11:00 AM IST**

---

## Project Metadata

- **Challenge ID:** `FIN06` — Cross-Bank Mule Network Detection (Graph Demo)
- **Track:** FinTech for Social Good
- **Project Name:** **MuleTrace — Cross-Bank Fraud Intelligence Platform**
- **One-Line Pitch:** Follow suspicious money flows across fictional banks, explain the transaction evidence behind each alert, and help fraud analysts distinguish coordinated mule activity from everyday commerce.
- **Short Description (for submission form):**
  MuleTrace is an interactive, explainable cross-bank fraud investigation platform for four fictional banks. Evidence Reveal quantifies additional visible transactions and risk contributions, Detection Timeline compares simulated alert onset, Blind Merchant Challenge evaluates difficult legitimate commerce, and scoped Evidence Packets demonstrate minimal disclosure. Under the frozen operational policy, three held-out and blind synthetic cohorts achieved 90.8% precision, 86.8% recall, 88.8% F1 and one false alert among 72 legitimate merchants. The 1,006-account, 10,285-transaction benchmark took 309.53 ms median in the final evaluation run. Scores support analyst review and flow estimates are heuristic.

## Deliverables Checklist

| Deliverable | Path / Location | Status |
|---|---|---|
| Source code (`backend/` + `frontend/`) | Workspace root | Complete & verified |
| Presentation (seven mandatory topics) | `MuleTrace_FIN06.pptx` | Editable eight-slide PowerPoint with the requested introductory cover followed by all seven mandatory topics |
| Demo Runbook (3-min script) | `docs/DEMO_RUNBOOK.md` | Ready |
| Screenshots (1440×900 live UI) | `docs/screenshots/01_*.png` – `09_*.png` | Captured from the verified public Vercel deployment |
| Reproducible Evaluation Harness | `scripts/run_evaluation.py` + `data/eval_results.json` | Verified |
| Containerized Packaging | `Dockerfile` (single FastAPI + Vite image) | Ready |
| GitHub Repository URL | [ArindamJaiman/MuleTrace](https://github.com/ArindamJaiman/MuleTrace) | Public repository |
| Deployed Demo URL (optional) | [https://muletrace-five.vercel.app](https://muletrace-five.vercel.app) | Public Vercel Hobby deployment; browser and API verification passed |

## Team & Contribution Fields

- **Team Name:** Caffeine
- **Member:** Arindam Jaiman
- **Registration ID:** Not required

## Attributions & Synthetic-Data Disclosure

- **External Primary References:**
  - Reserve Bank of India — MuleHunter.ai initiative: https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23636
  - Bank for International Settlements — Project Aurora: https://www.bis.org/project/aurora
  - Bank for International Settlements — Project Hertha: https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems
- **Open-Source Libraries:** React, TypeScript, Vite, Tailwind CSS, Cytoscape.js, Recharts, Lucide React, FastAPI, Uvicorn, Pydantic, NetworkX, NumPy, pandas, scikit-learn, pytest, python-pptx.
- **Data Disclosure:** 100% synthetic fictional banks, accounts, names, and transactions generated deterministically from fixed seeds. Zero real PII, account numbers, credentials, OTPs, or confidential bank data are used. Risk scores support human analyst review; flow attribution uses a clearly labeled heuristic running-balance estimate.
