#!/usr/bin/env python
"""Runs every Milestone 3 step in order: evidence -> diagram -> screenshots -> README -> PDF -> Word copy.

  python scripts/run_all.py --name "Your Name" --student-id "12345678" \
      --repo-url "https://github.com/you/support-intent-routing" --weights-url "https://..." --colab-url "https://..."

Written with AI assistance (Claude, Anthropic); read, run and tested by the author.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ap = argparse.ArgumentParser()
ap.add_argument("--name", required=True)
ap.add_argument("--student-id", default="")
ap.add_argument("--repo-url", default="<GitHub repository URL>")
ap.add_argument("--weights-url", default="<link to best_model.pth>")
ap.add_argument("--colab-url", default="<Colab notebook link>")
ap.add_argument("--skip-screenshots", action="store_true", help="use screenshots you took by hand in docs/screenshots/")
a = ap.parse_args()


def run(label, *cmd, required=True):
    print(f"\n=== {label} ===", flush=True)
    code = subprocess.run([sys.executable, *cmd], cwd=ROOT).returncode
    if code != 0 and required:
        sys.exit(f"\nSTOPPED at '{label}' (exit code {code}). Fix this step, then run the command again.")
    return code


run("1/5 Testing evidence (parity, unseen inputs, invalid input, CPU time, pytest)", "scripts/m3_evidence.py")
run("2/5 Design diagram", "scripts/make_diagram.py")
if not a.skip_screenshots:
    if run("3/5 Interface screenshots", "scripts/take_screenshots.py", required=False) != 0:
        print("\nScreenshots could not be taken automatically. Take these 4 by hand (Cmd+Shift+4) with `python app.py` running and save them in "
              "docs/screenshots/ as 01_input.png, 02_result_routed.png, 03_result_escalated.png, 04_invalid_input.png, "
              "then run this command again with --skip-screenshots.")
        sys.exit(1)
run("4/5 README", "scripts/make_readme.py", "--repo-url", a.repo_url, "--weights-url", a.weights_url, "--colab-url", a.colab_url)
run("5/5 Milestone 3 PDF", "scripts/build_report.py", "--name", a.name, "--student-id", a.student_id,
    "--repo-url", a.repo_url, "--weights-url", a.weights_url)

def real(url):
    return url if url.startswith("http") else ""


print("\n=== 6/6 Word copy (editable) ===", flush=True)
code = subprocess.run([sys.executable, "scripts/build_report_docx.py", "--name", a.name, "--student-id", a.student_id,
                       "--repo-url", real(a.repo_url), "--weights-url", real(a.weights_url)], cwd=ROOT).returncode
if code != 0:
    print("The Word copy was not built (is python-docx installed? pip install python-docx). The PDF above is still fine.")
print("\nDONE. Edit docs/Milestone3_Deployment_Document.docx if you like, export it to PDF, and submit ONE PDF plus your GitHub link on Moodle.")
