"""The SAME text preprocessing as training. Every parameter is read from model/config.json.

Written with AI assistance (Claude, Anthropic); read, run and tested by the author.
"""
from pathlib import Path

from transformers import AutoTokenizer


class Preprocessor:
    def __init__(self, model_dir, config):
        p = config["preprocessing"]
        self.tokenizer = AutoTokenizer.from_pretrained(str(Path(model_dir) / config["tokenizer_dir"]))
        self.max_length = p["max_length"]
        self.lowercase = p["lowercase"]

    def clean(self, text):
        text = text.strip()
        return text.lower() if self.lowercase else text

    def __call__(self, texts):
        return self.tokenizer(
            [self.clean(t) for t in texts],
            padding="max_length", truncation=True,
            max_length=self.max_length, return_tensors="pt",
        )
