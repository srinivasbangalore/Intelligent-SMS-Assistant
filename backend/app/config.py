"""Environment-backed application settings with fail-closed token validation."""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache


_PARTICIPANT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


@lru_cache
def participant_tokens() -> dict[str, str]:
    """Return participant_id -> bearer token mapping from environment.

    Use unique, randomly generated tokens of at least 32 characters per
    participant. Keep this setting in a secrets manager in production.
    """
    raw = os.getenv("ASSISTANT_API_TOKENS", "{}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ASSISTANT_API_TOKENS must be valid JSON") from exc

    if not isinstance(value, dict) or not value:
        raise RuntimeError("ASSISTANT_API_TOKENS must contain at least one participant")

    tokens: list[str] = []
    for participant_id, token in value.items():
        if not isinstance(participant_id, str) or not _PARTICIPANT_ID.fullmatch(participant_id):
            raise RuntimeError("Participant IDs must be 1-64 safe identifier characters")
        if not isinstance(token, str) or len(token) < 32:
            raise RuntimeError("Each participant token must be at least 32 characters")
        tokens.append(token)

    if len(set(tokens)) != len(tokens):
        raise RuntimeError("Each participant must have a unique bearer token")

    return dict(value)



def shortcut_tokens() -> dict[str, str]:
    """Return separately scoped credentials allowed only for Shortcut ingestion."""
    raw = os.getenv("ASSISTANT_SHORTCUT_TOKENS", "{}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ASSISTANT_SHORTCUT_TOKENS must be valid JSON") from exc
    if not isinstance(value, dict) or not value:
        raise RuntimeError("ASSISTANT_SHORTCUT_TOKENS must contain at least one participant")
    participants = participant_tokens()
    tokens: list[str] = []
    for participant_id, token in value.items():
        if participant_id not in participants:
            raise RuntimeError("Shortcut tokens must belong to configured participants")
        if not isinstance(token, str) or len(token) < 32:
            raise RuntimeError("Each Shortcut token must be at least 32 characters")
        if token in participants.values():
            raise RuntimeError("Shortcut tokens must differ from full app bearer tokens")
        tokens.append(token)
    if len(set(tokens)) != len(tokens):
        raise RuntimeError("Each participant must have a unique Shortcut token")
    return dict(value)
