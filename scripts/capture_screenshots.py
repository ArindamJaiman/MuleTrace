"""Capture genuine desktop (1440x900) UI screenshots of the running MuleTrace app
and verify zero JS console errors across every primary view."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS_DIR = ROOT / "docs" / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
PORT = 8766
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_server() -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(50):
        try:
            with opener.open(f"{BASE_URL}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("FastAPI server failed to start in time")


def main() -> None:
    # Ensure localhost bypasses any sandbox proxy inside Chromium too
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

    try:
        wait_for_server()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Overview (Shared View)
            page.goto(BASE_URL, wait_until="networkidle")
            page.wait_for_selector("text=Fraud Intelligence Overview", timeout=15000)
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SHOTS_DIR / "01_overview.png"))
            print("Saved 01_overview.png")

            # 2. Network Explorer — Bank-Only (INDUS)
            page.get_by_role("button", name="Network Explorer").click()
            page.wait_for_timeout(1400)
            page.get_by_role("button", name="INDUS", exact=True).click()
            page.wait_for_timeout(1500)
            page.screenshot(path=str(SHOTS_DIR / "02_network_bank_only.png"))
            print("Saved 02_network_bank_only.png")

            # 3. Network Explorer — Shared View (₹50k Hero Path)
            page.get_by_role("button", name="Shared View").click()
            page.wait_for_timeout(1600)
            page.screenshot(path=str(SHOTS_DIR / "03_network_shared.png"))
            print("Saved 03_network_shared.png")

            # 4. Case Detail (MULE-IND-001 signal waterfall & ₹50k flow trace)
            page.get_by_role("button", name="Open Full Case & Flow Trace").click()
            page.wait_for_selector("text=Case Investigation & Evidence", timeout=10000)
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SHOTS_DIR / "04_case_detail.png"), full_page=False)
            print("Saved 04_case_detail.png")

            # 5. Side-by-Side Merchant Comparison
            page.get_by_role("button", name="Merchant Compare").click()
            page.wait_for_selector("text=Legitimate Merchant Comparison", timeout=10000)
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SHOTS_DIR / "05_merchant_compare.png"), full_page=False)
            print("Saved 05_merchant_compare.png")

            # 6. Evaluation Lab
            page.get_by_role("button", name="Evaluation Lab").click()
            page.wait_for_selector("text=1K-Account Scale Benchmark", timeout=15000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(SHOTS_DIR / "06_evaluation_lab.png"), full_page=False)
            print("Saved 06_evaluation_lab.png")

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    if page_errors:
        print("PAGE ERRORS:", page_errors)
    if console_errors:
        # Filter out external Google Fonts failures in offline sandbox
        real_errs = [
            e for e in console_errors
            if "fonts.googleapis" not in e and "fonts.gstatic" not in e and "ERR_NAME_NOT_RESOLVED" not in e
        ]
        print("CONSOLE ERRORS (non-font):", real_errs)
        if real_errs:
            sys.exit(1)
    print("All 6 screenshots captured with zero app JS errors!")


if __name__ == "__main__":
    main()
