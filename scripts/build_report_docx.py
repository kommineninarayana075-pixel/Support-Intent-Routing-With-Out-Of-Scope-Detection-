#!/usr/bin/env python
"""Builds the editable Word version of the Milestone 3 document: docs/Milestone3_Deployment_Document.docx.

It uses the same real files as the PDF builder: model/config.json, docs/evidence.json, docs/design_diagram.png and
docs/screenshots/*.png. Open the .docx in Word, check the wording, add or fix links, then File > Export as PDF
(Moodle wants a PDF of 3-5 pages).

  python scripts/build_report_docx.py --name "Your Name" --student-id "12345678" \
      --repo-url "https://github.com/you/support-intent-routing" --weights-url "https://drive.google.com/..."

Written with AI assistance (Claude, Anthropic); read, run and tested by the author.
"""
import argparse
import datetime
import io
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image as PILImage
from PIL import ImageChops

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"

ap = argparse.ArgumentParser()
ap.add_argument("--name", default="Student name")
ap.add_argument("--student-id", default="")
ap.add_argument("--repo-url", default="")
ap.add_argument("--weights-url", default="")
args = ap.parse_args()

cfg = json.loads((ROOT / "model" / "config.json").read_text())
ev = json.loads((DOCS / "evidence.json").read_text())
env, lat = ev["environment"], ev["latency"]

ACCENT = RGBColor(0x2F, 0x5B, 0xD3)
INK = RGBColor(0x1D, 0x23, 0x30)
FONT, MONO = "Calibri", "Consolas"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)                      # A4
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin, sec.bottom_margin = Cm(1.9), Cm(1.9)
CONTENT_W = 17.0                                                          # cm


# ------------------------------------------------------------------ styles
def set_font(style, name=FONT, size=None, bold=None, italic=None, color=None):
    style.font.name = name
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if fonts.get(qn(attr)) is not None:
            del fonts.attrib[qn(attr)]
    if size is not None:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if italic is not None:
        style.font.italic = italic
    if color is not None:
        style.font.color.rgb = color


