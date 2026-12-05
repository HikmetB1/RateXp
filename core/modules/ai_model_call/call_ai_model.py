"""Call the AI model for a JSON answer that a strict JSON schema holds to.

The model is the cheap Azure OpenAI deployment that config.yaml ``model`` names. Two
callers share the model: modules/labeling/label_ratings.py, which labels a rating and its
conversation, and modules/rating_extraction/extract_ratings.py, which takes the ratings
out of each reply to an SDK rating question; each has its own switch in config.yaml. The model is reached with core's
Managed Identity (or a developer's az login) - no key.
"""

from __future__ import annotations

import json
import urllib.request

from load_config import (
    MODEL_API_VERSION,
    MODEL_DEPLOYMENT,
    MODEL_ENDPOINT,
    MODEL_TIMEOUT_SECONDS,
)

# Built on first use, so core imports without azure-identity while the model is off.
_token_provider = None


def is_ai_model_on() -> bool:
    """True when the env var that config.yaml model.endpoint_env names is set."""
    return bool(MODEL_ENDPOINT)


def _bearer_token() -> str:
    global _token_provider
    if _token_provider is None:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        # The provider caches the token and refreshes it before it expires.
        _token_provider = get_bearer_token_provider(
            DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
        )
    return _token_provider()


def call_ai_model(instructions: str, text: str, answer_name: str, answer_schema: dict) -> dict:
    """The model's answer to `text`, as the dict `answer_schema` describes. One HTTP call
    of at most model.timeout_seconds; raises on any failure."""
    body = {
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": text},
        ],
        # A short structured answer needs no long thinking; minimal keeps it fast and cheap.
        "reasoning_effort": "minimal",
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": answer_name, "strict": True, "schema": answer_schema},
        },
    }
    request = urllib.request.Request(
        f"{MODEL_ENDPOINT.rstrip('/')}/openai/deployments/{MODEL_DEPLOYMENT}"
        f"/chat/completions?api-version={MODEL_API_VERSION}",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {_bearer_token()}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=MODEL_TIMEOUT_SECONDS) as response:
        completion = json.loads(response.read())
    return json.loads(completion["choices"][0]["message"]["content"])
