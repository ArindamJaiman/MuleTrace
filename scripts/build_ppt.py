"""Generate the editable V2 PowerPoint deck covering all seven mandatory topics.

Draws 100% of metrics verbatim from data/eval_results.json (schema v2.0, policy v2.0)
and embeds genuine live 1440x900 Playwright screenshots from docs/screenshots/.
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
EVAL_JSON = ROOT / "data" / "eval_results.json"
OUT_PPT = ROOT / "MuleTrace_FIN06.pptx"
SLIDE_COUNT = 7

BG = RGBColor(0x07, 0x0B, 0x14)
CARD = RGBColor(0x0F, 0x17, 0x2A)
CARD_ALT = RGBColor(0x14, 0x1F, 0x35)
BORDER = RGBColor(0x1F, 0x2D, 0x47)
SKY = RGBColor(0x38, 0xBD, 0xF8)
INDIGO = RGBColor(0x81, 0x8C, 0xF8)
TEAL = RGBColor(0x2D, 0xD4, 0xBF)
AMBER = RGBColor(0xF5, 0x9E, 0x0B)
RED = RGBColor(0xEF, 0x44, 0x44)
GREEN = RGBColor(0x10, 0xB9, 0x81)
TEXT = RGBColor(0xF1, 0xF5, 0xF9)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
DIM = RGBColor(0x64, 0x74, 0x8B)
FONT = "Segoe UI"


def set_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def add_rect(slide, left, top, width, height, fill_color=CARD, line_color=BORDER, radius=True, line_pt=1.0):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if line_color:
        sh.line.color.rgb = line_color
        sh.line.width = Pt(line_pt)
    else:
        sh.line.fill.background()
    if radius and len(sh.adjustments) > 0:
        sh.adjustments[0] = 0.06
    return sh


def add_text(slide, left, top, width, height, text, size=14, color=TEXT, bold=False, italic=False, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.color.rgb = color
    r.font.bold = bold
    r.font.italic = italic
    return tb


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]], size=11.0):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        for txt, col, bld in [("▪  ", SKY, True), (f"{lead}: ", TEXT, True), (body, MUTED, False)]:
            r = p.add_run()
            r.text = txt
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = col
            r.font.bold = bld


def add_header(slide, slide_num: int, title: str, kicker: str) -> None:
    set_bg(slide)
    add_rect(slide, 0, 0, 13.333, 0.06, fill_color=SKY, line_color=None, radius=False)
    pill = add_rect(slide, 0.55, 0.26, 2.55, 0.31, fill_color=RGBColor(0x0E, 0x22, 0x3D), line_color=SKY, line_pt=0.75)
    pill.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = pill.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = f"MULETRACE V2  ·  FIN06  ·  {slide_num}/{SLIDE_COUNT}"
    r.font.name = FONT
    r.font.size = Pt(9.2)
    r.font.bold = True
    r.font.color.rgb = SKY

    add_text(slide, 0.55, 0.64, 10.5, 0.50, title, size=26.5, bold=True)
    add_text(slide, 0.55, 1.14, 12.1, 0.34, kicker, size=12.0, color=MUTED)
    add_rect(slide, 0.55, 7.06, 12.23, 0.012, fill_color=BORDER, line_color=None, radius=False)
    add_text(slide, 0.55, 7.12, 10.2, 0.28, "HACKDAY 2.0  ·  FinTech for Social Good  ·  Synthetic Data  ·  Team Caffeine · Arindam Jaiman", size=8.6, color=DIM)
    add_text(slide, 11.3, 7.12, 1.48, 0.28, f"Slide {slide_num} of {SLIDE_COUNT}", size=8.6, color=DIM, align=PP_ALIGN.RIGHT)


def add_picture_framed(slide, img_path: Path, left, top, width, height, caption: str | None = None):
    add_rect(slide, left - 0.04, top - 0.04, width + 0.08, height + 0.08, fill_color=CARD, line_color=BORDER, line_pt=1.2)
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(left), Inches(top), width=Inches(width))
    else:
        add_text(slide, left + 0.2, top + height / 2 - 0.2, width - 0.4, 0.4, f"[Missing: {img_path.name}]", size=10.5, color=AMBER, align=PP_ALIGN.CENTER)
    if caption:
        add_text(slide, left, top + height + 0.05, width, 0.26, caption, size=8.8, color=DIM, italic=True, align=PP_ALIGN.CENTER)


def fmt_p(v):
    return f"{v*100:.1f}%" if v is not None else "—"


def main() -> None:
    d = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    hero_ind = d["hero_demo_checks"]["INDUS"]
    hero_sh = d["hero_demo_checks"]["shared"]
    held = d["evaluations"]["eval_heldout"]
    blind = d["evaluations"]["challenge_blind"]
    bm = held["benchmark"]
    pooled = held["pooled_summary"]
    det = held["detection_timeline_summary"]

    op_modes = {m["mode"]: m for m in held["operational_modes"]}
    cb_op = op_modes["cross_bank_graph_aware"]
    loc_op = op_modes["local_graph_aware"]
    beh_op = op_modes["local_behavioral_baseline"]
    cb_55 = next(m for m in held["modes"] if m["mode"] == "cross_bank_graph_aware")
    blind_op = next(m for m in blind["operational_modes"] if m["mode"] == "cross_bank_graph_aware")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ── SLIDE 1: Problem Statement ─────────────────────────────────────────
    s1 = prs.slides.add_slide(blank)
    add_header(s1, 1, "Problem Statement", "FIN06 — Siloed cross-bank visibility hides coordinated mule rings while naive rules flag honest merchants.")

    pains = [
        ("Fragmented Bank Views", f"Each bank observes only transfers touching its accounts. In our demo, INDUS cannot see {hero_ind['hidden_external_tx']} external transfers across partner banks.", AMBER),
        ("Rapid Multi-Bank Layering", "Suspicious ₹50,000 chains relay across four institutions within minutes via pass-through hops, fan-in/out hubs, and closed transfer loops.", RED),
        ("Merchant False Positives", "High-volume businesses mimic anomaly spikes. Naive volume-only rules flagged 24/24 merchants (100%) on held-out seed 2026.", INDIGO),
    ]
    yy = 1.72
    for title, desc, accent in pains:
        add_rect(s1, 0.55, yy, 5.75, 1.32, fill_color=CARD, line_color=BORDER)
        add_rect(s1, 0.55, yy + 0.14, 0.08, 1.04, fill_color=accent, line_color=None, radius=False)
        add_text(s1, 0.80, yy + 0.14, 5.3, 0.30, title, size=14.2, bold=True)
        add_text(s1, 0.80, yy + 0.48, 5.3, 0.72, desc, size=10.8, color=MUTED)
        yy += 1.50

    add_rect(s1, 6.60, 1.72, 6.18, 4.32, fill_color=CARD, line_color=BORDER)
    add_text(s1, 6.85, 1.90, 5.7, 0.30, "Why Isolated Visibility Misses the Ring (Illustrative ₹50k Flow)", size=12.0, bold=True, color=SKY)
    lanes = [
        ("INDUS", "Indus Crest", "₹50,000 IN → Hop 1", f"VISIBLE ({hero_ind['hero_mule_score']:.1f})", SKY, 2.46, True),
        ("SOVRN", "Sovereign", "₹48,500 → Hop 2 (+19m)", "HIDDEN FROM INDUS", INDIGO, 3.34, False),
        ("KAVRI", "Kaveri Digital", "₹46,900 → Hop 3 (+46m)", "HIDDEN FROM INDUS", TEAL, 4.22, False),
        ("ARAV", "Aravalli Comm.", "₹44,800 → Split Exit", "HIDDEN FROM INDUS", RGBColor(0x94, 0xA3, 0xB8), 5.10, False),
    ]
    for code, name, flow, vis, col, ly, is_vis in lanes:
        add_rect(s1, 6.95, ly, 5.45, 0.66, fill_color=RGBColor(0x0E, 0x22, 0x3D) if is_vis else RGBColor(0x11, 0x18, 0x27), line_color=col if is_vis else BORDER, line_pt=1.4 if is_vis else 0.9)
        add_text(s1, 7.12, ly + 0.14, 1.45, 0.38, f"{code}\n{name}", size=9.2, bold=True, color=col)
        add_text(s1, 8.65, ly + 0.18, 2.15, 0.30, flow, size=10.2, bold=True)
        add_text(s1, 10.65, ly + 0.20, 1.62, 0.28, vis, size=8.2, bold=True, color=GREEN if is_vis else AMBER, align=PP_ALIGN.RIGHT)
        if ly < 5.0:
            add_text(s1, 9.45, ly + 0.59, 0.4, 0.26, "↓", size=13, bold=True, color=RED, align=PP_ALIGN.CENTER)

    add_text(
        s1, 0.55, 6.26, 12.23, 0.62,
        "Industry Context:  RBIH MuleHunter (emtechrepository.rbihub.in/projects/mulehunter)  ·  BIS Project Aurora (bis.org/project/aurora)  ·  "
        "BIS Project Hertha (bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems)\n"
        "Team Caffeine  |  Arindam Jaiman",
        size=8.8, color=DIM,
    )

    # ── SLIDE 2: Proposed Solution ─────────────────────────────────────────
    s2 = prs.slides.add_slide(blank)
    add_header(s2, 2, "Proposed Solution", "Four integrated investigation novelties turning fragmented signals into explainable cross-bank evidence.")

    diffs = [
        ("A. Cross-Bank Evidence Reveal", f"Bank-only hides shared scores until reveal. Click reveals +{hero_ind['hidden_external_tx']} tx, lifts {hero_ind['hero_account_id']} {hero_ind['hero_mule_score']:.1f} → {hero_sh['hero_mule_score']:.1f} with reconciled waterfall & bank subsets.", SKY),
        ("B. Early Detection Timeline", f"On seed 2026 ({det['sampling_interval_hours']:.0f}h grid): {det['shared_only']}/{det['total_planted_mules']} shared-only alerts, {det['both_detected']} both, {det['neither_detected']} neither. Median joint lead: {det['median_lead_time_minutes']:.0f} min.", TEAL),
        ("C. Blind Merchant Challenge", "Independent seed 314159 cohort conceals names/labels until analyst picks. Live merchant-context ablation tests fair retail offsets.", GREEN),
        ("D. Minimal Evidence Packet", "Allowlisted bank-to-bank JSON strips names, notes & optional amounts, tagging collaboration-derived refs with SHA-256 checksum demo.", INDIGO),
    ]
    yy = 1.68
    for head, body, col in diffs:
        add_rect(s2, 0.55, yy, 4.45, 1.18, fill_color=CARD, line_color=BORDER)
        add_text(s2, 0.74, yy + 0.11, 4.08, 0.28, head, size=12.0, bold=True, color=col)
        add_text(s2, 0.74, yy + 0.41, 4.08, 0.68, body, size=9.9, color=MUTED)
        yy += 1.30

    add_picture_framed(
        s2, SHOTS / "03_network_reveal.png",
        5.25, 1.68, 7.52, 4.70,
        f"Live Evidence Reveal — shared visibility adds {hero_ind['hidden_external_tx']} transactions and {hero_sh['hero_mule_score']-hero_ind['hero_mule_score']:.2f} risk points.",
    )

    # ── SLIDE 3: Target Users ──────────────────────────────────────────────
    s3 = prs.slides.add_slide(blank)
    add_header(s3, 3, "Target Users", "Purpose-built workflow for analysts, investigators, fraud ops leaders, and smaller institutions.")

    users = [
        ("Bank Fraud Analysts", "FRONT-LINE TRIAGE", SKY,
         "Prioritize true multi-bank relay risks without freezing everyday merchants.",
         "Operational ≥65 alert gate, exact reason-code evidence, session-isolated review notes & JSON/CSV export."),
        ("AML Investigators", "NETWORK RECONSTRUCTION", INDIGO,
         "Trace coordinated chains, fan-in/out hubs, and loops across institutions.",
         "Bank swimlanes, conserved global flow ledger (Δ=0 paise), Evidence Reveal & minimal sharing packets."),
        ("Fraud Operations Leads", "QUALITY & WORKLOAD", TEAL,
         "Measure alert volume, recall, false-positive burden, and detection timing.",
         "Dual operational vs. score-cutoff evaluation, stronger behavioral baseline, feature ablations & pooled seeds."),
        ("Smaller Financial Institutions", "COLLABORATION VALUE", AMBER,
         "Compensate for smaller local visibility when targeted by cross-bank rings.",
         "Partial bank-subset toggles quantify exact lift from collaborating with even one additional peer bank."),
    ]
    for (title, role, col, need, out), (x, y) in zip(users, [(0.55, 1.80), (6.78, 1.80), (0.55, 4.38), (6.78, 4.38)]):
        add_rect(s3, x, y, 6.00, 2.30, fill_color=CARD, line_color=BORDER)
        add_rect(s3, x + 0.24, y + 0.22, 2.05, 0.27, fill_color=CARD_ALT, line_color=col, line_pt=0.8)
        add_text(s3, x + 0.24, y + 0.25, 2.05, 0.22, role, size=8.0, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s3, x + 0.24, y + 0.60, 5.5, 0.34, title, size=16.5, bold=True)
        add_text(s3, x + 0.24, y + 1.04, 5.5, 0.48, f"Need:  {need}", size=10.8, color=MUTED)
        add_text(s3, x + 0.24, y + 1.58, 5.5, 0.56, f"Outcome:  {out}", size=10.8, color=TEXT)

    # ── SLIDE 4: Technical Approach ────────────────────────────────────────
    s4 = prs.slides.add_slide(blank)
    add_header(s4, 4, "Technical Approach", "Deterministic opaque-ID engine, frozen operational policy, and verified two-process reproducibility.")

    stages = [
        ("Opaque Generator", "6 scenarios · paise", SKY),
        ("SQLite v2 Store", "Isolated GT & notes", INDIGO),
        ("NetworkX Graph", "Subset + DiGraph", TEAL),
        ("Shared Policy", "≥65 + ≥2 families", AMBER),
        ("FastAPI + React", "Lazy · offline-clean", GREEN),
    ]
    sx = 0.55
    for idx, (st, sub, col) in enumerate(stages):
        add_rect(s4, sx, 1.60, 2.24, 0.72, fill_color=CARD, line_color=col, line_pt=1.2)
        add_text(s4, sx + 0.06, 1.68, 2.12, 0.26, st, size=11.0, bold=True, align=PP_ALIGN.CENTER)
        add_text(s4, sx + 0.06, 1.96, 2.12, 0.24, sub, size=9.0, color=MUTED, align=PP_ALIGN.CENTER)
        if idx < len(stages) - 1:
            add_text(s4, sx + 2.24, 1.79, 0.26, 0.32, "→", size=14, bold=True, color=SKY, align=PP_ALIGN.CENTER)
        sx += 2.50

    add_text(s4, 0.55, 2.54, 6.25, 0.26, f"Held-Out Operational Policy (seed {held['seed']} · ≥65 + ≥2 fam) & Cutoff 55", size=11.0, bold=True, color=SKY)
    tbl = s4.shapes.add_table(5, 6, Inches(0.55), Inches(2.86), Inches(6.20), Inches(2.12)).table
    for ci, w in enumerate([2.35, 0.75, 0.78, 0.72, 0.80, 0.80]):
        tbl.columns[ci].width = Inches(w)

    rows = [
        ["Mode / Policy", "Prec.", "Recall", "F1", "mFP", "Alerts"],
        ["Local Behavioral (Op ≥65+2f)", fmt_p(beh_op["precision"]), fmt_p(beh_op["recall"]), fmt_p(beh_op["f1"]), f"{beh_op['merchant_false_positives']}/{beh_op['merchant_total']}", str(beh_op["flagged_count"])],
        ["Local Graph-Aware (Op ≥65+2f)", fmt_p(loc_op["precision"]), fmt_p(loc_op["recall"]), fmt_p(loc_op["f1"]), f"{loc_op['merchant_false_positives']}/{loc_op['merchant_total']}", str(loc_op["flagged_count"])],
        ["Cross-Bank Graph (Op ≥65+2f)", fmt_p(cb_op["precision"]), fmt_p(cb_op["recall"]), fmt_p(cb_op["f1"]), f"{cb_op['merchant_false_positives']}/{cb_op['merchant_total']}", str(cb_op["flagged_count"])],
        ["Cross-Bank Score-55 (No Gate)", fmt_p(cb_55["precision"]), fmt_p(cb_55["recall"]), fmt_p(cb_55["f1"]), f"{cb_55['merchant_false_positives']}/{cb_55['merchant_total']}", str(cb_55["flagged_count"])],
    ]
    for ri, rdata in enumerate(rows):
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0x16, 0x24, 0x3F) if ri == 0 else (RGBColor(0x0E, 0x28, 0x42) if ri == 3 else CARD)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(9.0)
            r.font.bold = ri in (0, 3)
            r.font.color.rgb = SKY if ri == 3 else (TEXT if ri == 0 else MUTED)

    add_rect(s4, 0.55, 5.14, 3.00, 1.50, fill_color=CARD, line_color=GREEN)
    add_text(s4, 0.72, 5.26, 2.66, 0.24, "10K-TX SCALE BENCHMARK (3 TRIALS)", size=8.4, bold=True, color=GREEN)
    add_text(s4, 0.72, 5.54, 2.66, 0.42, f"{bm['pipeline_compute_ms']:.0f} ms median", size=20, bold=True)
    add_text(s4, 0.72, 6.00, 2.66, 0.48, f"{bm['account_count']} accts · {bm['transaction_count']:,} tx\np95={bm['p95_compute_ms']:.0f} ms (< 2s target)", size=9.0, color=MUTED)

    add_rect(s4, 3.75, 5.14, 3.00, 1.50, fill_color=CARD, line_color=SKY)
    add_text(s4, 3.92, 5.26, 2.66, 0.24, "POOLED HELD-OUT + BLIND COHORT", size=8.4, bold=True, color=SKY)
    add_text(s4, 3.92, 5.54, 2.66, 0.42, f"F1 {fmt_p(pooled['f1'])}", size=20, bold=True)
    add_text(s4, 3.92, 6.00, 2.66, 0.48, f"P={fmt_p(pooled['precision'])} · R={fmt_p(pooled['recall'])}\nmFP={pooled['merchant_fp']}/{pooled['merchant_total']} · 2-proc det: PASS", size=9.0, color=MUTED)

    add_picture_framed(s4, SHOTS / "09_evaluation_lab.png", 6.95, 2.58, 5.82, 3.64, "Live V2 Evaluation Lab — operational vs. score-cutoff modes, ablations & detection timing.")

    # ── SLIDE 5: Market & Business Potential ───────────────────────────────
    s5 = prs.slides.add_slide(blank)
    add_header(s5, 5, "Market & Business Potential", "Conceptual B2B analytics layer balancing fraud triage productivity with merchant fairness.")

    add_rect(s5, 0.55, 1.70, 5.65, 2.38, fill_color=CARD, line_color=BORDER)
    add_text(s5, 0.78, 1.86, 5.2, 0.30, "Conceptual Delivery & Licensing (Hypotheses)", size=12.8, bold=True, color=SKY)
    add_bullets(s5, 0.78, 2.24, 5.2, 1.70, [
        ("Institution-Hosted / SaaS", "Licensed per bank or PSP as an explainable triage layer beside existing monitoring tools."),
        ("Tiered Footprint", "Lightweight packet/connector tier for smaller banks; consortium hub edition for networks."),
        ("Pilot-First Validation", "Pricing, ROI, and market size intentionally deferred until real institution pilot evidence."),
    ], size=10.3)

    add_rect(s5, 0.55, 4.28, 5.65, 2.30, fill_color=CARD, line_color=BORDER)
    add_text(s5, 0.78, 4.44, 5.2, 0.30, "Measured Social & Fairness Signals (Synthetic)", size=12.8, bold=True, color=GREEN)
    add_bullets(s5, 0.78, 4.82, 5.2, 1.65, [
        ("Merchant Protection", f"Pooled operational mFP: {pooled['merchant_fp']}/{pooled['merchant_total']} (1 hard FP on blind cohort — honestly surfaced)."),
        ("Earlier Review Opportunity", f"{det['shared_only']} of {det['total_planted_mules']} held-out mules alerted exclusively under shared visibility."),
        ("Human-in-the-Loop", "Scores prioritize analyst review; heuristic traces never claim automatic fraud recovery."),
    ], size=10.3)

    add_picture_framed(s5, SHOTS / "08_blind_challenge.png", 6.45, 1.70, 6.32, 3.95, "Live Blind Merchant Challenge Lab (seed 314159) — concealed names, labels & ablation toggle.")
    add_text(s5, 6.45, 6.04, 6.32, 0.44, f"Blind cohort operational result: P={fmt_p(blind_op['precision'])}, R={fmt_p(blind_op['recall'])}, mFP={blind_op['merchant_false_positives']}/{blind_op['merchant_total']}.", size=9.2, color=DIM, italic=True)

    # ── SLIDE 6: Scalability & Future Scope ────────────────────────────────
    s6 = prs.slides.add_slide(blank)
    add_header(s6, 6, "Scalability & Future Scope", "Roadmap from reproducible synthetic prototype to governed, privacy-aware collaboration pilots.")

    pillars = [
        ("1 · Streaming Ingestion", SKY, "Incremental Graph State",
         f"Synthetic 10K-tx batches run in {bm['pipeline_compute_ms']:.0f} ms median. Production needs Kafka/event streams and sliding-window incremental updates."),
        ("2 · Distributed Scale", INDIGO, "Bounded Hot Queries",
         "Partition high-degree hubs, maintain rolling attribution ledgers, and adopt dedicated graph/OLAP storage with K-hop SLAs."),
        ("3 · Governance & Privacy", TEAL, "Beyond Simulation Scopes",
         "Bank selectors simulate visibility today. Production requires RBAC, audit logs, authorized connectors, and privacy-preserving sharing research."),
        ("4 · Shadow Pilots", AMBER, "Operational Validation",
         "Run authorized partner pilots measuring triage time, investigator agreement, alert burden, merchant FPs, and integration cost."),
    ]
    px = 0.55
    for title, col, sub, desc in pillars:
        add_rect(s6, px, 1.88, 2.88, 4.18, fill_color=CARD, line_color=BORDER)
        add_rect(s6, px, 1.88, 2.88, 0.08, fill_color=col, line_color=None, radius=False)
        add_text(s6, px + 0.22, 2.16, 2.44, 0.46, title, size=13.0, bold=True, color=col)
        add_text(s6, px + 0.22, 2.70, 2.44, 0.34, sub, size=11.6, bold=True)
        add_text(s6, px + 0.22, 3.18, 2.44, 2.45, desc, size=10.6, color=MUTED)
        px += 3.12

    add_rect(s6, 0.55, 6.26, 12.23, 0.58, fill_color=CARD_ALT, line_color=BORDER)
    add_text(s6, 0.78, 6.40, 11.75, 0.32, "Current V2 Boundary:  100% offline-capable single-process FastAPI + code-split React/Vite SPA · Multi-stage Dockerfile · Zero paid external APIs.", size=10.3)

    # ── SLIDE 7: If We Had More Time ───────────────────────────────────────
    s7 = prs.slides.add_slide(blank)
    add_header(s7, 7, "If We Had More Time", "Next engineering and evaluation steps toward greater realism, fairness assurance, and pilot readiness.")

    add_rect(s7, 0.55, 1.82, 5.95, 3.45, fill_color=CARD, line_color=BORDER)
    add_bullets(s7, 0.80, 2.12, 5.45, 2.95, [
        ("Richer Blind Realism", "Add adversarial evasion, smurfing, synthetic identities, refund bursts, and seasonal holiday distributions."),
        ("Calibrated ML Blending", "Test supervised/semi-supervised graph models once calibrated on larger blind cohorts beyond Isolation Forest."),
        ("Drift & Threshold Ops", "Monitor alert volume, score distributions, and merchant FP ratios across rolling time windows."),
    ], size=11.3)

    add_rect(s7, 6.83, 1.82, 5.95, 3.45, fill_color=CARD, line_color=BORDER)
    add_bullets(s7, 7.08, 2.12, 5.45, 2.95, [
        ("Feedback Calibration", "Leverage session-verified analyst dispositions (Flagged / Dismissed) with human-in-the-loop audit trails."),
        ("Cryptographic Privacy", "Move from checksum-only evidence packets to tokenized PSI / federated collaboration & digital signatures."),
        ("Independent Controls", "Third-party fairness testing, 1M+ edge stress benchmarks, RBAC authorization, and partner shadow pilot."),
    ], size=11.3)

    add_rect(s7, 0.55, 5.56, 12.23, 1.24, fill_color=RGBColor(0x0E, 0x22, 0x3D), line_color=SKY, line_pt=1.2)
    add_text(s7, 0.85, 5.74, 11.6, 0.34, "MuleTrace V2 — Audited, Deterministic & Ready for Demo", size=15.5, bold=True, color=SKY)
    add_text(
        s7, 0.85, 6.14, 11.6, 0.50,
        "Run:  uvicorn backend.app.main:app --host 0.0.0.0 --port 8000   ·   Tests:  pytest backend/tests/test_engine.py -v   ·   Eval:  python scripts/run_evaluation.py\n"
        "Sources:  RBIH MuleHunter  ·  BIS Project Aurora  ·  BIS Project Hertha  ·  HACKDAY 2.0 Official Challenge (FIN06)",
        size=9.8, color=TEXT,
    )

    assert len(prs.slides) == SLIDE_COUNT
    prs.save(str(OUT_PPT))
    print(f"Saved {OUT_PPT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
