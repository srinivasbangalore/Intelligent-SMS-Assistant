"""Bearer-token authentication with fail-closed configuration handling."""
from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import participant_tokens

_bearer = HTTPBearer(auto_error=False)


def current_participant(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        tokens = participant_tokens()
    except RuntimeError:
        # Misconfiguration is an operational failure, not an authentication
        # failure. Never fall back to an insecure/default credential.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        ) from None

    supplied = credentials.credentials
    for participant_id, expected in tokens.items():
        if secrets.compare_digest(supplied, expected):
            return participant_id

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="A valid bearer token is required",
        headers={"WWW-Authenticate": "Bearer"},
    )
