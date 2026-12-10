"""API regression tests, including participant consent and opt-out enforcement."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import participant_tokens
from app import services
from app.ai_provider import AIProviderError


ALICE = "alice-token-" + "a" * 40
BOB = "bob-token-" + "b" * 40
CONSENT_VERSION = "privacy-v1"


def headers(token=ALICE):
    return {"Authorization": f"Bearer {token}"}


def client_with_tokens(monkeypatch, tmp_path, value=None):
    monkeypatch.setenv(
        "ASSISTANT_API_TOKENS",
        value or '{"alice":"' + ALICE + '","bob":"' + BOB + '"}',
    )
    monkeypatch.setenv("ASSISTANT_PREFERENCES_DB", str(tmp_path / "preferences.sqlite3"))
    participant_tokens.cache_clear()
    return TestClient(app)


def enable_assistance(client, token=ALICE, ai=False):
    response = client.put(
        "/v1/preferences",
        headers=headers(token),
        json={
            "assistance_enabled": True,
            "ai_processing_consent": ai,
            "consent_version": CONSENT_VERSION,
        },
    )
    assert response.status_code == 200
    return response


@pytest.fixture(autouse=True)
def clear_token_cache():
    participant_tokens.cache_clear()
    yield
    participant_tokens.cache_clear()


def test_health_is_public():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_profile_requires_authentication(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    assert client.get("/v1/profile").status_code == 401


def test_profile_returns_only_authenticated_participant(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    alice = client.get("/v1/profile", headers=headers(ALICE))
    bob = client.get("/v1/profile", headers=headers(BOB))
    assert alice.json() == {"participant_id": "alice"}
    assert bob.json() == {"participant_id": "bob"}


def test_invalid_token_is_rejected(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    response = client.get("/v1/profile", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401


def test_preferences_default_to_opted_out(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    response = client.get("/v1/preferences", headers=headers())
    assert response.status_code == 200
    assert response.json()["assistance_enabled"] is False
    assert response.json()["ai_processing_consent"] is False


def test_analysis_is_blocked_until_opt_in(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    response = client.post(
        "/v1/messages/analyze",
        headers=headers(),
        json={"text": "Can we meet tomorrow at 3pm?"},
    )
    assert response.status_code == 403


def test_participant_opt_in_is_independent(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client, ALICE)
    alice = client.get("/v1/preferences", headers=headers(ALICE)).json()
    bob = client.get("/v1/preferences", headers=headers(BOB)).json()
    assert alice["assistance_enabled"] is True
    assert bob["assistance_enabled"] is False


def test_ai_consent_requires_assistance_and_current_version(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    invalid = client.put(
        "/v1/preferences",
        headers=headers(),
        json={
            "assistance_enabled": False,
            "ai_processing_consent": True,
            "consent_version": CONSENT_VERSION,
        },
    )
    assert invalid.status_code == 422
    stale = client.put(
        "/v1/preferences",
        headers=headers(),
        json={
            "assistance_enabled": True,
            "ai_processing_consent": False,
            "consent_version": "old-version",
        },
    )
    assert stale.status_code == 400


def test_disabling_assistance_revokes_ai_consent(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client, ai=True)
    disabled = client.put(
        "/v1/preferences",
        headers=headers(),
        json={
            "assistance_enabled": False,
            "ai_processing_consent": False,
            "consent_version": CONSENT_VERSION,
        },
    )
    assert disabled.status_code == 200
    assert disabled.json()["assistance_enabled"] is False
    assert disabled.json()["ai_processing_consent"] is False
    blocked = client.post(
        "/v1/suggestions/generate",
        headers=headers(),
        json={"incoming_message": "Are you free tomorrow?"},
    )
    assert blocked.status_code == 403


def test_message_analysis_detects_scheduling(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post(
        "/v1/messages/analyze",
        headers=headers(),
        json={"text": "Can we meet tomorrow at 3pm?"},
    )
    assert response.status_code == 200
    assert response.json()["scheduling_intent"] is True
    assert response.json()["detected_date_or_time"] is True


@pytest.mark.parametrize("payload", [{"text": "   "}, {"text": "hello", "unexpected": True}])
def test_message_analysis_rejects_blank_or_unknown_fields(monkeypatch, tmp_path, payload):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post("/v1/messages/analyze", headers=headers(), json=payload)
    assert response.status_code == 422


def test_suggestions_require_user_review(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post(
        "/v1/suggestions/generate",
        headers=headers(),
        json={"incoming_message": "Are you free tomorrow?", "availability": "busy"},
    )
    assert response.status_code == 200
    assert response.json()["requires_user_review"] is True
    assert "not available" in response.json()["suggestions"][0]


def test_calendar_endpoint_accepts_only_coarse_availability(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post(
        "/v1/calendar/context",
        headers=headers(),
        json={"availability": "available", "window_label": "Friday afternoon"},
    )
    assert response.status_code == 200
    assert response.json()["availability"] == "available"


def test_invalid_availability_is_rejected(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post(
        "/v1/calendar/context",
        headers=headers(),
        json={"availability": "maybe", "window_label": "Friday"},
    )
    assert response.status_code == 422


def test_feedback_does_not_echo_private_comment(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client)
    response = client.post(
        "/v1/feedback",
        headers=headers(),
        json={"suggestion_id": "suggestion-1", "rating": "helpful", "comment": "private note"},
    )
    assert response.status_code == 200
    assert response.json() == {"accepted": True}


def test_short_tokens_fail_closed(monkeypatch, tmp_path):
    client = client_with_tokens(monkeypatch, tmp_path, '{"alice":"short"}')
    response = client.get("/v1/profile", headers=headers())
    assert response.status_code == 503


def test_ai_analysis_used_only_when_participant_consents(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setattr(
        services, "request_structured",
        lambda *args, **kwargs: {
            "scheduling_intent": True,
            "detected_date_or_time": True,
            "needs_clarification": False,
            "summary": "A meeting is proposed for tomorrow.",
        },
    )
    # Default is local-only even when the server has AI configured.
    assert services.analyze_message("Let's get together")[0] is False
    assert services.analyze_message("Let's get together", allow_ai=True) == (
        True, True, False, "A meeting is proposed for tomorrow."
    )


def test_ai_suggestions_used_only_when_participant_consents(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setattr(
        services, "request_structured",
        lambda *args, **kwargs: {"suggestions": ["Tomorrow works for me."]},
    )
    local = services.build_suggestions("Meet tomorrow?", "available", "friendly")
    assert local[0] != "Tomorrow works for me."
    assert services.build_suggestions(
        "Meet tomorrow?", "available", "friendly", allow_ai=True
    ) == ["Tomorrow works for me."]


def test_ai_failure_falls_back_without_exposing_exception(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")

    def fail(*args, **kwargs):
        raise AIProviderError("simulated provider failure")

    monkeypatch.setattr(services, "request_structured", fail)
    result = services.analyze_message("Can we meet tomorrow?", allow_ai=True)
    assert result[0] is True
    assert result[1] is True



def test_api_does_not_call_ai_without_individual_ai_consent(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client, ai=False)

    def unexpected_ai_call(*args, **kwargs):
        raise AssertionError("AI provider must not be called without participant consent")

    monkeypatch.setattr(services, "request_structured", unexpected_ai_call)
    response = client.post(
        "/v1/messages/analyze",
        headers=headers(),
        json={"text": "Can we meet tomorrow?"},
    )
    assert response.status_code == 200


def test_api_calls_ai_only_after_individual_ai_consent(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    client = client_with_tokens(monkeypatch, tmp_path)
    enable_assistance(client, ai=True)
    calls = []

    def fake_ai(*args, **kwargs):
        calls.append(True)
        return {
            "scheduling_intent": True,
            "detected_date_or_time": True,
            "needs_clarification": False,
            "summary": "A meeting is proposed for tomorrow.",
        }

    monkeypatch.setattr(services, "request_structured", fake_ai)
    response = client.post(
        "/v1/messages/analyze",
        headers=headers(),
        json={"text": "Can we meet tomorrow?"},
    )
    assert response.status_code == 200
    assert calls == [True]
