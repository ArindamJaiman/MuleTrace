# MuleTrace — Three-Minute Judge Demonstration Runbook

**Challenge:** HACKDAY 2.0 · FinTech for Social Good · **FIN06** (Cross-Bank Mule Network Detection — Graph Demo)  
**Target URL (Local):** `http://localhost:8000`  
**Demo Scenario:** `demo_main` (seed `42`) · Default Cutoff: `Dec 16, 2026 23:30 IST`

> **Pre-Demo Check (10 seconds before presenting):**
> 1. Start the server: `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000`
> 2. Open `http://localhost:8000` at 1440×900 (or fullscreen browser).
> 3. Confirm top bar reads **`SYNTHETIC SIMULATION`**, scenario **`Demo Scenario — Cross-Bank Mule Ring (seed 42)`**, and scope **`Shared View`**.

---

## Scripted Timeline (Exact Tested Clicks)

### 0:00 – 0:30 | Problem & Single-Bank Blind Spot
- **Action:** Click **Network Explorer** in the left rail, then click **`INDUS`** in the top Visibility switcher.
- **What Judges See:**
  - Amber banner: **`INDUS Bank-Only View — 685 external transactions hidden.`**
  - `MULE-IND-001` (`QuickSettle Ventures`) shows score **`62.5 (MONITOR)`**.
  - External counterparties appear with dashed outlines; downstream hops across `SOVRN → KAVRI → ARAV` are completely invisible.
- **Talk Track:** *"In real payment ecosystems, each bank only sees transactions touching its own accounts. Under Indus Crest Bank's isolated view, 685 external transfers are hidden and this suspected relay account stays capped at Monitor."*

### 0:30 – 1:00 | Shared Cross-Bank Visibility Reveal
- **Action:** Click **`Shared View`** (or **`Reveal Shared`** on the amber banner).
- **What Judges See:**
  - Full 4-bank directed graph lights up (`INDUS` sky, `SOVRN` indigo, `KAVRI` teal, `ARAV` slate).
  - `MULE-IND-001` jumps from **`62.5 (MONITOR)` → `88.1 (HIGH)`** (**`+25.6 pt lift`**), showing the exact Home vs. Shared delta in the right inspector drawer.
- **Talk Track:** *"Switching to Shared Cross-Bank View immediately reveals the coordinated 4-bank pass-through chain and return loop — elevating the exact same account by +25.6 points using transparent, explainable evidence."*

### 1:00 – 1:40 | Replay ₹50,000 Root Transfer & Evidence Highlighting
- **Action:**
  1. Click **`Replay ₹50k Transfer`** in the top bar (or **`Jump: ₹50k Event`** on the bottom timeline).
  2. Click **`Rapid pass-through behavior`** in the right inspector drawer to highlight its contributing nodes and edges in amber.
  3. Press **`Play Replay`** briefly (or scrub the timeline slider) to demonstrate chronological growth with **stable graph layout**.
  4. Click **`Open Full Case & Flow Trace`** to view the signal attribution waterfall and the time-ordered `TX-HERO-50000` downstream table (labeled **Heuristic Running-Balance Estimate**).
- **Talk Track:** *"Every risk reason maps directly to observed transaction IDs and timestamps. Here we trace the ₹50,000 transfer through four banks with conservative running-balance caps, and explicitly mark it as a heuristic estimate for human review."*

### 1:40 – 2:10 | Legitimate Merchant Comparison
- **Action:** Click **`Merchant Compare`** tab (top right of Case Detail), verify **`MULE-IND-001`** vs **`MERCH-KAV-001` (`BazaarMart Retail Hub`)**, then click **`Test Flash-Sale Merchant`** (`MERCH-IND-004`, `Solstice Flash Apparel`).
- **What Judges See:**
  - `MULE-IND-001`: **`88.1 HIGH`** (narrow funnel, rapid ~20 min dwell, multi-bank relay & loop).
  - `MERCH-KAV-001`: **`0.0 LOW`** (65+ diverse retail buyers, established tenure, scheduled daily settlement).
  - `MERCH-IND-004`: **`0.05 LOW`** (weekend flash-sale burst stress case — stays low without blind account-type whitelisting!).
- **Talk Track:** *"Volume alone causes naive rules to bury merchants in false positives. MuleTrace offsets risk only when observable payer diversity, tenure, and batched settlement cadence support legitimate commerce — never from merchant status alone."*

### 2:10 – 2:40 | Evaluation Lab (Real Held-Out Metrics)
- **Action:** Click **`Evaluation Lab`** in the left rail (defaults to **`eval_heldout`, seed `2026`, threshold `55`**).
- **What Judges See:**
  - `Local Rules Baseline`: P `22.5%`, R `34.8%`, **Merchant FP `24/24`**, Top-K Recall `10.9%`.
  - `Local Graph-Aware`: P `96.4%`, R **`58.7%`**, Merchant FP `0/24`, Top-K Recall `63.0%`.
  - **`Cross-Bank Graph-Aware`**: P **`83.0%`**, R **`84.8%`**, F1 **`83.9%`**, FPR `3.2%`, **Merchant FP `0/24`**, **Top-K Recall `84.8%`**.
  - **`Isolation Forest (Experimental)`**: P `48.4%`, R `32.6%`, Merchant FP `7/24` (honestly reported separately).
  - **1K-Account Scale Benchmark**: `1,005` accounts / `8,760` tx scored in **`~244–276 ms`** (well under the 2,000 ms target).
- **Talk Track:** *"On an independent held-out seed with overlapping distributions — and even at a matched alert budget — shared visibility boosts recall from 63.0% to 84.8% with zero merchant false positives. We also show real FP/FN errors and an experimental Isolation Forest comparison transparently."*

### 2:40 – 3:00 | Impact, Business Model & Next Steps
- **Talk Track:** *"MuleTrace reduces analyst triage fatigue and protects legitimate merchants from unfair freezes. As a conceptual B2B analytics tool for banks and smaller financial institutions, real-world rollout would move to incremental streaming ingestion, institution-hosted connectors, governance, and privacy-preserving cross-bank collaboration pilots."*

---

## Fallback Plan
- If live server cannot be opened in a browser environment, run `python scripts/capture_screenshots.py` or display the verified screenshots in `docs/screenshots/` alongside `MuleTrace_FIN06.pptx`.
- Optional exports: demonstrate **`JSON`** or **`CSV`** download button on Case Detail and saving a persistent local **`Flag Review`** note.
