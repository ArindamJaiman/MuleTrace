"""Build the editable MuleTrace presentation: an introduction and seven required topics."""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "MuleTrace_FIN06.pptx"
LIVE_URL = "https://muletrace-five.vercel.app"
GITHUB_URL = "https://github.com/ArindamJaiman/MuleTrace"
SLIDE_COUNT = 8

PAPER = RGBColor.from_string("F8F6F0")
WHITE = RGBColor.from_string("FFFEFB")
INK = RGBColor.from_string("203732")
MUTED = RGBColor.from_string("566861")
GREEN = RGBColor.from_string("26725F")
SAGE = RGBColor.from_string("E4EFE7")
HAIR = RGBColor.from_string("CFDAD1")
RUST = RGBColor.from_string("A35436")
SAND = RGBColor.from_string("F1E4D6")
TITLE = "Georgia"
FONT = "Aptos"


def text(slide, x, y, w, h, value, size=16, color=INK, bold=False,
         font=FONT, align=PP_ALIGN.LEFT, url=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Pt(0)
    tf.margin_top = tf.margin_bottom = Pt(0)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = value
    if url:
        run.hyperlink.address = url
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def rect(slide, x, y, w, h, fill=WHITE, stroke=None, rounded=False):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if stroke is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = stroke
        shape.line.width = Pt(0.8)
    if rounded:
        shape.adjustments[0] = 0.06
    return shape


def line(slide, x1, y1, x2, y2, color=HAIR, width=1):
    shape = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2),
    )
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    return shape


def base(slide, number):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = PAPER
    line(slide, 0.68, 6.99, 12.65, 6.99)
    text(slide, 0.70, 7.12, 9.3, 0.21,
         "MuleTrace  /  HACKDAY 2.0  /  FIN06  /  Team Caffeine · Arindam Jaiman", 9, MUTED)
    text(slide, 11.75, 7.12, 0.88, 0.21, f"{number:02d} / {SLIDE_COUNT:02d}", 9, MUTED, align=PP_ALIGN.RIGHT)


def heading(slide, number, title, subtitle):
    base(slide, number)
    text(slide, 0.70, 0.32, 12.0, 0.22, "MULETRACE  /  CROSS-BANK FRAUD INTELLIGENCE", 10, GREEN, True)
    text(slide, 0.68, 0.71, 12.0, 0.68, title, 32, INK, font=TITLE)
    text(slide, 0.70, 1.47, 11.95, 0.58, subtitle, 15, MUTED)


def screenshot(slide, filename, x, y, w, caption):
    path = SHOTS / filename
    if not path.is_file():
        raise FileNotFoundError(path)
    h = w / 1.6
    rect(slide, x - 0.035, y - 0.035, w + 0.07, h + 0.07, WHITE, HAIR)
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    text(slide, x, y + h + 0.11, w, 0.39, caption, 11, MUTED)


def pct(value):
    return f"{value:.1%}" if value is not None else "—"


def node(slide, x, y, label, fill, name):
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(0.74), Inches(0.74))
    circle.fill.solid()
    circle.fill.fore_color.rgb = fill
    circle.line.color.rgb = GREEN
    circle.line.width = Pt(1.2)
    circle.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    circle.text_frame.clear()
    p = circle.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name = FONT
    r.font.size = Pt(18)
    r.font.bold = True
    r.font.color.rgb = WHITE if fill == GREEN else INK
    text(slide, x - 0.45, y + 0.81, 1.64, 0.25, name, 11, MUTED, align=PP_ALIGN.CENTER)


