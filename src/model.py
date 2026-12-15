"""Rebuilds the trained architecture from the exported files only (offline, on CPU).

"""
import json
from pathlib import Path

import torch
from transformers import AutoConfig, AutoModelForSequenceClassification


def load_config(model_dir):
    """Returns (config.json as dict, classes.json as dict)."""
    model_dir = Path(model_dir)
    config = json.loads((model_dir / "config.json").read_text())
    labels = json.loads((model_dir / config["classes_file"]).read_text())
    return config, labels


def build_model(model_dir, config):
    """Architecture from hf_config/, weights from best_model.pth. CPU only, eval mode."""
    model_dir = Path(model_dir)
    hf_config = AutoConfig.from_pretrained(str(model_dir / config["hf_config_dir"]))
    model = AutoModelForSequenceClassification.from_config(hf_config)
    state = torch.load(model_dir / config["weights_file"], map_location="cpu")
    model.load_state_dict(state)
    model.to("cpu").eval()
    return model
