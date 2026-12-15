"""Smoke test, invalid-input tests, offline/CPU checks and the notebook-vs-app parity check.


"""
import json
import os

import numpy as np
import pytest

from src.inference import MODEL_DIR, IntentRouter, validate


@pytest.fixture(scope="module")
def router():
    return IntentRouter()


@pytest.fixture(scope="module")
def client():
    from app import app
    app.config["TESTING"] = True
    return app.test_client()


def test_exported_files_exist():
    for name in ["best_model.pth", "config.json", "classes.json", "parity_reference.json", "tokenizer", "hf_config"]:
        assert (MODEL_DIR / name).exists(), f"missing model/{name}"


def test_label_order_matches_config(router):
    assert len(router.classes) == router.config["num_labels"]


def test_smoke_prediction(router):
    out = router.predict("i need to transfer money to my savings account")
    assert 0.0 <= out["confidence"] <= 1.0
    assert len(out["top3"]) == 3
    assert out["escalate"] == (out["intent"] is None)


@pytest.mark.parametrize("bad", ["", "   ", "?!?!", "x " * 300, None, 123])
def test_invalid_input_raises_friendly_error(bad):
    with pytest.raises(ValueError):
        validate(bad)


def test_runs_on_cpu_and_offline(router):
    assert next(router.model.parameters()).device.type == "cpu"
    assert os.environ.get("HF_HUB_OFFLINE") == "1"


def test_home_page_loads(client):
    assert client.get("/").status_code == 200


def test_valid_post_shows_top3(client):
    r = client.post("/", data={"message": "can you block my card please"})
    assert r.status_code == 200 and b"Top 3 intents" in r.data


@pytest.mark.parametrize("payload", ["", "   ", "?!?!", "x " * 300])
def test_invalid_post_shows_message_not_crash(client, payload):
    r = client.post("/", data={"message": payload})
    assert r.status_code == 200 and b"Could not route that message" in r.data


def test_oversized_request_is_handled(client):
    r = client.post("/", data={"message": "a" * 40000})
    assert r.status_code == 413 and b"too large" in r.data


def test_parity_with_notebook(router):
    """The same inputs must give the same probabilities in the notebook and in the app."""
    reference = json.loads((MODEL_DIR / "parity_reference.json").read_text())
    assert len(reference) >= 3
    for ref in reference:
        app_probs = router.predict_proba([ref["text"]])[0]
        assert np.allclose(app_probs, ref["probs"], atol=1e-3), ref["text"]
        result = router.predict(ref["text"])
        decision = "escalate" if result["escalate"] else result["intent"]
        assert decision == ref["decision"], ref["text"]
