# MuleTrace — Official Submission Details Sheet

> Fill in the bracketed **`[TEAM_...]`** fields before submitting on the official HACKDAY 2.0 form.  
> **Deadlines:** Build cutoff **Dec 20, 2026, 10:00 AM IST** · Submission closes **Dec 20, 2026, 11:00 AM IST**

---

## Project Metadata

- **Challenge ID:** `FIN06` — Cross-Bank Mule Network Detection (Graph Demo)
- **Track:** FinTech for Social Good
- **Project Name:** **MuleTrace — Cross-Bank Fraud Intelligence Platform**
- **One-Line Pitch:** Follow suspicious money flows across fictional banks, explain the transaction evidence behind each alert, and help fraud analysts distinguish coordinated mule activity from everyday commerce.
- **Short Description (for submission form):**
  MuleTrace is an interactive, explainable cross-bank fraud investigation platform built on reproducible synthetic data across four fictional banks. By comparing isolated bank-only views against shared cross-bank graph visibility, MuleTrace surfaces coordinated mule chains, fan-in/out hubs, and closed transfer loops while preventing false positives against legitimate high-volume merchants (even during flash-sale bursts). Every 0–100 risk score links directly to contributing transactions, a conservative heuristic downstream flow trace, and analyst review workflows, backed by transparent multi-seed held-out evaluation metrics (83.0% precision, 84.8% recall, 0/24 merchant FPs, ~276 ms on 1,005 accounts / 8,760 transactions).

## Deliverables Checklist

| Deliverable | Path / Location | Status |
|---|---|---|
| Source code (`backend/` + `frontend/`) | Workspace root | Complete & verified |
| Mandatory 7-slide PPT | `MuleTrace_FIN06.pptx` | Editable PowerPoint generated |
| Demo Runbook (3-min script) | `docs/DEMO_RUNBOOK.md` | Ready |
| Screenshots (1440×900 live UI) | `docs/screenshots/01_*.png` – `06_*.png` | Captured from live app |
| Reproducible Evaluation Harness | `scripts/run_evaluation.py` + `data/eval_results.json` | Verified |
| Containerized Packaging | `Dockerfile` (single FastAPI + Vite image) | Ready |
| GitHub Repository URL | `[INSERT PUBLIC OR JUDGE-ACCESSIBLE GITHUB URL]` | Action required by team |
| Deployed Demo URL (optional) | `[INSERT DEPLOYED URL OR "Local Docker / uvicorn"]` | Local fallback verified |

## Team & Contribution Fields

- **Team Name:** `[TEAM_NAME]`
- **Team Lead / Contact:** `[LEAD_NAME — EMAIL / PHONE]`
- **Member 1:** `[NAME]` — `[ROLE / ACTUAL CONTRIBUTION]`
- **Member 2:** `[NAME]` — `[ROLE / ACTUAL CONTRIBUTION]`
- **Member 3:** `[NAME]` — `[ROLE / ACTUAL CONTRIBUTION]`
- **Member 4:** `[NAME]` — `[ROLE / ACTUAL CONTRIBUTION]`
- **Registration ID(s):** `[HACKDAY 2.0 REGISTRATION ID]`

## Attributions & Synthetic-Data Disclosure

- **External Primary References:**
  - Reserve Bank of India — MuleHunter.ai initiative: https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23636
  - Bank for International Settlements — Project Aurora: https://www.bis.org/project/aurora
- **Open-Source Libraries:** React, TypeScript, Vite, Tailwind CSS, Cytoscape.js, Recharts, Lucide React, FastAPI, Uvicorn, Pydantic, NetworkX, NumPy, pandas, scikit-learn, pytest, python-pptx.
- **Data Disclosure:** 100% synthetic fictional banks, accounts, names, and transactions generated deterministically from fixed seeds. Zero real PII, account numbers, credentials, OTPs, or confidential bank data are used. Risk scores support human analyst review; flow attribution uses a clearly labeled heuristic running-balance estimate.
