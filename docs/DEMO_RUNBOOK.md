# MuleTrace V2 — Three-Minute Judge Demonstration Runbook

**Challenge:** HACKDAY 2.0 · FinTech for Social Good · **FIN06** (Cross-Bank Mule Network Detection — Graph Demo)  
**Live demo:** [https://muletrace-five.vercel.app](https://muletrace-five.vercel.app)

**Local fallback:** `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000` → `http://localhost:8000`

**Demo Scenario:** `demo_main` (seed `42`, opaque IDs, starts in **`INDUS` Bank-Only View**)

---

## Scripted Timeline (Exact Tested V2 Clicks)

### 0:00 – 0:25 | Bank-Only Blind Spot
- Click **Network Explorer** in the left rail (starts in **`INDUS`** scope; zero shared scores leaked!).
- Point out: **`INDUS Scope — 685 external tx hidden.`** and **`MT-I-5816` (`QuickSettle Ventures`)** at **`MONITOR 62.5`**.

### 0:25 – 1:05 | Cross-Bank Evidence Reveal (Novelty A) + Bank Swimlanes
- Click **`Reveal Cross-Bank Evidence`** in the right inspector.
- Point out:
  - Reconciled **`Before 62.5 → After 88.1 (+25.6)`**, **`+685 tx · +25 accts · clip adj: 0.00 (err 0)`**.
  - Exact per-family deltas: **Suspicious network topology `+8.3`**, **Counterparty concentration `+9.4`**, **Cross-bank layering context `+7.8`**.
  - **Dashed teal newly revealed edges** on the graph (visible independently of color).
- Click **`Swimlane View`** to organize the graph cleanly into 4 horizontal bank lanes (`INDUS`, `SOVRN`, `KAVRI`, `ARAV`).
- *(Bonus: Shift+Click bank chips in the top bar to demonstrate partial 2- or 3-bank collaboration subsets!)*

### 1:05 – 1:35 | ₹50k Replay & Early Detection Timeline (Novelty B)
- Click **`Replay ₹50k Transfer`** (or **`Jump: ₹50k Event`**) and briefly press **`Play`** to show chronological playback.
- Click **`Open Case, Timeline & Packet`** → highlight **`Conserved (Δ=0 paise)`** on the globally time-ordered flow ledger (`TX-HERO-50000`).
- If replay is paused early, return to Network Explorer and scrub to the end of the scenario for the full case. Open Case again, then click **`Detection Timeline`** to show the home vs shared trajectory through the selected observation cutoff.

### 1:35 – 2:05 | Blind Merchant Challenge Lab (Novelty C)
- Click **`Merchant Lab`** in the left rail (`challenge_blind`, seed `314159`).
- Select **`PAIR-01`** (`MT-I-9445` vs `MT-A-4282`, both 11 unique senders, names/types concealed!).
- Toggle **`Merchant Context: DISABLED (Ablation)`** to show real live recomputed retail offset impact.
- Click **`Prioritize Account A`** to reveal synthetic ground truth and whether the model agreed.

### 2:05 – 2:25 | Minimal Collaborative Evidence Packet (Novelty D)
- Return to **Case Detail** → click **`Evidence Packet`** tab.
- Show **`display_name`, `analyst_notes`, `unrelated_counterparties`, and `exact_amounts` stripped by default**, toggle **`Include exact amounts`** to watch the allowlisted JSON and **SHA-256 checksum** update live, and show the **Recipient-Side Preview**.

### 2:25 – 3:00 | Evaluation Lab V2 (Operational Policy, Ablations & Pooled Seeds)
- Click **`Evaluation Lab`** (defaults to **`Operational (≥65 + ≥2 fam)`** on **`eval_heldout`, seed `2026`**):
  - **Cross-Bank Graph-Aware (Op):** `P=100.0%`, `R=82.6%`, `F1=90.5%`, `mFP=0/24` (`38` alerts)
  - **Local Graph-Aware (Op):** `P=100.0%`, `R=39.1%`, `F1=56.2%`, `mFP=0/24` (`18` alerts)
  - **Pooled Held-Out + Blind (3 cohorts):** `TP=99, FP=10, FN=15` → **`P=90.8%, R=86.8%, F1=88.8%, mFP=1/72`**
  - **Feature Ablation:** Removing cross-bank context drops F1 by **`-21.9 pp`**!
  - **Cohort Detection Timing (12h grid):** `19` both detected, **`19` shared-only**, `0` local-only, `8` neither (censored).
  - **10K-tx Benchmark (3 trials):** `1,006` accts / `10,285` tx → **`309.53 ms` median** on the final rerun (`p95 390.12 ms`, `< 2s` target).
- Close on social impact (protecting honest merchants & empowering smaller banks) and realistic roadmap (streaming graphs, RBAC, privacy-preserving pilots).
