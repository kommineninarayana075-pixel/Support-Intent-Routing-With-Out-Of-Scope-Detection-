"""Flask routes only. All model code lives in src/.

Run with:  python app.py   then open http://127.0.0.1:5000
"""
import sys

from flask import Flask, render_template, request

from src.inference import IntentRouter

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024      # reject oversized requests early (16 KB)

try:
    router = IntentRouter()                       # model, tokenizer, temperature and threshold loaded once
except FileNotFoundError as exc:
    sys.exit(f"Model file not found: {exc}\nPut best_model.pth into the model/ folder (download link in the README).")


@app.route("/", methods=["GET", "POST"])
def index():
    message, result, error = "", None, None
    if request.method == "POST":
        message = request.form.get("message", "")
        try:
            result = router.predict(message)
        except ValueError as exc:                 # invalid input becomes a message, never a crash
            error = str(exc)
    return render_template("index.html", message=message, result=result, error=error)


@app.route("/health")
def health():
    return {"status": "ok", "labels": len(router.classes), "threshold": router.threshold,
            "temperature": router.temperature}


@app.errorhandler(413)
def too_large(_):
    return render_template("index.html", message="", result=None,
                           error="That request is too large. Please send a shorter message."), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
