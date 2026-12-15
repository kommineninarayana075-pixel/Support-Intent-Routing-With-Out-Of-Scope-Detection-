"""Loads the exported model once and turns a customer message into a routing decision.

Decision rule (identical to the notebook): probabilities = softmax(logits / temperature);
escalate to a human if the best in-scope probability is below the threshold, or if the model
itself predicts the explicit 'oos' class. Temperature and threshold come from model/config.json.


"""
import time
from pathlib import Path

import torch

from .model import build_model, load_config
from .preprocessing import Preprocessor

MODEL_DIR = Path(__file__).resolve().parent.parent / "model"
MAX_CHARS = 500


def validate(text):
    """Raises ValueError with a friendly message for input the model should not see."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Please type a message first.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"That message is too long ({len(text)} characters). Please keep it under {MAX_CHARS}.")
    if not any(ch.isalnum() for ch in text):
        raise ValueError("Please include some words or numbers in your message.")
    return text.strip()


class IntentRouter:
    def __init__(self, model_dir=MODEL_DIR):
        model_dir = Path(model_dir)
        self.config, labels = load_config(model_dir)
        self.classes = labels["classes"]
        self.intent_to_domain = labels["intent_to_domain"]
        if len(self.classes) != self.config["num_labels"]:
            raise ValueError("classes.json and config.json disagree on the number of labels; re-export from the notebook.")
        self.model = build_model(model_dir, self.config)
        self.preprocess = Preprocessor(model_dir, self.config)
        self.temperature = float(self.config["temperature"])
        self.threshold = float(self.config["threshold"])
        self.oos_label = self.config.get("oos_label")
        self.n_in = len([c for c in self.classes if c != self.oos_label])

    @torch.no_grad()
    def predict_proba(self, texts):
        """Calibrated class probabilities, one row per text (used by the parity test)."""
        enc = self.preprocess(texts)
        logits = self.model(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"]).logits
        return torch.softmax(logits.float() / self.temperature, dim=-1).numpy()

    def predict(self, text):
        text = validate(text)
        start = time.perf_counter()
        p = self.predict_proba([text])[0]
        best = int(p[: self.n_in].argmax())
        confidence = float(p[best])
        oos_predicted = len(p) > self.n_in and int(p.argmax()) == self.n_in
        escalate = confidence < self.threshold or oos_predicted
        top3 = [(self.classes[i], float(p[i])) for i in p.argsort()[::-1][:3]]
        return {
            "intent": None if escalate else self.classes[best],
            "domain": None if escalate else self.intent_to_domain.get(self.classes[best]),
            "best_guess": self.classes[best],
            "confidence": confidence,
            "threshold": self.threshold,
            "escalate": escalate,
            "top3": top3,
            "elapsed_ms": (time.perf_counter() - start) * 1000,
        }
