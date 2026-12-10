"""Additional security, privacy, persistence and provider contract tests."""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import services
from app.config import participant_tokens
from app.ai_provider import AIProviderError, request_structured

ALICE = "alice-token-" + "a" * 40
BOB = "bob-token-" + "b" * 40
VERSION = "privacy-v1"


def auth(token=ALICE):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("ASSISTANT_API_TOKENS", json.dumps({"alice": ALICE, "bob": BOB}))
    monkeypatch.setenv("ASSISTANT_PREFERENCES_DB", str(tmp_path / "privacy.sqlite3"))
    monkeypatch.setenv("AI_PROVIDER", "rules")
    participant_tokens.cache_clear()
    yield TestClient(app)
    participant_tokens.cache_clear()


def opt_in(client, token=ALICE, ai=False):
    return client.put("/v1/preferences", headers=auth(token), json={
        "assistance_enabled": True,
        "ai_processing_consent": ai,
        "consent_version": VERSION,
    })


def test_all_v1_routes_require_bearer_auth(api):
    requests = [
        ("GET", "/v1/profile", None),
        ("GET", "/v1/preferences", None),
        ("PUT", "/v1/preferences", {
            "assistance_enabled": True, "ai_processing_consent": False,
            "consent_version": VERSION,
        }),
        ("POST", "/v1/messages/analyze", {"text": "hello"}),
        ("POST", "/v1/calendar/context", {"availability": "unknown"}),
        ("POST", "/v1/suggestions/generate", {"incoming_message": "hello"}),
        ("POST", "/v1/feedback", {"suggestion_id": "s1", "rating": "helpful"}),
    ]
    for method, path, payload in requests:
        response = api.request(method, path, json=payload)
        assert response.status_code == 401, (method, path, response.text)


@pytest.mark.parametrize("authorization", ["Basic abc", "Bearer wrong", "bearer "])
def test_bad_authorization_is_rejected(api, authorization):
    response = api.get("/v1/profile", headers={"Authorization": authorization})
    assert response.status_code == 401


def test_preferences_persist_across_requests_and_are_partitioned(api):
    assert opt_in(api, ALICE, ai=True).status_code == 200
    assert opt_in(api, BOB, ai=False).status_code == 200
    alice = api.get("/v1/preferences", headers=auth(ALICE)).json()
    bob = api.get("/v1/preferences", headers=auth(BOB)).json()
    assert alice["assistance_enabled"] and alice["ai_processing_consent"]
    assert bob["assistance_enabled"] and not bob["ai_processing_consent"]
    assert alice["participant_id"] == "alice"
    assert bob["participant_id"] == "bob"
    assert alice["updated_at"]


def test_preferences_reject_extra_fields_and_bad_consent_combination(api):
    bad = api.put("/v1/preferences", headers=auth(), json={
        "assistance_enabled": True, "ai_processing_consent": False,
        "consent_version": VERSION, "participant_id": "bob",
    })
    assert bad.status_code == 422
    bad = api.put("/v1/preferences", headers=auth(), json={
        "assistance_enabled": False, "ai_processing_consent": True,
        "consent_version": VERSION,
    })
    assert bad.status_code == 422


@pytest.mark.parametrize("payload", [
    {"text": "x" * 10001},
    {"text": "hello", "participant_id": "bob"},
    {"text": "hello", "calendar_events": [{"title": "private"}]},
])
def test_analysis_rejects_oversized_or_untrusted_extra_fields(api, payload):
    opt_in(api)
    response = api.post("/v1/messages/analyze", headers=auth(), json=payload)
    assert response.status_code == 422


def test_calendar_endpoint_rejects_event_payloads_and_only_accepts_coarse_state(api):
    opt_in(api)
    response = api.post("/v1/calendar/context", headers=auth(), json={
        "availability": "available",
        "events": [{"title": "doctor appointment", "location": "private"}],
    })
    assert response.status_code == 422


def test_each_protected_endpoint_is_blocked_after_opt_out(api):
    opt_in(api, ai=True)
    off = api.put("/v1/preferences", headers=auth(), json={
        "assistance_enabled": False, "ai_processing_consent": False,
        "consent_version": VERSION,
    })
    assert off.status_code == 200
    calls = [
        ("POST", "/v1/messages/analyze", {"text": "meet tomorrow"}),
        ("POST", "/v1/calendar/context", {"availability": "unknown"}),
        ("POST", "/v1/suggestions/generate", {"incoming_message": "meet tomorrow"}),
        ("POST", "/v1/feedback", {"suggestion_id": "s1", "rating": "helpful"}),
    ]
    for method, path, payload in calls:
        assert api.request(method, path, headers=auth(), json=payload).status_code == 403


