#!/usr/bin/env python
"""Builds the Milestone 3 document (docs/Milestone3_Deployment_Document.pdf, 3-5 pages) from real files:
model/config.json, docs/evidence.json, docs/design_diagram.png and docs/screenshots/*.png.

Run from the repository root (after m3_evidence.py, make_diagram.py and take_screenshots.py):
  python scripts/build_report.py --name "Your Name" --student-id "12345678" --repo-url "https://github.com/..."


"""
import argparse
import datetime
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"

ap = argparse.ArgumentParser()
ap.add_argument("--name", default="Student name")
ap.add_argument("--student-id", default="")
ap.add_argument("--repo-url", default="<GitHub repository URL>")
ap.add_argument("--weights-url", default="<link to best_model.pth>")
args = ap.parse_args()

cfg = json.loads((ROOT / "model" / "config.json").read_text())
ev = json.loads((DOCS / "evidence.json").read_text())
env, lat = ev["environment"], ev["latency"]

# ---------------------------------------------------------------- fonts (DejaVu ships with matplotlib)
fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for name, file in [("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf"), ("DV-I", "DejaVuSans-Oblique.ttf"),
                   ("DV-M", "DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-B")

INK, ACCENT = colors.HexColor("#1d2330"), colors.HexColor("#2f5bd3")
body = ParagraphStyle("body", fontName="DV", fontSize=8.8, leading=12, textColor=INK, spaceAfter=4)
small = ParagraphStyle("small", parent=body, fontSize=7.6, leading=9.8, spaceAfter=0)
cell = ParagraphStyle("cell", parent=body, fontSize=7.6, leading=9.6, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="DV-B")
h1 = ParagraphStyle("h1", parent=body, fontName="DV-B", fontSize=11.5, leading=14, textColor=ACCENT, spaceBefore=9, spaceAfter=4)
h2 = ParagraphStyle("h2", parent=body, fontName="DV-B", fontSize=9.3, leading=12, spaceBefore=6, spaceAfter=3)
title = ParagraphStyle("title", parent=body, fontName="DV-B", fontSize=16, leading=20, spaceAfter=2)
sub = ParagraphStyle("sub", parent=body, fontSize=9.4, leading=12.5, textColor=colors.HexColor("#4a5365"), spaceAfter=2)
caption = ParagraphStyle("caption", parent=body, fontName="DV-I", fontSize=7.4, leading=9.4, alignment=TA_CENTER, spaceAfter=5)
code_style = ParagraphStyle("code", fontName="DV-M", fontSize=6.9, leading=8.8, textColor=INK, backColor=colors.HexColor("#f3f5f8"),
                            borderPadding=(4, 4, 4, 4), spaceBefore=3, spaceAfter=6)

P = lambda text, style=body: Paragraph(text, style)          # noqa: E731  (text must already be XML-safe)
E = escape


def table(rows, widths, header=True, align_right=()):
    data = [[Paragraph(c, cellb if (header and i == 0) else cell) if isinstance(c, str) else c for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c5ccd8")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
             ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9eef8")))
    t.setStyle(TableStyle(style))
    return t


def picture(path, width_cm):
    path = Path(path)
    if not path.exists():
        return P(f"<i>[missing image: {E(path.name)} - run the screenshot / diagram script first]</i>", small)
    w, h = PILImage.open(path).size
    img = Image(str(path), width=width_cm * cm, height=width_cm * cm * h / w)
    img.hAlign = "CENTER"
    return img


def shot(name, label, width_cm=7.9):
    return [picture(SHOTS / name, width_cm), P(label, caption)]


def pct(x):
    return f"{x * 100:.0f}%"


# ---------------------------------------------------------------- content
story = []
story += [P("Milestone 3: Application and Testing", title),
          P("Support-intent routing with out-of-scope detection (CLINC150, DistilBERT)", sub),
          P(f"CMP020L016 Deep Learning Applications, University of Roehampton &middot; {E(args.name)}"
            f"{' (' + E(args.student_id) + ')' if args.student_id else ''} &middot; {datetime.date.today():%d %B %Y}", sub),
          P(f"Repository: {E(args.repo_url)}", sub), Spacer(1, 4)]

# 1 -------------------------------------------------------------- export
sel = cfg["selected_config"]
mdir = ROOT / "model"


def size_of(rel):
    p = mdir / rel
    if p.is_file():
        return f"{p.stat().st_size / 1e6:.1f} MB" if p.stat().st_size > 1e6 else f"{p.stat().st_size / 1e3:.0f} KB"
    if p.is_dir():
        total = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        return f"{total / 1e3:.0f} KB"
    return "missing"


story += [P("1. The export: what leaves Colab", h1),
          P("Training happens in Google Colab. The application loads only the exported files below, so it needs neither the notebook nor the "
            "internet. A <font name='DV-M'>.pth</font> file holds only numbers; the tokenizer, label order, temperature and threshold must "
            "travel with it or the app would give confident but wrong answers.")]
story.append(table([
    ["File (in <font name='DV-M'>model/</font>)", "What it holds", "Why the app needs it"],
    [f"best_model.pth ({size_of('best_model.pth')})", f"state_dict of the selected model: {E(cfg['base_model'])}, configuration {E(sel['name'])}, seed {sel['seed']}",
     "The trained weights"],
    [f"hf_config/ ({size_of('hf_config')})", "Architecture definition", "Rebuilds the network offline, with no download"],
    [f"tokenizer/ ({size_of('tokenizer')})", "The exact tokenizer files used in training", "Identical text-to-token conversion"],
    [f"classes.json ({size_of('classes.json')})", f"The {cfg['num_labels']} labels in the model's own output order, plus an intent-to-domain map",
     "Turns output index into a label; label order can never be shuffled"],
    [f"config.json ({size_of('config.json')})", "max_length, lower-casing, temperature T, threshold, decision rule, validation metrics, library versions",
     "Every decision parameter in one file; nothing is retyped by hand"],
    [f"parity_reference.json ({size_of('parity_reference.json')})", "Notebook probabilities for 3 fixed messages", "Used by the parity test (Section 4.1)"],
], [4.3, 7.0, 6.1]))
pp = cfg["preprocessing"]
story += [Spacer(1, 3),
          P(f"<b>Exported values.</b> max_length = {pp['max_length']}, lower-casing = {pp['lowercase']}, temperature T = {cfg['temperature']:.3f}, "
            f"threshold = {cfg['threshold']:.2f}, labels = {cfg['num_labels']}, out-of-scope handling = {E(cfg['oos_handling'])}. "
            f"T and the threshold were chosen on the validation set (the threshold minimises an expected cost that weights a wrong confident "
            f"route three times an unnecessary escalation). Decision rule: escalate if the best in-scope probability after softmax(logits / T) "
            f"is below the threshold."),
          P("Code that writes the files (excerpt of Section 9 of the training notebook, <font name='DV-M'>notebook/training.ipynb</font>):", small),
          Preformatted(
              'torch.save(final_model.state_dict(), "model/best_model.pth")\n'
              'final_model.config.save_pretrained("model/hf_config")\n'
              'tokenizer.save_pretrained("model/tokenizer")\n'
              'json.dump({"classes": out_classes, "intent_to_domain": intent2domain}, open("model/classes.json", "w"))\n'
              'json.dump(config, open("model/config.json", "w"))     # max_length, T, threshold, metrics, versions\n'
              'json.dump(parity, open("model/parity_reference.json", "w"))', code_style)]

# 2 -------------------------------------------------------------- design
story += [P("2. The design", h1), picture(DOCS / "design_diagram.png", 14.8),
          P("Figure 1. Browser, Flask route, inference module and model. A request goes down; the result comes back up. "
            "The exported files are read once, at start-up.", caption)]
bullets = [
    "<b>Browser:</b> an HTML form and a result page (<font name='DV-M'>templates/index.html</font>, <font name='DV-M'>static/style.css</font>).",
    "<b>app.py:</b> Flask routes only (<font name='DV-M'>/</font> and <font name='DV-M'>/health</font>). It passes the message to the router and turns invalid "
    "input into a message. It contains no model code.",
    "<b>src/inference.py:</b> <font name='DV-M'>IntentRouter</font> loads everything once, validates the text, runs the model and applies T and the threshold. "
    "<font name='DV-M'>preprocessing.py</font> builds tokens from <font name='DV-M'>config.json</font>; <font name='DV-M'>model.py</font> rebuilds the "
    "network from <font name='DV-M'>hf_config/</font> and <font name='DV-M'>best_model.pth</font>.",
    "<b>Offline and CPU:</b> the Hugging Face hub is switched off (<font name='DV-M'>HF_HUB_OFFLINE=1</font>) and weights are loaded with "
    "<font name='DV-M'>map_location='cpu'</font>, so the app needs no internet and no GPU.",
]
story.append(ListFlowable([ListItem(P(b, body), leftIndent=10) for b in bullets], bulletType="bullet", bulletFontSize=6, leftIndent=10))

# 3 -------------------------------------------------------------- interface
story.append(P("3. The interface", h1))
story.append(P("Every page states what the system is for: <i>it routes one customer-support message to one of 150 intents, or recommends a human "
               "agent when it is not confident; it is a prototype, not for real customer decisions; messages stay on the computer and are not "
               "stored.</i> A result shows the predicted intent and domain, the confidence against the threshold (the black mark on the bar), "
               "the top 3 intents and the prediction time. Below the threshold the app says <i>Not sure: escalate to a human agent</i>."))
grid = Table([[shot("01_input.png", "Figure 2a. Input"), shot("02_result_routed.png", "Figure 2b. Result: routed")],
              [shot("03_result_escalated.png", "Figure 2c. Result: escalated to a human"),
               shot("04_invalid_input.png", "Figure 2d. Invalid input (empty text) handled with a message")]],
             colWidths=[8.7 * cm, 8.7 * cm])
grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
story.append(grid)

# 4 -------------------------------------------------------------- testing
story.append(P("4. Testing evidence", h1))
story.append(P(f"All tests were run on {E(lat['cpu'])} ({E(env['platform'])}), Python {E(env['python'])}, torch {E(env['torch'])}, "
               f"transformers {E(env['transformers'])}, device = {E(env['device'])}. "
               + ("The computer had <b>no internet connection</b> during the tests, so the application ran fully offline. "
                  if env.get("internet_reachable") is False else
                  "The computer was online, but the Hugging Face hub is switched off in the app (HF_HUB_OFFLINE=1), so it does not use the internet. ")
               + f"Raw output: <font name='DV-M'>docs/evidence.json</font> and <font name='DV-M'>docs/evidence.md</font>."))

story.append(P("4.1 Parity: notebook versus application", h2))
rows = [["Message", "Notebook: top intent (p)", "App: top intent (p)", "Max |&Delta;p|, all classes", "Same decision"]]
for r in ev["parity"]:
    rows.append([E(r["text"]), f"{E(r['notebook_top'])} ({r['notebook_prob']:.3f})", f"{E(r['app_top'])} ({r['app_prob']:.3f})",
                 f"{r['max_abs_diff']:.1e}", "yes" if r["notebook_decision"] == r["app_decision"] else "NO"])
story.append(table(rows, [5.6, 3.9, 3.9, 2.4, 1.6]))
worst = max(r["max_abs_diff"] for r in ev["parity"])
story.append(P(f"The same three messages give the same probabilities to three decimal places in the Colab notebook and in the application "
               f"(CPU). The largest difference over all {cfg['num_labels']} classes is {worst:.1e}.", ParagraphStyle("p", parent=body, spaceBefore=3)))

story.append(P("4.2 Unseen inputs (not from CLINC150)", h2))
rows = [["Message (not from CLINC150)", "Result", "Confidence", "Best guess"]]
for u in ev["unseen"]:
    result = "<b>escalate</b> to human" if u["escalate"] else f"{E(u['intent'])} ({E(str(u['domain']))})"
    rows.append([E(u["text"]), result, pct(u["confidence"]), E(u["best_guess"])])
story.append(table(rows, [6.3, 4.5, 2.4, 4.2]))
routed = sum(1 for u in ev["unseen"] if not u["escalate"])
story.append(P(f"{routed} of {len(ev['unseen'])} messages were routed and {len(ev['unseen']) - routed} were escalated at threshold "
               f"{cfg['threshold']:.2f}. The list is in <font name='DV-M'>docs/unseen_inputs.txt</font>.", ParagraphStyle("p2", parent=body, spaceBefore=3)))

story.append(P("4.3 Invalid input", h2))
rows = [["Input", "HTTP status", "What the user sees"]]
for v in ev["invalid"]:
    rows.append([E(v["case"]), str(v["status"]), E(v["message_shown"])])
story.append(table(rows, [5.2, 2.0, 10.2]))
crashed = any(v["crashed"] for v in ev["invalid"])
story.append(P("None of these inputs caused a server error: each returns a message in the page." if not crashed
               else "<b>At least one input caused a server error; see docs/evidence.json.</b>", ParagraphStyle("p3", parent=body, spaceBefore=3)))

story.append(P("4.4 Time for one prediction on this laptop's CPU", h2))
story.append(P(f"One prediction (tokenise, forward pass, apply T and threshold) takes a median of <b>{lat['median_ms']:.1f} ms</b> "
               f"(95th percentile {lat['p95_ms']:.1f} ms) over {lat['runs']} runs after 5 warm-up runs, with {lat['torch_threads']} CPU threads. "
               f"Through Flask, a full request takes a median of {lat['flask_end_to_end_median_ms']:.1f} ms. Loading the model once at start-up "
               f"takes {lat['model_load_seconds']:.1f} s."))

story.append(P("4.5 Automated tests", h2))
story.append(P(f"<font name='DV-M'>python -m pytest tests</font> result: <font name='DV-M'>{E(ev['pytest']['summary'])}</font>. The tests cover: exported "
               f"files present, label order matches config, a smoke prediction, invalid input (library and Flask routes), CPU and offline settings, "
               f"an oversized request, and the notebook-versus-app parity check."))

# 5 -------------------------------------------------------------- run
story.append(P("5. How to run it", h1))
story.append(Preformatted(
    f"git clone {args.repo_url}\n"
    "cd support-intent-routing\n"
    "python3 -m venv .venv && source .venv/bin/activate\n"
    "pip install -r requirements.txt\n"
    f"# download best_model.pth from {args.weights_url}  ->  model/best_model.pth\n"
    "python -m pytest tests\n"
    "python app.py            # open http://127.0.0.1:5000", code_style))
story.append(P("The full README (limitations, credits, results with their conditions) is in the repository. The weights file is over GitHub's 100 MB "
               "limit, so it is shared through the link above."))


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 7)
    canvas.setFillColor(colors.HexColor("#6a7383"))
    canvas.drawString(1.8 * cm, 1.05 * cm, f"CMP020L016 Milestone 3 - {args.name}")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.05 * cm, f"Page {doc.page}")
    canvas.restoreState()


out = DOCS / "Milestone3_Deployment_Document.pdf"
SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm, bottomMargin=1.7 * cm,
                  title="Milestone 3: Application and Testing", author=args.name).build(story, onFirstPage=footer, onLaterPages=footer)

from pypdf import PdfReader  # noqa: E402

pages = len(PdfReader(str(out)).pages)
print(f"Wrote {out}  ({pages} pages)")
if not 3 <= pages <= 5:
    print(f"WARNING: the brief asks for 3-5 pages; this has {pages}.")
    sys.exit(1)
