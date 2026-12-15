# Support-intent routing with out-of-scope detection

Type a customer-support message and the app routes it to one of 150 support intents (CLINC150), or says
"Not sure: escalate to a human agent" when the model is not confident enough. Educational prototype for the
CMP020L016 Deep Learning Applications portfolio (University of Roehampton). It runs locally on CPU and needs no internet.

Training notebook (Colab): <https://colab.research.google.com/drive/1iIL0opDd1kJpUrWOLrq_NscR45dfVXRX?usp=sharing>
Model Weights Drive Link : <https://drive.google.com/file/d/1Kzh8-e7P0qS-YtnYV-vjqUtJTyDoJok0/view?usp=drive_link>
## How to run

Needs Python 3.10 or later. Tested on: Apple M1 (macOS-15.5-arm64-arm-64bit), Python 3.12.0, torch 2.14.1, transformers 5.22.1, CPU only. One prediction takes a median 15 ms.

```bash
git clone https://github.com/YOU/support-intent-routing
cd support-intent-routing
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Weights.** `model/best_model.pth` (268 MB) is over GitHub's 100 MB limit, so it is not in the repository.
Download it from YOUR_DRIVE_LINK and save it as `model/best_model.pth`. All other model files are already in `model/`.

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

* **Model:** `distilbert-base-uncased` fine-tuned for 150-way intent classification
  (configuration E3_full_lr5e-5_ep3, learning rate 5e-05, 3 epochs, seed 42).
  Out-of-scope handling: `max_softmax_threshold`; temperature T = 0.828; escalation threshold = 0.94
  (both chosen on the validation set).
* **Data:** CLINC150 `data_full` (Larson et al., EMNLP-IJCNLP 2019), https://github.com/clinc/oos-eval,
  licence **CC BY 3.0**. The dataset is not committed; the notebook downloads it.
* **Headline results** (validation set: 3,000 in-scope and 100 out-of-scope queries; seed 42; threshold 0.94).
  These are **preliminary**: the test set has not been used yet.

| Metric | Value |
|---|---|
| In-scope accuracy ignoring escalation (closed-set) | 0.957 |
| In-scope accuracy at the threshold (routed AND correct) | 0.883 |
| Out-of-scope recall at the threshold | 0.960 |
| Out-of-scope precision at the threshold | 0.227 |
| AUROC of confidence for out-of-scope detection | 0.960 |

## Known limitations

* English only, 10 domains, short single-turn crowd-sourced queries. Real support traffic will differ.
* Only 100 out-of-scope validation queries, so the threshold and the out-of-scope recall are uncertain estimates.
* Confidence is the model's own estimate, not a guarantee. Questions that look like a supported topic can still be answered wrongly.
* It is a prototype for learning and must not be used to make decisions about real customers.


