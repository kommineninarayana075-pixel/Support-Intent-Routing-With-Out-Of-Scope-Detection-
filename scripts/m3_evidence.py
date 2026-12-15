#!/usr/bin/env python
"""Collects the Milestone 3 testing evidence and writes docs/evidence.json and docs/evidence.md.

 1. parity      - the same inputs give the same probabilities in the notebook and in the app
 2. unseen      - messages that are NOT from CLINC150 (edit docs/unseen_inputs.txt to change them)
 3. invalid     - bad input must give a message, never a crash
 4. latency     - time for one prediction on this computer's CPU
 5. pytest      - the automated tests

Run from the repository root:  python scripts/m3_evidence.py


"""
import json
import platform
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import flask
import numpy as np
import torch
import transformers

from src.inference import MODEL_DIR, IntentRouter

DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

DEFAULT_UNSEEN = [
    "# One message per line. These must NOT come from CLINC150. Include some off-topic ones.",
    "my debit card got swallowed by the cash machine, what should i do",
    "please remind me to call my mum at six this evening",
    "how long should i boil an egg for a runny yolk",
    "i think someone has been using my credit card without my permission",
    "book me a table for two at an italian place on friday night",
    "can u tell me how much i spent on takeaway last month",
    "recommend a good horror film to watch tonight",
    "what is the capital city of australia",
    "asdf qwerty zxcv",
]
unseen_file = DOCS / "unseen_inputs.txt"
if not unseen_file.exists():
    unseen_file.write_text("\n".join(DEFAULT_UNSEEN) + "\n")
unseen_messages = [ln.strip() for ln in unseen_file.read_text().splitlines() if ln.strip() and not ln.startswith("#")]

# Warn if any "unseen" message is actually a CLINC150 query (needs data/data_full.json; see the README steps).
data_file = ROOT / "data" / "data_full.json"
if data_file.exists():
    clinc = {t.strip().lower() for part in json.loads(data_file.read_text()).values() for t, _ in part}
    overlap = [m for m in unseen_messages if m.strip().lower() in clinc]
    print("Overlap with CLINC150:", overlap if overlap else "none, all unseen messages are new")
    if overlap:
        sys.exit("These messages are in CLINC150, so they are not unseen. Replace them in docs/unseen_inputs.txt.")
else:
    print("(data/data_full.json not found, so the CLINC150 overlap check was skipped)")

print("Loading the model (as the app does, once)...")
t0 = time.perf_counter()
router = IntentRouter()
load_seconds = time.perf_counter() - t0

# ------------------------------------------------------------------ 1. parity
reference = json.loads((MODEL_DIR / "parity_reference.json").read_text())
parity = []
for ref in reference:
    p_nb = np.array(ref["probs"])
    p_app = router.predict_proba([ref["text"]])[0]
    i_nb, i_app = int(p_nb.argmax()), int(p_app.argmax())
    res = router.predict(ref["text"])
    parity.append({
        "text": ref["text"],
        "notebook_top": router.classes[i_nb], "notebook_prob": float(p_nb[i_nb]),
        "app_top": router.classes[i_app], "app_prob": float(p_app[i_app]),
        "max_abs_diff": float(np.abs(p_app - p_nb).max()),
        "notebook_decision": ref["decision"],
        "app_decision": "escalate" if res["escalate"] else res["intent"],
    })
parity_ok = all(r["max_abs_diff"] < 1e-3 and r["notebook_decision"] == r["app_decision"] for r in parity)

# ------------------------------------------------------------------ 2. unseen inputs
unseen = []
for msg in unseen_messages:
    res = router.predict(msg)
    unseen.append({"text": msg, "escalate": res["escalate"], "intent": res["intent"], "domain": res["domain"],
                   "best_guess": res["best_guess"], "confidence": res["confidence"],
                   "top3": [[a, b] for a, b in res["top3"]]})

# ------------------------------------------------------------------ 3. invalid input (through the real Flask app)
from app import app  # noqa: E402  (importing app loads a second copy of the model; that is fine)

app.config["TESTING"] = True
client = app.test_client()
invalid_cases = [("Empty text", ""), ("Spaces only", "   "), ("Symbols only", "?!?!"),
                 ("Over-long message (600 characters)", "x " * 300), ("Oversized request (40 KB)", "a" * 40000)]
invalid = []
for label, payload in invalid_cases:
    r = client.post("/", data={"message": payload})
    html = r.get_data(as_text=True)
    m = re.search(r'<span>(.*?)</span></div>', html, re.S)
    shown = re.sub(r"\s+", " ", m.group(1)).strip() if m and "Could not route" in html else ""
    invalid.append({"case": label, "status": r.status_code, "message_shown": shown,
                    "crashed": r.status_code >= 500})

