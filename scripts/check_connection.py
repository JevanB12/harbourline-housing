"""Check the OpenRouter key and model before the build starts.

Run from the repo root:  python scripts/check_connection.py

It checks that:
1. the key works and has a credit limit set
2. the model in config.py answers a test message
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from config import MODEL_ID, OPENROUTER_BASE_URL
from llm_client import chat

load_dotenv()


def check_key() -> bool:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("FAIL  OPENROUTER_API_KEY is not set. Copy .env.example to .env and add your key.")
        return False

    request = urllib.request.Request(
        f"{OPENROUTER_BASE_URL}/key",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            info = json.load(response).get("data", {})
    except urllib.error.HTTPError as error:
        print(f"FAIL  OpenRouter rejected the key (HTTP {error.code}).")
        return False
    except urllib.error.URLError as error:
        print(f"FAIL  Could not reach OpenRouter: {error.reason}")
        return False

    limit = info.get("limit")
    if limit is None:
        print("FAIL  The key works but has no credit limit. Set one on the key's page in OpenRouter.")
        return False

    print(f"OK    Key works. Credit limit: {limit}, remaining: {info.get('limit_remaining')}")
    return True


def check_model() -> bool:
    if not MODEL_ID:
        print("FAIL  MODEL_ID is empty. Add the approved model ID in config.py.")
        return False
    try:
        result = chat(
            [{"role": "user", "content": "Reply with the single word OK."}],
            max_tokens=10,
            usage_source="connection_check",
        )
    except Exception as error:
        print(f"FAIL  The model call failed: {error}")
        return False
    print(
        f"OK    {result.model} replied {result.text.strip()!r} in {result.latency_s}s "
        f"({result.prompt_tokens} + {result.completion_tokens} tokens, cost {result.cost})"
    )
    return True


if __name__ == "__main__":
    key_ok = check_key()
    model_ok = check_model()
    sys.exit(0 if key_ok and model_ok else 1)
