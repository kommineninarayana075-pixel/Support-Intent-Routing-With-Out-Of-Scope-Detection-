#!/usr/bin/env python
"""Writes README.md from model/config.json and docs/evidence.json, so every number in it comes from a file.

Run from the repository root:
  python scripts/make_readme.py --repo-url https://github.com/you/support-intent-routing --weights-url "https://..." --colab-url "https://..."

"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ap = argparse.ArgumentParser()
ap.add_argument("--repo-url", default="<your GitHub repository URL>")
ap.add_argument("--weights-url", default="<ADD LINK TO best_model.pth>")
ap.add_argument("--colab-url", default="<your Colab notebook link>")
args = ap.parse_args()

cfg = json.loads((ROOT / "model" / "config.json").read_text())
m, sel = cfg["validation_metrics"], cfg["selected_config"]
ev_path = ROOT / "docs" / "evidence.json"
ev = json.loads(ev_path.read_text()) if ev_path.exists() else None
weights_mb = (ROOT / "model" / "best_model.pth").stat().st_size / 1e6 if (ROOT / "model" / "best_model.pth").exists() else None

tested = ""
if ev:
    e, lat = ev["environment"], ev["latency"]
    tested = (f"Tested on: {lat['cpu']} ({e['platform']}), Python {e['python']}, torch {e['torch']}, "
              f"transformers {e['transformers']}, CPU only. One prediction takes a median {lat['median_ms']:.0f} ms.")

readme = f"""# Support-intent routing with out-of-scope detection

Type a customer-support message and the app routes it to one of 150 support intents (CLINC150), or says
"Not sure: escalate to a human agent" when the model is not confident enough. Educational prototype for the
CMP020L016 Deep Learning Applications portfolio (University of Roehampton). It runs locally on CPU and needs no internet.

Repository: {args.repo_url}  |  Training notebook (Colab): {args.colab_url}

## How to run

Needs Python 3.10 or later. {tested}

```bash
git clone {args.repo_url}
cd support-intent-routing
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

**Weights.** `model/best_model.pth` ({f'{weights_mb:.0f} MB' if weights_mb else 'about 255 MB'}) is over GitHub's 100 MB limit, so it is not in the repository.
Download it from {args.weights_url} and save it as `model/best_model.pth`. All other model files are already in `model/`.

```bash
python -m pytest tests               # smoke test, invalid input, offline/CPU check, notebook-vs-app parity
python app.py                        # then open http://127.0.0.1:5000 in a browser
```

## What is in the repository

```
app.py                Flask routes only (no model code)
src/                  preprocessing.py (same transforms as training), model.py (rebuilds the network), inference.py (predict)
templates/ static/    the web interface (HTML/CSS)
model/                config.json, classes.json, tokenizer/, hf_config/, parity_reference.json (+ best_model.pth, see above)
tests/                smoke, invalid-input, offline/CPU and parity tests
scripts/              evidence, diagram, screenshot, README and report generators
docs/                 testing evidence, design diagram, screenshots, Milestone 3 document
notebook/             training.ipynb (data, model, training, experiments) and its figures
```

## Model, data and results

* **Model:** `{cfg['base_model']}` fine-tuned for {cfg['num_labels']}-way intent classification
  (configuration {sel['name']}, learning rate {sel['lr']}, {sel['epochs']} epochs, seed {sel['seed']}).
  Out-of-scope handling: `{cfg['oos_handling']}`; temperature T = {cfg['temperature']:.3f}; escalation threshold = {cfg['threshold']:.2f}
  (both chosen on the validation set).
* **Data:** CLINC150 `data_full` (Larson et al., EMNLP-IJCNLP 2019), https://github.com/clinc/oos-eval,
  licence **CC BY 3.0**. The dataset is not committed; the notebook downloads it.
* **Headline results** (validation set: 3,000 in-scope and 100 out-of-scope queries; seed {sel['seed']}; threshold {cfg['threshold']:.2f}).
  These are **preliminary**: the test set has not been used yet.

| Metric | Value |
|---|---|
| In-scope accuracy ignoring escalation (closed-set) | {m['closed_set_acc']:.3f} |
| In-scope accuracy at the threshold (routed AND correct) | {m['in_scope_acc@thr']:.3f} |
| Out-of-scope recall at the threshold | {m['oos_recall@thr']:.3f} |
| Out-of-scope precision at the threshold | {m['oos_precision@thr']:.3f} |
| AUROC of confidence for out-of-scope detection | {m['auroc']:.3f} |

## Known limitations

* English only, 10 domains, short single-turn crowd-sourced queries. Real support traffic will differ.
* Only 100 out-of-scope validation queries, so the threshold and the out-of-scope recall are uncertain estimates.
* Confidence is the model's own estimate, not a guarantee. Questions that look like a supported topic can still be answered wrongly.
* It is a prototype for learning and must not be used to make decisions about real customers.

## Credits

* DistilBERT (Sanh et al., 2019) and Hugging Face `transformers`; CLINC150 (Larson et al., 2019).
* The Flask app, `src/`, tests and helper scripts were written with the help of an AI assistant (Claude, Anthropic),
  then read, run and checked by the author; each file says so in its header comment.
  The training notebook was also built with AI assistance, as declared in the AI-use declaration of the report.
"""
(ROOT / "README.md").write_text(readme)
print("Wrote README.md")
