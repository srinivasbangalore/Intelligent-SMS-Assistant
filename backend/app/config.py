"""Environment-backed application settings."""
from __future__ import annotations

import json
import os
from functools import lru_cache


@lru_cache
def participant_tokens() -> dict[str, str]:
    """Return participant_id -> bearer token mapping from environment.

    Example:
      ASSISTANT_API_TOKENS='{"alice":"replace-with-a-long-random-token"}'

    Tokens are never returned by the API. Use a separate token for each
    participant and keep this value in a secrets manager in production.
    """
    raw = os.getenv("ASSISTANT_API_TOKENS", "{}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ASSISTANT_API_TOKENS must be valid JSON") from exc

    if not isinstance(value, dict) or any(
        not isinstance(k, str) or not isinstance(v, str) or not k or not v
        for k, v in value.items()
    ):
        raise RuntimeError(
            "ASSISTANT_API_TOKENS must be a JSON object of participant IDs to tokens"
        )
    return value
