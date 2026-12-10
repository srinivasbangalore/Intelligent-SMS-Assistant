"""Automatic Shortcut ingestion and conversation history contract tests."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import participant_tokens

ALICE = "alice-token-" + "a" * 40
BOB = "bob-token-" + "b" * 40
ALICE_SHORTCUT = "alice-shortcut-" + "s" * 40
BOB_SHORTCUT = "bob-shortcut-" + "t" * 40


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("ASSISTANT_API_TOKENS", json.dumps({"alice": ALICE, "bob": BOB}))
    monkeypatch.setenv("ASSISTANT_SHORTCUT_TOKENS", json.dumps({
        "alice": ALICE_SHORTCUT, "bob": BOB_SHORTCUT,
    }))
    monkeypatch.setenv("ASSISTANT_PREFERENCES_DB", str(tmp_path / "preferences.sqlite3"))
    monkeypatch.setenv("ASSISTANT_CONVERSATIONS_DB", str(tmp_path / "conversations.sqlite3"))
    monkeypatch.setenv("AI_PROVIDER", "rules")
    participant_tokens.cache_clear()
    yield TestClient(app)
    participant_tokens.cache_clear()


def enable(client, token):
    return client.put("/v1/preferences", headers=auth(token), json={
        "assistance_enabled": True, "ai_processing_consent": False,
        "consent_version": "privacy-v1",
    })


def event(text="Can we meet tomorrow at 3pm?", received="2026-12-10T12:00:00Z", **extra):
    return {
        "conversation_id": "contact:alice-friend",
        "sender": "Alex",
        "text": text,
        "received_at": received,
        **extra,
    }


def test_ingestion_requires_dedicated_shortcut_token_and_opt_in(api):
    payload = event()
    assert api.post("/v1/ingest/messages", headers=auth(ALICE), json=payload).status_code == 401
    assert api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload).status_code == 403
    enable(api, ALICE)
    response = api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload)
    assert response.status_code == 200
    assert response.json()["accepted"] is True
    assert response.json()["scheduling_intent"] is True
    assert response.json()["detected_date_or_time"] is True


def test_ingestion_is_idempotent_for_same_source_message_id(api):
    enable(api, ALICE)
    payload = event(source_message_id="event-123")
    first = api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload)
    second = api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True
    assert first.json()["message_id"] == second.json()["message_id"]


def test_conversation_history_is_persistent_and_participant_isolated(api):
    enable(api, ALICE)
    enable(api, BOB)
    one = event(text="Are we still on for lunch?", received="2026-12-10T12:00:00Z")
    two = event(text="Yes, see you then.", received="2026-12-10T12:01:00Z", sender="Me")
    assert api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=one).status_code == 200
    assert api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=two).status_code == 200
    alice = api.get("/v1/conversations", headers=auth(ALICE)).json()["conversations"]
    bob = api.get("/v1/conversations", headers=auth(BOB)).json()["conversations"]
    assert len(alice) == 1 and alice[0]["message_count"] == 2
    assert bob == []
    history = api.get("/v1/conversations/contact:alice-friend/messages", headers=auth(ALICE))
    assert history.status_code == 200
    assert [m["text"] for m in history.json()["messages"]] == [
        "Are we still on for lunch?", "Yes, see you then.",
    ]


def test_ingestion_rejects_untrusted_extra_fields_and_oversized_text(api):
    enable(api, ALICE)
    payload = event()
    payload["participant_id"] = "bob"
    assert api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload).status_code == 422
    payload = event(text="x" * 5001)
    assert api.post("/v1/ingest/messages", headers=auth(ALICE_SHORTCUT), json=payload).status_code == 422


def test_shortcut_token_cannot_read_conversations_or_change_preferences(api):
    enable(api, ALICE)
    assert api.get("/v1/conversations", headers=auth(ALICE_SHORTCUT)).status_code == 401
    assert api.put("/v1/preferences", headers=auth(ALICE_SHORTCUT), json={
        "assistance_enabled": False, "ai_processing_consent": False,
        "consent_version": "privacy-v1",
    }).status_code == 401
