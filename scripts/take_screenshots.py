#!/usr/bin/env python
"""Starts the real Flask app and takes the interface screenshots for the Milestone 3 document.

Saves to docs/screenshots/: 01_input.png, 02_result_routed.png, 03_result_escalated.png, 04_invalid_input.png
Needs:  pip install playwright   and either Google Chrome installed, or   python -m playwright install chromium
If anything fails, take the four screenshots by hand with Cmd+Shift+4 and save them under those names.

Run from the repository root:  python scripts/take_screenshots.py
"""
import json
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app import app  # noqa: E402

SHOTS = ROOT / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 5055

# Pick one routed and one escalated example from the unseen-input evidence (falls back to fixed examples).
routed_msg, escalated_msg = "i lost my card, can you block it?", "asdf qwerty zxcv"
evidence = ROOT / "docs" / "evidence.json"
if evidence.exists():
    unseen = json.loads(evidence.read_text())["unseen"]
    routed = [u["text"] for u in unseen if not u["escalate"]]
    escalated = [u["text"] for u in unseen if u["escalate"]]
    routed_msg = routed[0] if routed else routed_msg
    escalated_msg = escalated[0] if escalated else escalated_msg

server = make_server("127.0.0.1", PORT, app, threaded=True)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
URL = f"http://127.0.0.1:{PORT}/"


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        pass
    try:
        return p.chromium.launch(channel="chrome")            # uses the Google Chrome already on the computer
    except Exception:
        pass
    path = os.environ.get("CHROME_PATH")
    if path:
        return p.chromium.launch(executable_path=path)
    raise RuntimeError("No browser for Playwright. Run: python -m playwright install chromium")


try:
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 640, "height": 700}, device_scale_factor=2)

        page.goto(URL)
        page.screenshot(path=str(SHOTS / "01_input.png"), full_page=True)

        for name, message in [("02_result_routed.png", routed_msg), ("03_result_escalated.png", escalated_msg),
                              ("04_invalid_input.png", "")]:
            page.goto(URL)
            page.fill("#message", message)
            page.click("button[type=submit]")
            page.wait_for_load_state()
            page.screenshot(path=str(SHOTS / name), full_page=True)
            print(f"saved {name}  (message: {message!r})")
        browser.close()
finally:
    server.shutdown()
print("Screenshots saved in", SHOTS)
