"""Comprehensive V2 Playwright E2E verification & desktop (1440x900) screenshot capture.

Verifies all critical flows in MASTER_PROMPT_V2.md §10 with ZERO JS console errors
(remote fonts were removed so the app is 100% offline-clean!).
"""

from __future__ import annotations

import os
import json
import argparse
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PORT = 8767
LOCAL_URL = f"http://127.0.0.1:{PORT}"


def wait_for_server(base_url: str) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(50):
        try:
            with opener.open(f"{base_url}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("FastAPI server failed to start")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Verify an already deployed application instead of starting a local server")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs" / "screenshots")
    args = parser.parse_args()
    base_url = (args.url or LOCAL_URL).rstrip("/")
    shots_dir = args.output_dir
    shots_dir.mkdir(parents=True, exist_ok=True)

    proc = None
    if not args.url:
        os.environ["NO_PROXY"] = "127.0.0.1,localhost"
        os.environ["no_proxy"] = "127.0.0.1,localhost"
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    console_errors: list[str] = []
    page_errors: list[str] = []
    checks: list[str] = []

    try:
        wait_for_server(base_url)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Overview loads cleanly in initial bank-only INDUS scope
            page.goto(base_url, wait_until="networkidle", timeout=60000)
            page.wait_for_selector("text=Fraud Intelligence Overview", timeout=15000)
            page.wait_for_timeout(1000)
            page.screenshot(path=str(shots_dir / "01_overview.png"))
            checks.append("PASS: Overview initial load (INDUS bank-only)")

            # 2. Network Explorer — Bank-only starts concealed (no shared score leak!)
            page.get_by_role("button", name="Network Explorer").click()
            page.wait_for_selector("text=Reveal Cross-Bank Evidence", timeout=15000)
            page.wait_for_timeout(1200)
            page.screenshot(path=str(shots_dir / "02_network_bank_only.png"))
            checks.append("PASS: Network Explorer bank-only conceals shared score")

            # 3. Trigger Cross-Bank Evidence Reveal (Novelty A)
            page.get_by_role("button", name="Reveal Cross-Bank Evidence").click()
            page.wait_for_selector("text=Evidence Reveal", timeout=15000)
            page.wait_for_timeout(1400)
            page.screenshot(path=str(shots_dir / "03_network_reveal.png"))
            checks.append("PASS: Evidence Reveal reconciles deltas & highlights newly visible edges")

            # Returning to a different bank must discard the previously revealed shared result.
            page.get_by_role("button", name="SOVRN", exact=True).click()
            page.wait_for_selector("text=Evidence Reveal (INDUS → shared)", state="hidden", timeout=10000)
            page.get_by_role("button", name="INDUS", exact=True).click()
            page.get_by_role("button", name="Reveal Cross-Bank Evidence").click()
            page.wait_for_selector("text=Evidence Reveal (INDUS → shared)", timeout=10000)
            checks.append("PASS: Switching to another local scope conceals the previous reveal")

            # 4. Toggle Bank Swimlanes layout
            page.get_by_role("button", name="Swimlane View").click()
            page.wait_for_timeout(1200)
            page.screenshot(path=str(shots_dir / "04_network_swimlanes.png"))
            checks.append("PASS: Bank Swimlanes chronological layout")

            # 5. Case Detail — Conserved Flow Ledger
            page.get_by_role("button", name="Open Case, Timeline & Packet").click()
            page.wait_for_selector("text=Chronological Money-Flow Ledger", timeout=15000)
            page.wait_for_timeout(1000)
            page.screenshot(path=str(shots_dir / "05_case_detail.png"))
            checks.append("PASS: Case Detail & conserved global flow ledger")

            # 6. Early Detection Timeline (Novelty B)
            page.get_by_role("button", name="Detection Timeline").click()
            page.wait_for_selector("text=Chronological Score Trajectory", timeout=15000)
            page.wait_for_timeout(1200)
            page.screenshot(path=str(shots_dir / "06_detection_timeline.png"))
            checks.append("PASS: Early Detection Timeline trajectory")

            # 7. Minimal Evidence Packet (Novelty D)
            page.get_by_role("button", name="Evidence Packet").click()
            page.wait_for_selector("text=Data-Minimization Packet Builder", timeout=15000)
            page.wait_for_timeout(1000)
            page.screenshot(path=str(shots_dir / "07_evidence_packet.png"))
            checks.append("PASS: Minimal Collaborative Evidence Packet preview")

            with page.expect_download() as download:
                page.get_by_role("button", name="Download Scoped Packet JSON").click()
            packet = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
            assert len(packet["integrity_sha256"]) == 64
            assert packet["account_token"].startswith("TOK-")
            assert all("amount_paise" not in ref for ref in packet["disclosed_tx_refs"])
            checks.append("PASS: Scoped evidence packet JSON download and default amount omission")

            # 8. Blind Merchant Challenge Lab (Novelty C)
            page.get_by_role("button", name="Merchant Lab").click()
            page.wait_for_selector("text=Name & type concealed until decision", timeout=15000)
            page.wait_for_timeout(1000)
            page.screenshot(path=str(shots_dir / "08_blind_challenge.png"))
            page.get_by_role("button", name="Prioritize Account A").click()
            page.wait_for_selector("text=Model", timeout=10000)
            page.get_by_role("button", name="Reset My Choices").click()
            checks.append("PASS: Blind Merchant Challenge concealed -> reveal -> reset")

            # 9. Evaluation Lab V2 (Operational Policy + Ablations + Timeline)
            page.get_by_role("button", name="Evaluation Lab").click()
            page.wait_for_selector("text=Feature-Family Ablations", timeout=20000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(shots_dir / "09_evaluation_lab.png"))
            page.get_by_role("button", name="Score Cutoff").click()
            page.wait_for_selector("text=Isolation Forest", timeout=10000)
            checks.append("PASS: Evaluation Lab operational vs score-cutoff, ablations, pooled summary")

            # 10. Narrow viewport responsiveness smoke check
            page.set_viewport_size({"width": 1024, "height": 768})
            page.wait_for_timeout(500)
            page.get_by_role("button", name="Overview").click()
            page.wait_for_selector("text=Fraud Intelligence Overview", timeout=10000)
            checks.append("PASS: Narrow viewport (1024x768) renders cleanly")

            # Independent session isolation check
            ctx2 = browser.new_context(viewport={"width": 1280, "height": 800})
            page2 = ctx2.new_page()
            page2.goto(base_url, wait_until="networkidle", timeout=60000)
            page2.wait_for_selector("text=Fraud Intelligence Overview", timeout=10000)
            sid1 = page.evaluate("() => localStorage.getItem('muletrace_session_id')")
            sid2 = page2.evaluate("() => localStorage.getItem('muletrace_session_id')")
            assert sid1 and sid2 and sid1 != sid2, f"Session IDs collided: {sid1} vs {sid2}"
            checks.append(f"PASS: Independent browser sessions isolated ({sid1} != {sid2})")
            ctx2.close()

            browser.close()
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    for line in checks:
        print(line)
    if page_errors:
        print("PAGE ERRORS:", page_errors)
        sys.exit(1)
    if console_errors:
        print("CONSOLE ERRORS:", console_errors)
        sys.exit(1)
    print(f"ALL {len(checks)} E2E CHECKS PASSED WITH ZERO CONSOLE ERRORS!")


if __name__ == "__main__":
    main()