# ------------------------------------------------------------------ 4. latency on this CPU
MESSAGE = "can you freeze my bank account right now"
for _ in range(5):
    router.predict(MESSAGE)                                # warm-up
times = []
for _ in range(100):
    t = time.perf_counter()
    router.predict(MESSAGE)
    times.append((time.perf_counter() - t) * 1000)
e2e = []
for _ in range(30):
    t = time.perf_counter()
    client.post("/", data={"message": MESSAGE})
    e2e.append((time.perf_counter() - t) * 1000)


def internet_reachable():
    """True if this computer can reach the internet right now (the app must work when this is False)."""
    import socket
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2).close()
        return True
    except OSError:
        return False


def cpu_name():
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True,
                              timeout=5).stdout.strip() or platform.processor()
    except Exception:
        return platform.processor() or platform.machine()


latency = {
    "message": MESSAGE, "runs": len(times),
    "median_ms": statistics.median(times), "mean_ms": statistics.mean(times),
    "p95_ms": float(np.percentile(times, 95)), "min_ms": min(times), "max_ms": max(times),
    "flask_end_to_end_median_ms": statistics.median(e2e),
    "model_load_seconds": load_seconds,
    "cpu": cpu_name(), "torch_threads": torch.get_num_threads(),
}

# ------------------------------------------------------------------ 5. automated tests
proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                      cwd=ROOT, capture_output=True, text=True)
summary = (proc.stdout.strip().splitlines() or [""])[-1]
passed = re.search(r"(\d+) passed", summary)
failed = re.search(r"(\d+) failed", summary)
pytest_result = {"summary": summary, "passed": int(passed.group(1)) if passed else 0,
                 "failed": int(failed.group(1)) if failed else 0, "ok": proc.returncode == 0}

evidence = {
    "environment": {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
                    "torch": torch.__version__, "transformers": transformers.__version__, "flask": flask.__version__,
                    "device": next(router.model.parameters()).device.type,
                    "hf_hub_offline": __import__("os").environ.get("HF_HUB_OFFLINE"),
                    "internet_reachable": internet_reachable()},
    "parity": parity, "parity_ok": parity_ok, "unseen": unseen, "invalid": invalid, "latency": latency, "pytest": pytest_result,
}
(DOCS / "evidence.json").write_text(json.dumps(evidence, indent=2))

lines = ["# Milestone 3 testing evidence", "", f"Machine: {latency['cpu']} | Python {evidence['environment']['python']} | "
         f"torch {evidence['environment']['torch']} | device: {evidence['environment']['device']} | "
         f"internet reachable during tests: {evidence['environment']['internet_reachable']}", "",
         "## Parity (notebook vs app)", "", "| message | notebook | app | max abs diff | same decision |", "|---|---|---|---|---|"]
for r in parity:
    lines.append(f"| {r['text']} | {r['notebook_top']} {r['notebook_prob']:.3f} | {r['app_top']} {r['app_prob']:.3f} | "
                 f"{r['max_abs_diff']:.1e} | {r['notebook_decision'] == r['app_decision']} |")
lines += ["", "## Unseen inputs", "", "| message | result | confidence | best guess |", "|---|---|---|---|"]
for u in unseen:
    lines.append(f"| {u['text']} | {'ESCALATE' if u['escalate'] else u['intent']} | {u['confidence']:.3f} | {u['best_guess']} |")
lines += ["", "## Invalid input", "", "| case | HTTP | message shown |", "|---|---|---|"]
for v in invalid:
    lines.append(f"| {v['case']} | {v['status']} | {v['message_shown']} |")
lines += ["", "## CPU time for one prediction", "",
          f"median {latency['median_ms']:.1f} ms, p95 {latency['p95_ms']:.1f} ms over {latency['runs']} runs "
          f"(Flask end to end: {latency['flask_end_to_end_median_ms']:.1f} ms; model load: {latency['model_load_seconds']:.1f} s)",
          "", f"## Automated tests", "", f"`{pytest_result['summary']}`"]
(DOCS / "evidence.md").write_text("\n".join(lines) + "\n")

print("\n".join(lines))
print(f"\nParity check {'PASSED' if parity_ok else 'FAILED'}; no crashes on invalid input: {not any(v['crashed'] for v in invalid)}")
print("Saved docs/evidence.json and docs/evidence.md")
sys.exit(0 if parity_ok and pytest_result["ok"] else 1)