def main():
    data = json.loads((ROOT / "data" / "eval_results.json").read_text(encoding="utf-8"))
    local = data["hero_demo_checks"]["INDUS"]
    shared = data["hero_demo_checks"]["shared"]
    held = data["evaluations"]["eval_heldout"]
    blind = data["evaluations"]["challenge_blind"]
    pooled = held["pooled_summary"]
    benchmark = held["benchmark"]
    detection = held["detection_timeline_summary"]
    modes = {mode["mode"]: mode for mode in held["operational_modes"]}
    blind_mode = next(mode for mode in blind["operational_modes"] if mode["mode"] == "cross_bank_graph_aware")
    volume_mode = next(mode for mode in held["modes"] if mode["mode"] == "local_rules_baseline")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # 01. A simple introductory cover, kept separate from the seven mandatory topics.
    s = prs.slides.add_slide(blank)
    base(s, 1)
    text(s, 0.72, 0.58, 7.8, 0.32, "HACKDAY 2.0  /  FINTECH FOR SOCIAL GOOD  /  FIN06", 11, GREEN, True)
    text(s, 0.68, 1.44, 7.45, 1.02, "MuleTrace", 56, INK, font=TITLE)
    text(s, 0.72, 2.63, 6.93, 0.98, "Cross-Bank Fraud Intelligence\nPlatform", 29, GREEN, True)
    text(s, 0.73, 3.82, 6.65, 0.85,
         "Trace coordinated money flows across institutions and help investigators distinguish suspicious activity from legitimate commerce.", 19, MUTED)
    line(s, 0.73, 5.02, 7.20, 5.02)
    text(s, 0.73, 5.29, 6.5, 0.42, "Team Caffeine  ·  Arindam Jaiman", 19, INK, True)
    text(s, 0.73, 5.86, 6.8, 0.39, "muletrace-five.vercel.app", 16, GREEN, url=LIVE_URL)

    rect(s, 8.30, 1.37, 4.35, 4.95, SAGE, rounded=True)
    text(s, 8.58, 1.73, 3.80, 0.38, "A connected view of payments", 17, INK, True)
    line(s, 9.15, 2.75, 11.46, 2.90, GREEN, 2.4)
    line(s, 11.46, 2.90, 9.90, 4.39, GREEN, 2.4)
    line(s, 9.90, 4.39, 11.55, 4.85, GREEN, 2.4)
    line(s, 9.15, 2.75, 9.90, 4.39, HAIR, 1.6)
    node(s, 8.78, 2.38, "I", GREEN, "Indus")
    node(s, 11.09, 2.53, "S", WHITE, "Sovereign")
    node(s, 9.53, 4.02, "K", WHITE, "Kaveri")
    node(s, 11.18, 4.48, "A", WHITE, "Aravalli")
    text(s, 8.58, 5.81, 3.80, 0.30, "Four fictional institutions · Synthetic data", 11, MUTED)

    # 02. Problem Statement.
    s = prs.slides.add_slide(blank)
    heading(s, 2, "Problem Statement", "Suspicious money can cross several institutions while each bank sees only part of the trail.")
    points = [
        ("Fragmented visibility", f"In our simulation, Indus Bank cannot see {local['hidden_external_tx']} external transfers."),
        ("Fast, coordinated movement", "Relay accounts, fan-in/fan-out patterns and loops obscure where funds move next."),
        ("Legitimate businesses get flagged", f"A volume-based baseline flagged {volume_mode['merchant_false_positives']} of {volume_mode['merchant_total']} legitimate merchants in the held-out simulation."),
    ]
    for i, (title, body) in enumerate(points):
        y = 2.10 + i * 1.46
        text(s, 0.72, y, 6.0, 0.41, title, 19, INK, True)
        text(s, 0.72, y + 0.47, 5.92, 0.79, body, 15, MUTED)
        if i < 2:
            line(s, 0.72, y + 1.30, 6.25, y + 1.30)

    rect(s, 6.80, 2.10, 5.83, 4.53, WHITE, HAIR, rounded=True)
    text(s, 7.08, 2.33, 5.22, 0.38, "Illustrative ₹50,000 transfer trail", 17, INK, True)
    text(s, 7.10, 2.81, 5.14, 0.25, "TRANSFER                                                    INDUS VIEW", 10, MUTED, True)
    rows = [
        ("₹50,000", "Initial transfer to Indus", "Visible", GREEN),
        ("₹48,500", "Indus → Sovereign", "Visible", GREEN),
        ("₹46,900", "Sovereign → Kaveri", "Hidden", RUST),
        ("₹44,800", "Kaveri → Aravalli", "Hidden", RUST),
    ]
    for i, (amount, desc, state, color) in enumerate(rows):
        y = 3.16 + i * 0.72
        rect(s, 7.08, y - 0.04, 5.27, 0.61, SAGE if color == GREEN else SAND)
        text(s, 7.20, y + 0.10, 1.23, 0.28, amount, 14, INK, True)
        text(s, 8.48, y + 0.10, 2.82, 0.28, desc, 13, INK)
        text(s, 11.26, y + 0.10, 0.90, 0.28, state, 12, color, True, align=PP_ALIGN.RIGHT)
    text(s, 7.10, 6.13, 5.16, 0.30, "Illustrative synthetic scenario; values are observed transfers.", 10, MUTED)

    # 03. Proposed Solution.
    s = prs.slides.add_slide(blank)
    heading(s, 3, "Proposed Solution", "An explainable investigation workspace that connects the evidence behind suspicious transactions.")
    features = [
        ("Cross-Bank Evidence Reveal", "Compare one bank's view with the shared graph and inspect the reasons behind score changes."),
        ("Early Detection Timeline", f"Compare alert onset over time. On a held-out cohort, {detection['shared_only']} of {detection['total_planted_mules']} candidates surfaced only in shared view."),
        ("Blind Merchant Challenge", "Assess difficult merchant profiles without revealing labels, and measure the effect of merchant context."),
        ("Collaborative Evidence Packet", "Export selected evidence using opaque account tokens and a checksum for integrity."),
    ]
    for i, (title, body) in enumerate(features):
        y = 2.06 + i * 1.12
        text(s, 0.72, y, 4.60, 0.31, title, 15.5, GREEN, True)
        text(s, 0.72, y + 0.36, 4.48, 0.70, body, 13, MUTED)
    screenshot(s, "03_network_reveal.png", 5.48, 2.11, 7.14,
               f"Live demo: risk {local['hero_mule_score']:.1f} → {shared['hero_mule_score']:.1f}, with {local['hidden_external_tx']} additional visible transfers.")

    # 04. Target Users.
    s = prs.slides.add_slide(blank)
    heading(s, 4, "Target Users", "Designed around the decisions made by fraud and compliance teams.")
    users = [
        ("Bank fraud analysts", "Prioritize review and inspect transaction-level evidence before escalating an account."),
        ("AML investigators", "Reconstruct cross-bank chains, linked accounts and possible fund-flow paths."),
        ("Fraud operations leads", "Compare detection coverage, false alerts, review workload and model performance."),
        ("Smaller financial institutions", "Explore the added visibility available through controlled collaboration with peer banks."),
    ]
    for i, (name, body) in enumerate(users):
        x = 0.72 + (i % 2) * 6.12
        y = 2.17 + (i // 2) * 2.08
        rect(s, x, y, 5.78, 1.87, WHITE, HAIR)
        rect(s, x, y, 0.055, 1.87, GREEN)
        text(s, x + 0.23, y + 0.24, 5.32, 0.49, name, 20, INK, True)
        text(s, x + 0.23, y + 0.89, 5.25, 0.72, body, 15, MUTED)

    # 05. Technical Approach.
    s = prs.slides.add_slide(blank)
    heading(s, 5, "Technical Approach", "Deterministic synthetic data, graph features and an explainable operational risk policy.")
    stages = [
        ("Seeded data", "6 scenarios · SQLite"),
        ("Graph model", "NetworkX · directed graph"),
        ("Feature scoring", "Behavior, flow, context"),
        ("Alert policy", "Score ≥65 · ≥2 signals"),
        ("Investigation", "FastAPI · React"),
    ]
    for i, (title, subtitle) in enumerate(stages):
        x = 0.72 + i * 2.42
        rect(s, x, 2.08, 2.23, 0.84, SAGE if i == 3 else WHITE, HAIR)
        text(s, x + 0.10, 2.20, 2.03, 0.28, title, 14, INK, True, align=PP_ALIGN.CENTER)
        text(s, x + 0.07, 2.58, 2.09, 0.24, subtitle, 10.5, MUTED, align=PP_ALIGN.CENTER)
        if i < 4:
            text(s, x + 2.23, 2.35, 0.19, 0.23, "→", 11, GREEN, True, align=PP_ALIGN.CENTER)

    text(s, 0.72, 3.20, 7.24, 0.36, f"Held-out comparison  ·  seed {held['seed']}", 16, INK, True)
    col_x = [0.84, 3.48, 4.58, 5.60, 6.52]
    col_w = [2.52, 0.98, 0.95, 0.82, 1.05]
    table_rows = [["Mode", "Precision", "Recall", "F1", "Merchant FP"]]
    for key, label in [("local_behavioral_baseline", "Local behavioral"), ("local_graph_aware", "Local graph"), ("cross_bank_graph_aware", "Shared graph")]:
        m = modes[key]
        table_rows.append([label, pct(m["precision"]), pct(m["recall"]), pct(m["f1"]), f"{m['merchant_false_positives']}/{m['merchant_total']}"])
    for i, values in enumerate(table_rows):
        y = 3.69 + i * 0.48
        rect(s, 0.72, y, 6.95, 0.47, SAGE if i == 3 else WHITE)
        for j, value in enumerate(values):
            text(s, col_x[j], y + 0.11, col_w[j], 0.26, value,
                 11 if i == 0 else 13, GREEN if i == 3 else INK, i in (0, 3))
        if i < 3:
            line(s, 0.72, y + 0.47, 7.67, y + 0.47)
    text(s, 0.73, 5.77, 6.95, 0.60,
         "The frozen operational gate uses score ≥65 and at least two independent signal families. Two-process reproducibility was verified.", 11.5, MUTED)

    rect(s, 8.05, 3.20, 4.57, 3.26, SAGE, rounded=True)
    text(s, 8.32, 3.47, 4.02, 0.30, "Three held-out and blind cohorts", 14, GREEN, True)
    text(s, 8.29, 3.93, 4.05, 0.77, pct(pooled["f1"]), 41, INK, font=TITLE)
    text(s, 8.34, 4.77, 3.93, 0.36, "F1 score", 16, INK, True)
    text(s, 8.34, 5.24, 3.99, 0.32, f"{pct(pooled['precision'])} precision  ·  {pct(pooled['recall'])} recall", 14, MUTED)
    text(s, 8.34, 5.75, 3.90, 0.41, f"{pooled['merchant_fp']}/{pooled['merchant_total']} legitimate merchants flagged", 14, GREEN, True)

    # 06. Market & Business Potential.
    s = prs.slides.add_slide(blank)
    heading(s, 6, "Market & Business Potential", "A potential B2B investigation layer for banks and payment service providers.")
    offers = [
        ("Institution-hosted or SaaS", "License the investigation workspace alongside existing transaction monitoring systems."),
        ("Flexible adoption", "Start with individual-bank triage; add controlled multi-bank collaboration as governance allows."),
        ("Pilot-led validation", "Measure investigator time, alert burden and false merchant reviews before commercial commitments."),
    ]
    for i, (name, body) in enumerate(offers):
        y = 2.08 + i * 1.12
        text(s, 0.73, y, 5.04, 0.37, name, 16, INK, True)
        text(s, 0.73, y + 0.41, 5.04, 0.64, body, 13.5, MUTED)
    rect(s, 0.72, 5.56, 5.08, 0.87, SAGE)
    text(s, 0.91, 5.71, 4.67, 0.55,
         f"{detection['shared_only']}/{detection['total_planted_mules']} shared-only detections  ·  {pooled['merchant_fp']}/{pooled['merchant_total']} merchant false alerts", 14, GREEN, True)

    screenshot(s, "08_blind_challenge.png", 6.15, 2.10, 6.47,
               f"Live blind challenge: {pct(blind_mode['precision'])} precision, {pct(blind_mode['recall'])} recall; {blind_mode['merchant_false_positives']}/{blind_mode['merchant_total']} merchant false alerts.")
    text(s, 6.16, 6.60, 6.47, 0.24, "Commercial outcomes remain untested; results use synthetic cohorts.", 10, MUTED)

    # 07. Scalability & Future Scope.
    s = prs.slides.add_slide(blank)
    heading(s, 7, "Scalability & Future Scope", "A verified prototype with a practical path toward governed, institution-scale deployment.")
    rect(s, 0.72, 2.10, 11.90, 1.36, SAGE)
    benchmark_items = [
        (f"{benchmark['account_count']:,}", "synthetic accounts"),
        (f"{benchmark['transaction_count']:,}", "synthetic transactions"),
        (f"{benchmark['pipeline_compute_ms']:.0f} ms", "median graph scoring"),
    ]
    for i, (value, label) in enumerate(benchmark_items):
        x = 0.98 + i * 3.96
        text(s, x, 2.26, 3.63, 0.58, value, 30, INK, font=TITLE)
        text(s, x, 2.91, 3.63, 0.28, label, 13, MUTED)
        if i < 2:
            line(s, x + 3.69, 2.33, x + 3.69, 3.21)
    text(s, 0.74, 3.58, 11.86, 0.37, f"Three local benchmark trials · p95 {benchmark['p95_compute_ms']:.0f} ms · Graph, feature and risk computation", 10.5, MUTED)

    roadmap = [
        ("Current prototype", "React and FastAPI on Vercel Hobby; seeded, repeatable synthetic data.", GREEN),
        ("Next engineering step", "Incremental graph updates, streaming ingestion and durable shared storage.", INK),
        ("Institutional validation", "Authorized connectors, access control, audit logs, privacy-aware pilots and workload measurement.", INK),
    ]
    for i, (name, body, color) in enumerate(roadmap):
        x = 0.72 + i * 4.02
        line(s, x, 4.25, x + 3.70, 4.25, color, 3)
        text(s, x, 4.47, 3.70, 0.45, name, 18, INK, True)
        text(s, x, 5.09, 3.67, 1.22, body, 15, MUTED)

    # 08. If We Had More Time.
    s = prs.slides.add_slide(blank)
    heading(s, 8, "If We Had More Time", "Three priorities for turning the simulation into a credible, evaluated partner pilot.")
    plans = [
        ("01", "Broader and tougher validation", "Expand genuinely held-out patterns, seasonal merchant behavior, calibrated graph models and drift monitoring."),
        ("02", "Privacy and audit controls", "Introduce authenticated permissions, authorized data exchange and cryptographic signatures; evaluate privacy-enhancing techniques."),
        ("03", "Independent pilot evidence", "Work with authorized partners to stress-test scale, review fairness and measure investigator outcomes."),
    ]
    for i, (number, label, body) in enumerate(plans):
        y = 2.14 + i * 1.10
        text(s, 0.73, y, 0.75, 0.54, number, 24, GREEN, font=TITLE)
        text(s, 1.55, y + 0.01, 4.48, 0.39, label, 18, INK, True)
        text(s, 6.20, y + 0.03, 6.32, 0.75, body, 14, MUTED)
        if i < 2:
            line(s, 0.73, y + 0.93, 12.60, y + 0.93)

    rect(s, 0.72, 5.67, 11.90, 0.92, SAGE)
    text(s, 0.91, 5.84, 2.04, 0.32, "Explore MuleTrace", 15.5, INK, True)
    text(s, 3.05, 5.86, 4.43, 0.31, "muletrace-five.vercel.app", 14, GREEN, url=LIVE_URL)
    text(s, 7.63, 5.86, 4.72, 0.31, "github.com/ArindamJaiman/MuleTrace", 14, GREEN, url=GITHUB_URL)
    text(s, 0.91, 6.22, 1.43, 0.23, "Industry context", 10, MUTED)
    text(s, 2.38, 6.22, 1.35, 0.23, "RBIH MuleHunter", 10, GREEN, url="https://emtechrepository.rbihub.in/projects/mulehunter")
    text(s, 3.86, 6.22, 1.45, 0.23, "BIS Project Aurora", 10, GREEN, url="https://www.bis.org/project/aurora")
    text(s, 5.48, 6.22, 1.42, 0.23, "BIS Project Hertha", 10, GREEN, url="https://www.bis.org/publications/project-hertha-identifying-financial-crime-patterns-real-time-retail-payment-systems")

    assert len(prs.slides) == SLIDE_COUNT
    prs.core_properties.title = "MuleTrace — Cross-Bank Fraud Intelligence Platform"
    prs.core_properties.subject = "HACKDAY 2.0 · FIN06"
    prs.core_properties.author = "Arindam Jaiman / Team Caffeine"
    prs.save(str(OUT))
    print(f"Saved {OUT} ({len(prs.slides)} slides: cover + seven topics)")


if __name__ == "__main__":
    main()
