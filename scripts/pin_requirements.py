#!/usr/bin/env python
"""Writes requirements.txt (runtime) and requirements-dev.txt (tests + document tools) with pinned versions.

  python scripts/pin_requirements.py --seed   BEFORE the first install: pins torch and transformers to the versions
                                              the model was trained and exported with (read from model/config.json).
  python scripts/pin_requirements.py          AFTER the tests pass: pins every package to the version installed here,
                                              so a clean clone installs exactly what you tested.

"""
import argparse
import json
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ["torch", "transformers", "numpy", "flask"]
DEV = ["pytest", "reportlab", "matplotlib", "pillow", "pypdf", "playwright"]

ap = argparse.ArgumentParser()
ap.add_argument("--seed", action="store_true", help="pin torch/transformers from model/config.json, leave the rest unpinned")
args = ap.parse_args()


def installed(pkg):
    try:
        return metadata.version(pkg).split("+")[0]      # '2.9.0+cu126' -> '2.9.0'
    except metadata.PackageNotFoundError:
        return None


if args.seed:
    versions = json.loads((ROOT / "model" / "config.json").read_text())["versions"]
    runtime = [f"torch=={versions['torch'].split('+')[0]}", f"transformers=={versions['transformers']}", "numpy", "flask"]
    dev = list(DEV)
else:
    runtime, dev, missing = [], [], []
    for pkgs, out in ((RUNTIME, runtime), (DEV, dev)):
        for pkg in pkgs:
            v = installed(pkg)
            (out.append(f"{pkg}=={v}") if v else missing.append(pkg))
    if missing:
        print("Not installed here (left out):", ", ".join(missing))

(ROOT / "requirements.txt").write_text("\n".join(runtime) + "\n")
(ROOT / "requirements-dev.txt").write_text("\n".join(dev) + "\n")
print("requirements.txt:\n  " + "\n  ".join(runtime))
print("requirements-dev.txt:\n  " + "\n  ".join(dev))
