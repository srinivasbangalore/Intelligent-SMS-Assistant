"""Persistent participant preferences; stores consent flags, never message content.

Rows are keyed by the authenticated participant ID, not by client-supplied identity.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict


class Preferences(TypedDict):
    assistance_enabled: bool
    ai_processing_consent: bool
    consent_version: str | None
    updated_at: str | None


def _database_path() -> str:
    return os.getenv("ASSISTANT_PREFERENCES_DB", "./data/participant_preferences.sqlite3")


def _connect() -> sqlite3.Connection:
    path = _database_path()
    if path != ":memory:":
        Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS participant_preferences (
            participant_id TEXT PRIMARY KEY,
            assistance_enabled INTEGER NOT NULL DEFAULT 0,
            ai_processing_consent INTEGER NOT NULL DEFAULT 0,
            consent_version TEXT,
            updated_at TEXT NOT NULL
        )
        """
    )
    return connection


def get_preferences(participant_id: str) -> Preferences:
    with closing(_connect()) as connection:
        row = connection.execute(
            """SELECT assistance_enabled, ai_processing_consent,
                      consent_version, updated_at
               FROM participant_preferences WHERE participant_id = ?""",
            (participant_id,),
        ).fetchone()
    if row is None:
        return {
            "assistance_enabled": False,
            "ai_processing_consent": False,
            "consent_version": None,
            "updated_at": None,
        }
    return {
        "assistance_enabled": bool(row[0]),
        "ai_processing_consent": bool(row[1]),
        "consent_version": row[2],
        "updated_at": row[3],
    }


def set_preferences(
    participant_id: str,
    assistance_enabled: bool,
    ai_processing_consent: bool,
    consent_version: str,
) -> Preferences:
    now = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO participant_preferences
                    (participant_id, assistance_enabled, ai_processing_consent,
                     consent_version, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(participant_id) DO UPDATE SET
                    assistance_enabled = excluded.assistance_enabled,
                    ai_processing_consent = excluded.ai_processing_consent,
                    consent_version = excluded.consent_version,
                    updated_at = excluded.updated_at
                """,
                (
                    participant_id,
                    int(assistance_enabled),
                    int(ai_processing_consent),
                    consent_version,
                    now,
                ),
            )
    return get_preferences(participant_id)