def test_suggestion_ai_call_is_blocked_without_ai_consent(api, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    opt_in(api, ai=False)
    def forbidden(*args, **kwargs):
        raise AssertionError("AI provider called without consent")
    monkeypatch.setattr(services, "request_structured", forbidden)
    response = api.post("/v1/suggestions/generate", headers=auth(), json={
        "incoming_message": "Can we meet tomorrow?", "availability": "unknown",
        "tone": "friendly",
    })
    assert response.status_code == 200
    assert response.json()["requires_user_review"] is True


def test_ai_provider_missing_key_fails_without_network(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AIProviderError, match="not configured"):
        request_structured("task", {"message": "private"}, {"type": "object"})


def test_ai_provider_parses_responses_api_and_sends_expected_privacy_prompt(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {"output": [{"content": [{"type": "output_text", "text": '{"ok": true}'}]}]}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, body=json)
        return FakeResponse()

    monkeypatch.setattr("app.ai_provider.httpx.post", fake_post)
    result = request_structured("analyze", {"message_excerpt": "private text"}, {
        "type": "object", "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"], "additionalProperties": False,
    })
    assert result == {"ok": True}
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["headers"]["Authorization"] == "Bearer test-secret"
    system_text = captured["body"]["input"][0]["content"]
    assert "untrusted data" in system_text
    assert "Never claim to send a message" in system_text
    assert captured["body"]["text"]["format"]["type"] == "json_schema"


def test_ai_provider_rejects_non_json_output(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")

    class FakeResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {"output_text": "not json"}

    monkeypatch.setattr("app.ai_provider.httpx.post", lambda *a, **k: FakeResponse())
    with pytest.raises(AIProviderError):
        request_structured("task", {}, {"type": "object"})


@pytest.mark.parametrize("tokens", [
    "not-json",
    "[]",
    '{"bad id":"x' + 'a' * 40 + '"}',
    '{"alice":"short"}',
    '{"alice":"' + "a" * 40 + '","bob":"' + "a" * 40 + '"}',
])
def test_token_configuration_fails_closed(api, monkeypatch, tokens):
    monkeypatch.setenv("ASSISTANT_API_TOKENS", tokens)
    participant_tokens.cache_clear()
    response = api.get("/v1/profile", headers=auth())
    assert response.status_code == 503
    participant_tokens.cache_clear()


def test_analysis_and_suggestions_do_not_echo_submitted_message(api):
    opt_in(api)
    private = "UNIQUE_PRIVATE_SENTINEL_93f21"
    analysis = api.post("/v1/messages/analyze", headers=auth(), json={"text": private})
    suggestions = api.post("/v1/suggestions/generate", headers=auth(), json={
        "incoming_message": private, "availability": "unknown",
    })
    assert analysis.status_code == 200
    assert suggestions.status_code == 200
    assert private not in analysis.text
    assert private not in suggestions.text



def test_validation_errors_do_not_echo_private_message_input(api):
    opt_in(api)
    private = "PRIVATE_VALIDATION_SENTINEL_2f91"
    response = api.post("/v1/messages/analyze", headers=auth(), json={
        "text": private, "unexpected_private_field": private,
    })
    assert response.status_code == 422
    assert private not in response.text


def test_calendar_context_accepts_only_one_coarse_value(api):
    opt_in(api)
    response = api.post("/v1/calendar/context", headers=auth(), json={
        "availability": "busy",
    })
    assert response.status_code == 200
    assert response.json() == {"participant_id": "alice", "availability": "busy"}
    leaked = api.post("/v1/calendar/context", headers=auth(), json={
        "availability": "busy", "window_label": "oncology appointment",
    })
    assert leaked.status_code == 422
    assert "oncology appointment" not in leaked.text



def test_anthropic_provider_uses_messages_api_tool_schema(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {"content": [{"type": "tool_use",
                "name": "return_message_assistant_result", "input": {"ok": True}}]}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, body=json)
        return FakeResponse()

    monkeypatch.setattr("app.ai_provider.httpx.post", fake_post)
    result = request_structured("test task", {"message_excerpt": "private"}, {
        "type": "object", "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"], "additionalProperties": False,
    })
    assert result == {"ok": True}
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["headers"]["x-api-key"] == "anthropic-test-key"
    assert captured["body"]["tool_choice"]["type"] == "tool"


def test_local_qwen_provider_uses_openai_compatible_endpoint(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "local")
    monkeypatch.setenv("LOCAL_LLM_BASE_URL", "http://127.0.0.1:8080/v1")
    monkeypatch.setenv("LOCAL_LLM_MODEL", "qwen-test")
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {"choices": [{"message": {"content": '{"ok": true}'}}]}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, body=json)
        return FakeResponse()

    monkeypatch.setattr("app.ai_provider.httpx.post", fake_post)
    result = request_structured("test task", {"message_excerpt": "private"}, {
        "type": "object", "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"], "additionalProperties": False,
    })
    assert result == {"ok": True}
    assert captured["url"] == "http://127.0.0.1:8080/v1/chat/completions"
    assert captured["body"]["model"] == "qwen-test"
    assert captured["body"]["response_format"] == {"type": "json_object"}


@pytest.mark.parametrize("provider", ["anthropic", "claude", "local", "qwen", "llama"])
def test_service_ai_switch_recognizes_configured_provider(monkeypatch, provider):
    monkeypatch.setenv("AI_PROVIDER", provider)
    assert services._use_ai() is True