styles = doc.styles
set_font(styles["Normal"], size=11, color=INK)
styles["Normal"].paragraph_format.space_after = Pt(5)
styles["Normal"].paragraph_format.line_spacing = 1.08
set_font(styles["Title"], size=22, bold=True, color=INK)
styles["Title"].paragraph_format.space_after = Pt(2)
set_font(styles["Heading 1"], size=14.5, bold=True, color=ACCENT)
styles["Heading 1"].paragraph_format.space_before = Pt(12)
styles["Heading 1"].paragraph_format.space_after = Pt(4)
styles["Heading 1"].paragraph_format.keep_with_next = True
set_font(styles["Heading 2"], size=12, bold=True, color=INK)
styles["Heading 2"].paragraph_format.space_before = Pt(8)
styles["Heading 2"].paragraph_format.space_after = Pt(3)
styles["Heading 2"].paragraph_format.keep_with_next = True
set_font(styles["List Bullet"], size=11, color=INK)
styles["List Bullet"].paragraph_format.space_after = Pt(2)
set_font(styles["Caption"], size=9, italic=True, bold=False, color=RGBColor(0x4A, 0x53, 0x65))
styles["Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
styles["Caption"].paragraph_format.space_after = Pt(6)

from docx.enum.style import WD_STYLE_TYPE  # noqa: E402

code_style = styles.add_style("CodeBlock", WD_STYLE_TYPE.PARAGRAPH)
code_style.base_style = styles["Normal"]
set_font(code_style, name=MONO, size=8.5)
code_style.paragraph_format.space_after = Pt(0)
code_style.paragraph_format.line_spacing = 1.0
code_style.paragraph_format.left_indent = Cm(0.15)


def shade(element_pr, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element_pr.append(shd)


# ------------------------------------------------------------------ helpers
def add_rich(par, text, size=None, color=None):
    """Adds text to a paragraph. **bold** and `code` are supported."""
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not part:
            continue
        if part.startswith("**"):
            run = par.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name = MONO
            run._element.rPr.rFonts.set(qn("w:hAnsi"), MONO)
            run.font.size = Pt((size or 11) - 1.5)
        else:
            run = par.add_run(part)
        if size and not part.startswith("`"):
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
    return par


def para(text="", style=None, **kw):
    p = doc.add_paragraph(style=style)
    add_rich(p, text)
    for key, value in kw.items():
        setattr(p.paragraph_format, key, value)
    return p


def add_link(par, url, label=None):
    r_id = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    colour = OxmlElement("w:color")
    colour.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(colour)
    rpr.append(underline)
    run.append(rpr)
    text = OxmlElement("w:t")
    text.text = label or url
    run.append(text)
    link.append(run)
    par._p.append(link)


def link_line(label, url, placeholder):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(1)
    p.add_run(label + " ").bold = True
    if url:
        add_link(p, url)
    else:
        run = p.add_run(placeholder)
        run.font.highlight_color = 7          # yellow: still to fill in
    return p


def code_block(lines):
    first = True
    for line in lines:
        p = doc.add_paragraph(style="CodeBlock")
        p.add_run(line)
        shade(p._p.get_or_add_pPr(), "F3F5F8")
        if first:
            p.paragraph_format.space_before = Pt(3)
            first = False
    p.paragraph_format.space_after = Pt(6)


def set_cell(cell, text, width_cm, bold=False, fill=None, size=9.5):
    cell.width = Cm(width_cm)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    add_rich(p, text, size=size)
    if bold:
        for run in p.runs:
            run.bold = True
    tcpr = cell._tc.get_or_add_tcPr()
    if fill:
        shade(tcpr, fill)
    margins = OxmlElement("w:tcMar")
    for side in ("top", "bottom"):
        m = OxmlElement(f"w:{side}")
        m.set(qn("w:w"), "30")
        m.set(qn("w:type"), "dxa")
        margins.append(m)
    tcpr.append(margins)


def table(rows, widths):
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            set_cell(t.cell(i, j), str(text), widths[j], bold=(i == 0), fill="E9EEF8" if i == 0 else None)
    trpr = t.rows[0]._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    trpr.append(header)
    for row in t.rows:                                    # do not split a row across two pages
        cant = OxmlElement("w:cantSplit")
        cant.set(qn("w:val"), "true")
        row._tr.get_or_add_trPr().append(cant)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 0.5
    return t


def trimmed_png(path, keep=36):
    """Opens a screenshot and trims the empty bottom area, so figures do not waste space."""
    img = PILImage.open(path).convert("RGB")
    bg = PILImage.new("RGB", img.size, img.getpixel((img.width // 2, img.height - 2)))
    box = ImageChops.difference(img, bg).getbbox()
    if box:
        img = img.crop((0, 0, img.width, min(img.height, box[3] + keep)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf


def picture_in(par, path, width_cm, trim=False):
    path = Path(path)
    if not path.exists():
        run = par.add_run(f"[missing image: {path.name}]")
        run.font.highlight_color = 7
        return
    par.add_run().add_picture(trimmed_png(path) if trim else str(path), width=Cm(width_cm))


def caption(text, par=None):
    p = par or doc.add_paragraph()
    p.style = "Caption"
    p.text = ""
    add_rich(p, text, size=9)
    return p


def pct(x):
    return f"{x * 100:.0f}%"


# ------------------------------------------------------------------ title block
doc.core_properties.title = "Milestone 3: Application and Testing"
doc.core_properties.author = args.name
doc.add_paragraph("Milestone 3: Application and Testing", style="Title")
sub = doc.add_paragraph()
sub.paragraph_format.space_after = Pt(1)
sub.add_run("Support-intent routing with out-of-scope detection (CLINC150, DistilBERT)").font.size = Pt(12.5)
sub2 = doc.add_paragraph()
sub2.paragraph_format.space_after = Pt(4)
ident = f" ({args.student_id})" if args.student_id else ""
sub2.add_run(f"CMP020L016 Deep Learning Applications, University of Roehampton · {args.name}{ident} · "
             f"{datetime.date.today():%d %B %Y}").font.size = Pt(10.5)
link_line("GitHub repository:", args.repo_url, "[paste the GitHub repository link]")
link_line("Model weights (Google Drive):", args.weights_url, "[paste the Google Drive link to best_model.pth]")

# ------------------------------------------------------------------ 1 export
sel, pp, mdir = cfg["selected_config"], cfg["preprocessing"], ROOT / "model"


def size_of(rel):
    p = mdir / rel
    if p.is_file():
        n = p.stat().st_size
        return f"{n / 1e6:.1f} MB" if n > 1e6 else f"{n / 1e3:.0f} KB"
    if p.is_dir():
        return f"{sum(f.stat().st_size for f in p.rglob('*') if f.is_file()) / 1e3:.0f} KB"
    return "missing"


doc.add_heading("1. The export: what leaves Colab", level=1)
para("Training happens in Google Colab. The application loads only the exported files below, so it needs neither the notebook nor the "
     "internet. A `.pth` file holds only numbers. The tokenizer, label order, temperature and threshold must travel with it, or the app "
     "would give confident but wrong answers.")
table([
    ["File (in `model/`)", "What it holds", "Why the app needs it"],
    [f"`best_model.pth` ({size_of('best_model.pth')})", f"state_dict of the selected model: {cfg['base_model']}, configuration {sel['name']}, seed {sel['seed']}",
     "The trained weights"],
    [f"`hf_config/` ({size_of('hf_config')})", "Architecture definition", "Rebuilds the network offline, with no download"],
    [f"`tokenizer/` ({size_of('tokenizer')})", "The exact tokenizer files used in training", "Identical text-to-token conversion"],
    [f"`classes.json` ({size_of('classes.json')})", f"The {cfg['num_labels']} labels in the model's own output order, plus an intent-to-domain map",
     "Turns an output index into a label; the label order can never be shuffled"],
    [f"`config.json` ({size_of('config.json')})", "max_length, lower-casing, temperature T, threshold, decision rule, validation metrics, library versions",
     "Every decision parameter in one file; nothing is retyped by hand"],
    [f"`parity_reference.json` ({size_of('parity_reference.json')})", "Notebook probabilities for 3 fixed messages", "Used by the parity test (Section 4.1)"],
], [4.4, 7.1, 5.5])
para(f"**Exported values.** max_length = {pp['max_length']}, lower-casing = {pp['lowercase']}, temperature T = {cfg['temperature']:.3f}, "
     f"threshold = {cfg['threshold']:.2f}, labels = {cfg['num_labels']}, out-of-scope handling = {cfg['oos_handling']}. T and the threshold were chosen "
     "on the validation set; the threshold minimises an expected cost in which a wrong confident route costs three times an unnecessary "
     "escalation. Decision rule: escalate if the best in-scope probability after softmax(logits / T) is below the threshold.")
para("Code that writes the files (excerpt of Section 9 of the training notebook, `notebook/training.ipynb`):", space_after=Pt(0))
code_block([
    'torch.save(final_model.state_dict(), "model/best_model.pth")',
    'final_model.config.save_pretrained("model/hf_config")',
    'tokenizer.save_pretrained("model/tokenizer")',
    'json.dump({"classes": out_classes, "intent_to_domain": intent2domain}, open("model/classes.json", "w"))',
    'json.dump(config, open("model/config.json", "w"))   # max_length, T, threshold, metrics, versions',
    'json.dump(parity, open("model/parity_reference.json", "w"))',
])

# ------------------------------------------------------------------ 2 design
doc.add_heading("2. The design", level=1)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(0)
picture_in(p, DOCS / "design_diagram.png", 15.5)
caption("Figure 1. Browser, Flask route, inference module and model. A request goes down and the result comes back up. "
        "The exported files are read once, at start-up.")
for text in [
    "**Browser:** an HTML form and a result page (`templates/index.html`, `static/style.css`).",
    "**app.py:** Flask routes only. It passes the message to the router and turns invalid input into a message. It contains no model code.",
    "**src/inference.py:** `IntentRouter` loads everything once, validates the text, runs the model and applies T and the threshold. "
    "`preprocessing.py` builds tokens from `config.json`; `model.py` rebuilds the network from `hf_config/` and `best_model.pth`.",
    "**Offline and CPU:** the Hugging Face hub is switched off (`HF_HUB_OFFLINE=1`) and weights load with `map_location='cpu'`, "
    "so the app needs no internet and no GPU.",
]:
    para(text, style="List Bullet")

# ------------------------------------------------------------------ 3 interface
doc.add_heading("3. The interface", level=1)
para("Every page states what the system is for: it routes one customer-support message to one of 150 intents, or recommends a human agent "
     "when it is not confident; it is a prototype, not for real customer decisions; messages stay on the computer and are not stored. "
     "A result shows the predicted intent and domain, the confidence against the threshold (the black mark on the bar), the top 3 intents and "
     "the prediction time. Below the threshold the app says \"Not sure: escalate to a human agent\".")
figs = [("01_input.png", "Figure 2a. Input"), ("02_result_routed.png", "Figure 2b. Result: routed to an intent"),
        ("03_result_escalated.png", "Figure 2c. Result: escalated to a human agent"),
        ("04_invalid_input.png", "Figure 2d. Invalid input (empty text) handled with a message")]
grid = doc.add_table(rows=4, cols=2)
grid.alignment = WD_TABLE_ALIGNMENT.CENTER
grid.autofit = False
for k, (fname, label) in enumerate(figs):
    r, c = (k // 2) * 2, k % 2
    img_cell, cap_cell = grid.cell(r, c), grid.cell(r + 1, c)
    img_cell.width = cap_cell.width = Cm(8.5)
    ip = img_cell.paragraphs[0]
    ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ip.paragraph_format.space_after = Pt(0)
    picture_in(ip, SHOTS / fname, 8.2, trim=True)
    caption(label, cap_cell.paragraphs[0])
for r in (1, 3):                                       # keep each picture with its caption
    for c in (0, 1):
        pass
for r in (0, 2):
    for c in (0, 1):
        grid.cell(r, c).paragraphs[0].paragraph_format.keep_with_next = True
for row in grid.rows:
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

# ------------------------------------------------------------------ 4 testing
doc.add_heading("4. Testing evidence", level=1)
offline = ("The computer had **no internet connection** during the tests, so the application ran fully offline. "
           if env.get("internet_reachable") is False else
           "The computer was online, but the Hugging Face hub is switched off in the app (HF_HUB_OFFLINE=1), so it does not use the internet. ")
para(f"All tests were run on {lat['cpu']} ({env['platform']}), Python {env['python']}, torch {env['torch']}, transformers {env['transformers']}, "
     f"device = {env['device']}. " + offline + "Raw output: `docs/evidence.json` and `docs/evidence.md`.")

doc.add_heading("4.1 Parity: notebook versus application", level=2)
rows = [["Message", "Notebook: top intent (p)", "App: top intent (p)", "Max |Δp|, all classes", "Same decision"]]
for r in ev["parity"]:
    rows.append([r["text"], f"{r['notebook_top']} ({r['notebook_prob']:.3f})", f"{r['app_top']} ({r['app_prob']:.3f})",
                 f"{r['max_abs_diff']:.1e}", "yes" if r["notebook_decision"] == r["app_decision"] else "NO"])
table(rows, [5.2, 3.9, 3.9, 2.4, 1.6])
worst = max(r["max_abs_diff"] for r in ev["parity"])
para(f"The same three messages give the same probabilities to three decimal places in the Colab notebook and in the application (CPU). "
     f"The largest difference over all {cfg['num_labels']} classes is {worst:.1e}.")

doc.add_heading("4.2 Unseen inputs (not from CLINC150)", level=2)
rows = [["Message (not from CLINC150)", "Result", "Confidence", "Best guess"]]
for u in ev["unseen"]:
    result = "**escalate** to human" if u["escalate"] else f"{u['intent']} ({u['domain']})"
    rows.append([u["text"], result, pct(u["confidence"]), u["best_guess"]])
table(rows, [6.4, 4.4, 2.3, 3.9])
n = len(ev["unseen"])
routed = sum(1 for u in ev["unseen"] if not u["escalate"])
esc = [u for u in ev["unseen"] if u["escalate"]]
note = f"{routed} of {n} messages were routed and {n - routed} were escalated at threshold {cfg['threshold']:.2f}. "
if esc:
    note += f"The highest confidence among the escalated messages was {pct(max(u['confidence'] for u in esc))}. "
note += "The messages are listed in `docs/unseen_inputs.txt`."
para(note)

doc.add_heading("4.3 Invalid input", level=2)
rows = [["Input", "HTTP status", "What the user sees"]]
for v in ev["invalid"]:
    rows.append([v["case"], str(v["status"]), v["message_shown"]])
table(rows, [5.2, 2.2, 9.6])
crashed = any(v["crashed"] for v in ev["invalid"])
para("None of these inputs caused a server error: each returns a message in the page." if not crashed
     else "**At least one input caused a server error; see docs/evidence.json.**")

doc.add_heading("4.4 Time for one prediction on this laptop's CPU", level=2)
para(f"One prediction (tokenise, forward pass, apply T and threshold) takes a median of **{lat['median_ms']:.1f} ms** "
     f"(95th percentile {lat['p95_ms']:.1f} ms) over {lat['runs']} runs after 5 warm-up runs, with {lat['torch_threads']} CPU threads. "
     f"Through Flask, a full request takes a median of {lat['flask_end_to_end_median_ms']:.1f} ms. Loading the model once at start-up "
     f"takes {lat['model_load_seconds']:.1f} s.")

doc.add_heading("4.5 Automated tests", level=2)
para(f"`python -m pytest tests` result: `{ev['pytest']['summary']}`. The tests cover: exported files present, label order matches config, "
     "a smoke prediction, invalid input (library and Flask routes), CPU and offline settings, an oversized request, and the "
     "notebook-versus-app parity check.")

# ------------------------------------------------------------------ 5 run
doc.add_heading("5. How to run it", level=1)
repo = args.repo_url or "<GitHub repository URL>"
code_block([
    f"git clone {repo}",
    "cd support-intent-routing",
    "python3 -m venv .venv && source .venv/bin/activate",
    "pip install -r requirements.txt",
    f"# download best_model.pth from {args.weights_url or '<Google Drive link>'}  ->  model/best_model.pth",
    "python -m pytest tests",
    "python app.py            # open http://127.0.0.1:5000",
])
para("The full README (limitations, credits, results with their conditions) is in the repository. The weights file is over GitHub's 100 MB "
     "limit, so it is shared through the Google Drive link above.")

# ------------------------------------------------------------------ footer with page number
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = fp.add_run(f"CMP020L016 Milestone 3 · {args.name} · Page ")
run.font.size = Pt(9)
fld = OxmlElement("w:fldSimple")
fld.set(qn("w:instr"), "PAGE")
r = OxmlElement("w:r")
rpr = OxmlElement("w:rPr")
sz = OxmlElement("w:sz")
sz.set(qn("w:val"), "18")
rpr.append(sz)
r.append(rpr)
t = OxmlElement("w:t")
t.text = "1"
r.append(t)
fld.append(r)
fp._p.append(fld)

out = DOCS / "Milestone3_Deployment_Document.docx"
doc.save(out)
print(f"Wrote {out}")
print("Open it in Word, check the wording and the links, then File > Export as PDF. The brief asks for 3-5 pages.")
missing = [f for f, _ in figs if not (SHOTS / f).exists()] + ([] if (DOCS / "design_diagram.png").exists() else ["design_diagram.png"])
if missing:
    print("WARNING: missing images:", ", ".join(missing))
    sys.exit(1)
