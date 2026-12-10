"""SQLite-backed, participant-isolated conversation ingestion and history."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def _path() -> str:
    return os.getenv("ASSISTANT_CONVERSATIONS_DB", "./data/conversations.sqlite3")


def _connect() -> sqlite3.Connection:
    path = _path()
    if path != ":memory:":
        Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("""CREATE TABLE IF NOT EXISTS conversation_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        participant_id TEXT NOT NULL,
        conversation_id TEXT NOT NULL,
        sender TEXT NOT NULL,
        message_text TEXT NOT NULL,
        received_at TEXT NOT NULL,
        source_message_id TEXT,
        dedupe_key TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE(participant_id, dedupe_key)
    )""")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_messages_conversation ON conversation_messages(participant_id, conversation_id, received_at, id)")
    return connection


def ingest_message(participant_id: str, conversation_id: str, sender: str, text: str,
                   received_at: datetime | None = None, source_message_id: str | None = None) -> dict:
    received = received_at or datetime.now(timezone.utc)
    if received.tzinfo is None:
        received = received.replace(tzinfo=timezone.utc)
    received_iso = received.astimezone(timezone.utc).isoformat()
    if source_message_id:
        identity = "source:" + conversation_id + ":" + source_message_id
    else:
        # Stable on retries when the Shortcut supplies the same event timestamp.
        identity = "event:" + "|".join((conversation_id, sender, text, received_iso))
    dedupe_key = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection:
        with connection:
            cursor = connection.execute("""INSERT OR IGNORE INTO conversation_messages
                (participant_id, conversation_id, sender, message_text, received_at,
                 source_message_id, dedupe_key, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (participant_id, conversation_id, sender, text, received_iso,
                 source_message_id, dedupe_key, now))
            inserted = cursor.rowcount == 1
            row = connection.execute("SELECT id, received_at FROM conversation_messages WHERE participant_id=? AND dedupe_key=?",
                                     (participant_id, dedupe_key)).fetchone()
    return {"duplicate": not inserted, "message_id": row["id"],
            "received_at": datetime.fromisoformat(row["received_at"])}


def recent_messages(participant_id: str, conversation_id: str, limit: int = 12) -> list[dict[str, str]]:
    with closing(_connect()) as connection:
        rows = connection.execute("""SELECT sender, message_text FROM conversation_messages
            WHERE participant_id=? AND conversation_id=? ORDER BY received_at DESC, id DESC LIMIT ?""",
            (participant_id, conversation_id, limit)).fetchall()
    return [{"sender": row["sender"], "text": row["message_text"]} for row in reversed(rows)]


def list_conversations(participant_id: str) -> list[dict]:
    with closing(_connect()) as connection:
        rows = connection.execute("""SELECT conversation_id, MAX(received_at) AS last_message_at,
            COUNT(*) AS message_count FROM conversation_messages WHERE participant_id=?
            GROUP BY conversation_id ORDER BY last_message_at DESC LIMIT 100""", (participant_id,)).fetchall()
        results = []
        for row in rows:
            last = connection.execute("""SELECT sender, message_text FROM conversation_messages
                WHERE participant_id=? AND conversation_id=? ORDER BY received_at DESC, id DESC LIMIT 1""",
                (participant_id, row["conversation_id"])).fetchone()
            results.append({"conversation_id": row["conversation_id"],
                "last_message_at": datetime.fromisoformat(row["last_message_at"]),
                "message_count": row["message_count"], "last_sender": last["sender"],
                "last_message_preview": last["message_text"][:240]})
    return results


def list_messages(participant_id: str, conversation_id: str, limit: int = 50) -> list[dict]:
    with closing(_connect()) as connection:
        rows = connection.execute("""SELECT id, sender, message_text, received_at FROM (
            SELECT id, sender, message_text, received_at FROM conversation_messages
            WHERE participant_id=? AND conversation_id=? ORDER BY received_at DESC, id DESC LIMIT ?
        ) ORDER BY received_at ASC, id ASC""", (participant_id, conversation_id, limit)).fetchall()
    return [{"message_id": row["id"], "sender": row["sender"], "text": row["message_text"],
             "received_at": datetime.fromisoformat(row["received_at"])} for row in rows]


def delete_conversation(participant_id: str, conversation_id: str) -> int:
    """Permanently delete one conversation belonging to this participant."""
    with closing(_connect()) as connection:
        with connection:
            cursor = connection.execute(
                "DELETE FROM conversation_messages WHERE participant_id=? AND conversation_id=?",
                (participant_id, conversation_id),
            )
            return cursor.rowcount


def delete_all_messages(participant_id: str) -> int:
    """Permanently delete all ingested message content for this participant."""
    with closing(_connect()) as connection:
        with connection:
            cursor = connection.execute(
                "DELETE FROM conversation_messages WHERE participant_id=?",
                (participant_id,),
            )
            return cursor.rowcount
