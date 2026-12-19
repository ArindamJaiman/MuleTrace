"""Generate the editable mandatory 7-slide PowerPoint deck: MuleTrace_FIN06.pptx.

Uses genuine measured metrics from data/eval_results.json and live UI screenshots
from docs/screenshots/.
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

# Cohesive MuleTrace dark-navy palette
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
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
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


def add_text(slide, left, top, width, height, text, size=14, color=TEXT, bold=False, italic=False, align=PP_ALIGN.LEFT, font_name=FONT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.italic = italic
    return tb


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]], size=11.5):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_top = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        r0 = p.add_run()
        r0.text = "▪  "
        r0.font.name = FONT
        r0.font.size = Pt(size)
        r0.font.color.rgb = SKY
        r0.font.bold = True
        r1 = p.add_run()
        r1.text = f"{lead}: "
        r1.font.name = FONT
        r1.font.size = Pt(size)
        r1.font.color.rgb = TEXT
        r1.font.bold = True
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(size)
        r2.font.color.rgb = MUTED


def add_header(slide, slide_num: int, title: str, kicker: str) -> None:
    set_bg(slide)
    # Subtle top accent bar
    add_rect(slide, 0, 0, 13.333, 0.06, fill_color=SKY, line_color=None, radius=False)
    # Brand pill
    pill = add_rect(slide, 0.55, 0.28, 2.35, 0.32, fill_color=RGBColor(0x0E, 0x22, 0x3D), line_color=SKY, line_pt=0.75)
    tf = pill.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = f"MULETRACE  ·  FIN06  ·  {slide_num}/7"
    r.font.name = FONT
    r.font.size = Pt(9.5)
    r.font.bold = True
    r.font.color.rgb = SKY

    add_text(slide, 0.55, 0.68, 9.8, 0.52, title, size=27, bold=True, color=TEXT)
    add_text(slide, 0.55, 1.18, 11.8, 0.34, kicker, size=12.5, color=MUTED)

    # Bottom footer
    add_rect(slide, 0.55, 7.06, 12.23, 0.012, fill_color=BORDER, line_color=None, radius=False)
    add_text(
        slide, 0.55, 7.12, 9.8, 0.28,
        "HACKDAY 2.0  ·  FinTech for Social Good  ·  100% Synthetic Fictional Data  ·  Team: [INSERT TEAM NAME / MEMBERS]",
        size=8.8, color=DIM,
    )
    add_text(slide, 11.3, 7.12, 1.48, 0.28, f"Slide {slide_num} of 7", size=8.8, color=DIM, align=PP_ALIGN.RIGHT)


def add_picture_framed(slide, img_path: Path, left, top, width, height, caption: str | None = None):
    add_rect(slide, left - 0.04, top - 0.04, width + 0.08, height + 0.08, fill_color=CARD, line_color=BORDER, line_pt=1.2)
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(left), Inches(top), width=Inches(width))
    else:
        add_text(slide, left + 0.2, top + height / 2 - 0.2, width - 0.4, 0.4, f"[Screenshot missing: {img_path.name}]", size=11, color=AMBER, align=PP_ALIGN.CENTER)
    if caption:
        add_text(slide, left, top + height + 0.06, width, 0.26, caption, size=9, color=DIM, italic=True, align=PP_ALIGN.CENTER)


def main() -> None:
    eval_data = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    held = eval_data["evaluations"]["eval_heldout"]
    bm = held["benchmark"]
    modes = {m["mode"]: m for m in held["modes"]}
    cb = modes["cross_bank_graph_aware"]
    loc = modes["local_graph_aware"]
    base = modes["local_rules_baseline"]
    iso_f = modes["isolation_forest"]

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ── SLIDE 1: Problem Statement ─────────────────────────────────────────
    s1 = prs.slides.add_slide(blank)
    add_header(
        s1, 1,
        "Problem Statement",
        "FIN06 — Fragmented cross-bank visibility hides mule rings while naive rules penalize legitimate merchants.",
    )

    # Left: 3 core pain points
    pains = [
        ("Siloed Bank Views", "Each institution sees only transfers touching its own accounts. In our demo scenario, Indus Crest Bank cannot see 685 external transactions occurring across partner banks.", AMBER),
        ("Coordinated Rapid Layering", "Fraudsters bounce funds (e.g., ₹50,000) across multiple banks in minutes using pass-through chains, fan-in/out hubs, and closed transfer loops to obscure origin.", RED),
        ("Merchant False Positives", "Busy legitimate retailers exhibit high inbound volume that mimics anomalous spikes. Volume-only baseline rules flagged 24 of 24 merchants (100%) in held-out tests.", INDIGO),
    ]
    y = 1.78
    for title, desc, accent in pains:
        add_rect(s1, 0.55, y, 5.7, 1.32, fill_color=CARD, line_color=BORDER)
        add_rect(s1, 0.55, y + 0.14, 0.08, 1.04, fill_color=accent, line_color=None, radius=False)
        add_text(s1, 0.80, y + 0.14, 5.25, 0.32, title, size=14.5, bold=True, color=TEXT)
        add_text(s1, 0.80, y + 0.48, 5.25, 0.72, desc, size=11, color=MUTED)
        y += 1.50

    # Right: Visual Multi-Bank Fragmented Flow Diagram
    add_rect(s1, 6.60, 1.78, 6.18, 4.32, fill_color=CARD, line_color=BORDER)
    add_text(s1, 6.85, 1.94, 5.7, 0.32, "Why One Bank Alone Misses the Network (Illustrative ₹50k Chain)", size=12.5, bold=True, color=SKY)

    # 4 Bank swimlanes
    banks_viz = [
        ("INDUS", "Indus Crest", "₹50,000 IN → Hop 1", "VISIBLE TO INDUS (62.5)", SKY, 2.48, True),
        ("SOVRN", "Sovereign", "₹48,500 → Hop 2 (+22m)", "HIDDEN FROM INDUS", INDIGO, 3.36, False),
        ("KAVRI", "Kaveri Digital", "₹46,900 → Hop 3 (+46m)", "HIDDEN FROM INDUS", TEAL, 4.24, False),
        ("ARAV", "Aravalli Comm.", "₹44,800 → Split Exit", "HIDDEN FROM INDUS", RGBColor(0x94, 0xA3, 0xB8), 5.12, False),
    ]
    for code, name, flow, vis, col, yy, is_vis in banks_viz:
        add_rect(
            s1, 6.95, yy, 5.45, 0.66,
            fill_color=RGBColor(0x0E, 0x22, 0x3D) if is_vis else RGBColor(0x11, 0x18, 0x27),
            line_color=col if is_vis else BORDER,
            line_pt=1.5 if is_vis else 0.9,
        )
        add_text(s1, 7.12, yy + 0.14, 1.45, 0.38, f"{code}\n{name}", size=9.5, bold=True, color=col)
        add_text(s1, 8.65, yy + 0.18, 2.15, 0.30, flow, size=10.5, bold=True, color=TEXT)
        badge_col = GREEN if is_vis else AMBER
        add_text(s1, 10.65, yy + 0.20, 1.62, 0.28, vis, size=8.3, bold=True, color=badge_col, align=PP_ALIGN.RIGHT)
        if yy < 5.0:
            add_text(s1, 9.45, yy + 0.59, 0.4, 0.28, "↓", size=14, bold=True, color=RED, align=PP_ALIGN.CENTER)

    add_text(
        s1, 0.55, 6.32, 12.23, 0.58,
        "Real-World Context:  RBI Innovation Hub — MuleHunter.ai (rbi.org.in/Scripts/PublicationsView.aspx?id=23636)   ·   "
        "BIS Innovation Hub — Project Aurora (bis.org/project/aurora)\n"
        "Project Team (fill before submission):  [TEAM NAME]  |  [MEMBER 1]  ·  [MEMBER 2]  ·  [MEMBER 3]  ·  [MEMBER 4]",
        size=9.5, color=DIM,
    )

    # ── SLIDE 2: Proposed Solution ─────────────────────────────────────────
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2, 2,
        "Proposed Solution",
        "MuleTrace connects cross-bank flows, explains every risk point, and protects legitimate commerce.",
    )

    # Left: 4 differentiator pills
    diffs = [
        ("1. Visibility Comparison", "One-click switch from Bank-Only to Shared View reveals 685 hidden transfers and lifts hero mule MULE-IND-001 from 62.5 (Monitor) to 88.1 (High).", SKY),
        ("2. Explainable Evidence", "0–100 risk index decomposed into 5 weighted families + clickable reason codes highlighting exact contributing nodes, edges, and transaction IDs.", RED),
        ("3. Fair Merchant Comparison", "Side-by-side view contrasts suspected mules against retail hubs & flash-sale merchants. Offsets come from history & batch cadence — never blind labels.", GREEN),
        ("4. Interactive Incident Replay", "Chronological playback with stable Cytoscape layout, IST timestamps, conservative ₹50k running-balance flow trace, SQLite notes & JSON/CSV export.", TEAL),
    ]
    yy = 1.72
    for head, body, col in diffs:
        add_rect(s2, 0.55, yy, 4.45, 1.18, fill_color=CARD, line_color=BORDER)
        add_text(s2, 0.75, yy + 0.12, 4.05, 0.28, head, size=12.5, bold=True, color=col)
        add_text(s2, 0.75, yy + 0.42, 4.05, 0.68, body, size=10.2, color=MUTED)
        yy += 1.30

    # Right: Genuine live Network Explorer screenshot
    add_picture_framed(
        s2, SHOTS / "03_network_shared.png",
        5.25, 1.72, 7.52, 4.70,
        "Live MuleTrace Network Explorer — Shared Cross-Bank View tracing the ₹50,000 hero chain across 4 fictional banks.",
    )

    # ── SLIDE 3: Target Users ──────────────────────────────────────────────
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3, 3,
        "Target Users",
        "Designed for fraud teams investigating multi-bank payment chains and balancing protection with fairness.",
    )

    users = [
        ("Bank Fraud Analysts", "FRONT-LINE TRIAGE", SKY,
         "Prioritize hundreds of raw alerts quickly without drowning in benign retail spikes.",
         "Ranked investigation queue, 0–100 risk index, reason-code badges, and local SAR review notes."),
        ("AML Investigators", "NETWORK DISCOVERY", INDIGO,
         "Understand complex multi-hop laundering chains, fan-in/out hubs, and closed loops.",
         "Interactive directed graph, chronological replay, clickable evidence edges, and ₹50k heuristic flow trace."),
        ("Fraud Operations Leads", "QUALITY & WORKLOAD", TEAL,
         "Quantify precision, recall, alert volume, and false-positive burden on customers.",
         "Evaluation Lab comparing baselines vs. shared view, matched Top-K recall, confusion matrices & latency."),
        ("Smaller Financial Institutions", "COLLABORATIVE VALUE", AMBER,
         "Overcome smaller local transaction footprints when targeted by cross-bank rings.",
         "Direct Bank-Only vs. Shared View comparison proving incremental detection value of collaborative monitoring."),
    ]
    coords = [(0.55, 1.82), (6.78, 1.82), (0.55, 4.40), (6.78, 4.40)]
    for (title, role, col, need, out), (x, y) in zip(users, coords):
        add_rect(s3, x, y, 6.00, 2.30, fill_color=CARD, line_color=BORDER)
        add_rect(s3, x + 0.25, y + 0.22, 1.85, 0.28, fill_color=CARD_ALT, line_color=col, line_pt=0.8)
        add_text(s3, x + 0.25, y + 0.25, 1.85, 0.24, role, size=8.3, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s3, x + 0.25, y + 0.62, 5.5, 0.34, title, size=17, bold=True, color=TEXT)
        add_text(s3, x + 0.25, y + 1.05, 5.5, 0.50, f"Core Need:  {need}", size=11, color=MUTED)
        add_text(s3, x + 0.25, y + 1.60, 5.5, 0.55, f"MuleTrace Outcome:  {out}", size=11, color=TEXT)

    # ── SLIDE 4: Technical Approach ────────────────────────────────────────
    s4 = prs.slides.add_slide(blank)
    add_header(
        s4, 4,
        "Technical Approach",
        "Modular full-stack graph engine with strictly isolated held-out evaluation and sub-second benchmark latency.",
    )

    # Top architecture pipeline strip
    stages = [
        ("Seeded Simulator", "4 banks · paise · UTC", SKY),
        ("SQLite Store", "Isolated ground_truth", INDIGO),
        ("NetworkX Graph", "MultiDiGraph + DiGraph", TEAL),
        ("Explainable Engine", "30/25/20/15/10 − 20", AMBER),
        ("FastAPI + React", "Cytoscape · Recharts", GREEN),
    ]
    sx = 0.55
    for idx, (st, sub, col) in enumerate(stages):
        add_rect(s4, sx, 1.64, 2.24, 0.78, fill_color=CARD, line_color=col, line_pt=1.2)
        add_text(s4, sx + 0.08, 1.73, 2.08, 0.28, st, size=11.5, bold=True, color=TEXT, align=PP_ALIGN.CENTER)
        add_text(s4, sx + 0.08, 2.02, 2.08, 0.26, sub, size=9.2, color=MUTED, align=PP_ALIGN.CENTER)
        if idx < len(stages) - 1:
            add_text(s4, sx + 2.24, 1.84, 0.26, 0.35, "→", size=14, bold=True, color=SKY, align=PP_ALIGN.CENTER)
        sx += 2.50

    # Left: Real Held-Out Metrics Table
    add_text(s4, 0.55, 2.66, 6.2, 0.28, f"Measured Held-Out Results (eval_heldout · seed {held['seed']} · th={held['threshold']:.0f})", size=11.5, bold=True, color=SKY)
    tbl_shape = s4.shapes.add_table(5, 6, Inches(0.55), Inches(3.00), Inches(6.15), Inches(2.10))
    tbl = tbl_shape.table
    headers = ["Mode", "Prec.", "Recall", "F1", "Merch FP", "Top-K R"]
    widths = [2.25, 0.75, 0.78, 0.72, 0.85, 0.80]
    for ci, w in enumerate(widths):
        tbl.columns[ci].width = Inches(w)

    def fmt_p(v):
        return f"{v*100:.1f}%" if v is not None else "—"

    rows = [
        headers,
        ["Local Rules Baseline", fmt_p(base["precision"]), fmt_p(base["recall"]), fmt_p(base["f1"]), f"{base['merchant_false_positives']}/{base['merchant_total']}", fmt_p(base["matched_budget_recall"])],
        ["Local Graph-Aware", fmt_p(loc["precision"]), fmt_p(loc["recall"]), fmt_p(loc["f1"]), f"{loc['merchant_false_positives']}/{loc['merchant_total']}", fmt_p(loc["matched_budget_recall"])],
        ["Cross-Bank Graph-Aware", fmt_p(cb["precision"]), fmt_p(cb["recall"]), fmt_p(cb["f1"]), f"{cb['merchant_false_positives']}/{cb['merchant_total']}", fmt_p(cb["matched_budget_recall"])],
        ["Isolation Forest (Exp.)", fmt_p(iso_f["precision"]), fmt_p(iso_f["recall"]), fmt_p(iso_f["f1"]), f"{iso_f['merchant_false_positives']}/{iso_f['merchant_total']}", fmt_p(iso_f["matched_budget_recall"])],
    ]
    for ri, rdata in enumerate(rows):
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri, ci)
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = RGBColor(0x16, 0x24, 0x3F)
            elif ri == 3:
                cell.fill.fore_color.rgb = RGBColor(0x0E, 0x28, 0x42)
            else:
                cell.fill.fore_color.rgb = CARD
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
            run = p.add_run()
            run.text = val
            run.font.name = FONT
            run.font.size = Pt(9.5 if ri > 0 else 9.0)
            run.font.bold = (ri in (0, 3))
            run.font.color.rgb = SKY if ri == 3 else (TEXT if ri == 0 else MUTED)

    # Callout boxes below table
    add_rect(s4, 0.55, 5.26, 2.98, 1.38, fill_color=CARD, line_color=GREEN, line_pt=1.0)
    add_text(s4, 0.72, 5.38, 2.65, 0.25, "1K-ACCOUNT BENCHMARK", size=8.8, bold=True, color=GREEN)
    add_text(s4, 0.72, 5.66, 2.65, 0.42, f"{bm['pipeline_compute_ms']:.0f} ms", size=24, bold=True, color=TEXT)
    add_text(s4, 0.72, 6.12, 2.65, 0.40, f"{bm['account_count']} accounts · {bm['transaction_count']:,} tx (< 2s target)", size=9.2, color=MUTED)

    add_rect(s4, 3.72, 5.26, 2.98, 1.38, fill_color=CARD, line_color=SKY, line_pt=1.0)
    add_text(s4, 3.89, 5.38, 2.65, 0.25, "KEY TECHNICAL GUARDS", size=8.8, bold=True, color=SKY)
    add_text(
        s4, 3.89, 5.66, 2.65, 0.88,
        "• Zero ground-truth label leakage\n• ≥2 signal families required for HIGH\n• Multi-seed verified (seeds 101/2026/777)",
        size=9.5, color=MUTED,
    )

    # Right: Real Evaluation Lab screenshot
    add_picture_framed(
        s4, SHOTS / "06_evaluation_lab.png",
        6.95, 2.72, 5.82, 3.64,
        "Live Evaluation Lab — interactive threshold sweep, confusion matrices & error inspection.",
    )

    # ── SLIDE 5: Market & Business Potential ───────────────────────────────
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5, 5,
        "Market & Business Potential",
        "Conceptual B2B analytics platform helping banks reduce false freezes and speed up cross-bank investigations.",
    )

    # Left: Conceptual business hypotheses
    add_rect(s5, 0.55, 1.72, 5.65, 2.40, fill_color=CARD, line_color=BORDER)
    add_text(s5, 0.78, 1.88, 5.2, 0.30, "Conceptual Delivery & Revenue Model (Hypotheses)", size=13, bold=True, color=SKY)
    add_bullets(s5, 0.78, 2.26, 5.2, 1.75, [
        ("Institution-Hosted / B2B SaaS", "Licensed per participating bank or PSP as an investigation & triage layer over existing payment monitoring."),
        ("Tiered Deployment", "Lightweight API/connector package for smaller banks; enterprise cluster edition for clearing hubs & consortiums."),
        ("Integration & Support", "Optional onboarding, model calibration, and governance reporting services."),
    ], size=10.5)

    add_rect(s5, 0.55, 4.30, 5.65, 2.28, fill_color=CARD, line_color=BORDER)
    add_text(s5, 0.78, 4.46, 5.2, 0.30, "Social & Operational Value Drivers (To Validate in Pilot)", size=13, bold=True, color=GREEN)
    add_bullets(s5, 0.78, 4.84, 5.2, 1.65, [
        ("Faster Analyst Triage", "Evidence-linked reason codes & pre-grouped clusters reduce manual spreadsheet tracing."),
        ("Protect Honest Merchants", "0/24 merchant FPs on held-out synthetic data demonstrates reduced risk of unfair account freezes."),
        ("Financial Inclusion", "Low-cost visibility tooling helps smaller banks participate in coordinated fraud defense."),
    ], size=10.5)

    # Right: Real Merchant Comparison screenshot
    add_picture_framed(
        s5, SHOTS / "05_merchant_compare.png",
        6.45, 1.72, 6.32, 3.95,
        "Live Merchant Comparison: MULE-IND-001 (88.1 High) vs. BazaarMart Retail Hub (0.0 Low).",
    )
    add_text(
        s5, 6.45, 6.08, 6.32, 0.48,
        "Note: Commercial pricing, ROI, and market-size estimates are intentionally deferred pending real pilot validation with partner institutions.",
        size=9.2, color=DIM, italic=True,
    )

    # ── SLIDE 6: Scalability & Future Scope ────────────────────────────────
    s6 = prs.slides.add_slide(blank)
    add_header(
        s6, 6,
        "Scalability & Future Scope",
        "Clear engineering path from reproducible hackathon prototype to governed multi-bank pilot architecture.",
    )

    pillars = [
        ("Phase 1 · Streaming Ingestion", SKY, "Real-Time Event Pipeline",
         "Move from batch SQLite snapshots to Kafka/event-stream ingestion with sliding time windows and incremental graph updates (replacing full-prefix NetworkX rebuilds)."),
        ("Phase 2 · Distributed Graph", INDIGO, "Scale Beyond 100K+ TPS",
         "Partition hot neighborhoods, cache rolling pass-through ledgers, and evaluate dedicated graph/OLAP storage with bounded K-hop query SLAs."),
        ("Phase 3 · Governance & Privacy", TEAL, "Bank-Local Feature Extraction",
         "Role-based access controls, audit logging, authorized consortium onboarding, and research into privacy-preserving collaboration (federated/tokenized graph sharing)."),
        ("Phase 4 · Authorized Pilots", AMBER, "Real-World Validation",
         "Shadow-mode pilot with partner banks measuring triage time, investigator agreement, alert volume, merchant false-positive rates, and operational integration cost."),
    ]
    px = 0.55
    for title, col, sub, desc in pillars:
        add_rect(s6, px, 1.88, 2.88, 4.18, fill_color=CARD, line_color=BORDER)
        add_rect(s6, px, 1.88, 2.88, 0.08, fill_color=col, line_color=None, radius=False)
        add_text(s6, px + 0.22, 2.16, 2.44, 0.52, title, size=13.5, bold=True, color=col)
        add_text(s6, px + 0.22, 2.74, 2.44, 0.34, sub, size=12, bold=True, color=TEXT)
        add_text(s6, px + 0.22, 3.22, 2.44, 2.45, desc, size=10.8, color=MUTED)
        px += 3.12

    add_rect(s6, 0.55, 6.26, 12.23, 0.58, fill_color=CARD_ALT, line_color=BORDER)
    add_text(
        s6, 0.78, 6.40, 11.75, 0.32,
        "Current Prototype Packaging:  Single multi-stage Docker container (FastAPI + compiled React/Vite SPA) · Zero paid external APIs · Local reproducible SQLite fallback.",
        size=10.5, color=TEXT,
    )

    # ── SLIDE 7: If We Had More Time ───────────────────────────────────────
    s7 = prs.slides.add_slide(blank)
    add_header(
        s7, 7,
        "If We Had More Time",
        "Targeted roadmap items to raise robustness, fairness assurance, and real-world readiness.",
    )

    items_left = [
        ("Broader Blind Scenarios", "Expand beyond 3 procedural seeds to adversarial evasion patterns, smurfing, synthetic identities, and seasonal holiday bursts."),
        ("Calibrated ML Blending", "Upgrade the experimental Isolation Forest with supervised/semi-supervised graph features once validated on blind test cohorts."),
        ("Drift & Threshold Monitoring", "Track score distributions, alert volumes, and merchant FP ratios across rolling windows to flag regime shifts early."),
    ]
    items_right = [
        ("Analyst Feedback Loop", "Use persisted review dispositions (Flagged / Dismissed) to re-weight reason codes carefully with human-in-the-loop oversight."),
        ("Stronger Privacy Engineering", "Prototype cryptographic entity matching / split-view token exchange so institutions collaborate without exposing raw PII."),
        ("Independent Audit & Controls", "Third-party fairness testing, stress benchmarks at 1M+ edges, and partner-led shadow deployment before any live action."),
    ]
    add_rect(s7, 0.55, 1.82, 5.95, 3.45, fill_color=CARD, line_color=BORDER)
    add_bullets(s7, 0.80, 2.12, 5.45, 2.95, items_left, size=11.5)
    add_rect(s7, 6.83, 1.82, 5.95, 3.45, fill_color=CARD, line_color=BORDER)
    add_bullets(s7, 7.08, 2.12, 5.45, 2.95, items_right, size=11.5)

    # Closing Summary Strip
    add_rect(s7, 0.55, 5.56, 12.23, 1.24, fill_color=RGBColor(0x0E, 0x22, 0x3D), line_color=SKY, line_pt=1.2)
    add_text(s7, 0.85, 5.76, 11.6, 0.36, "MuleTrace — Ready for Demo & Reproducible Evaluation", size=16, bold=True, color=SKY)
    add_text(
        s7, 0.85, 6.16, 11.6, 0.48,
        "Run locally:  uvicorn backend.app.main:app --host 0.0.0.0 --port 8000    ·    "
        "Tests:  pytest backend/tests/test_engine.py -v    ·    "
        "Eval:  python scripts/run_evaluation.py\n"
        "References:  RBI MuleHunter.ai  ·  BIS Project Aurora  ·  HACKDAY 2.0 Official Challenge Statement (FIN06)",
        size=10, color=TEXT,
    )

    prs.save(str(OUT_PPT))
    print(f"Saved {OUT_PPT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
