"""Support-intent router: the inference code shared by the Flask app, the tests and the scripts.

Written with AI assistance (Claude, Anthropic); read, run and tested by the author.
"""
import os

# The application must work without internet, so never contact the Hugging Face Hub at run time.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
