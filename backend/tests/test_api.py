import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import participant_tokens
from app import services
from app.ai_provider import AIProviderError


ALICE = "alice-token-" + "a" * 40
BOB = "bob-token-" + "b" * 40


def client_with_tokens(monkeypatch, value=None):
    monkeypatch.setenv(
        "ASSISTANT_API_TOKENS",
        value or '{"alice":"' + ALICE + '","bob":"' + BOB + '"}',
    )
    participant_tokens.cache_clear()
    return TestClient(app)


@pytest.fixture(autouse=True)
def clear_token_cache():
    participant_tokens.cache_clear()
    yield
    participant_tokens.cache_clear()


def test_health_is_public():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_profile_requires_authentication(monkeypatch):
    client = client_with_tokens(monkeypatch)
    assert client.get("/v1/profile").status_code == 401


def test_profile_returns_only_authenticated_participant(monkeypatch):
    client = client_with_tokens(monkeypatch)
    alice = client.get("/v1/profile", headers={"Authorization": f"Bearer {ALICE}"})
    bob = client.get("/v1/profile", headers={"Authorization": f"Bearer {BOB}"})
    assert alice.json() == {"participant_id": "alice"}
    assert bob.json() == {"participant_id": "bob"}


def test_invalid_token_is_rejected(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.get("/v1/profile", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401


def test_message_analysis_detects_scheduling(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/messages/analyze",
        headers={"Authorization": f"Bearer {ALICE}"},
        json={"text": "Can we meet tomorrow at 3pm?"},
    )
    assert response.status_code == 200
    assert response.json()["scheduling_intent"] is True
    assert response.json()["detected_date_or_time"] is True


@pytest.mark.parametrize("payload", [{"text": "   "}, {"text": "hello", "unexpected": True}])
def test_message_analysis_rejects_blank_or_unknown_fields(monkeypatch, payload):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/messages/analyze",
        headers={"Authorization": f"Bearer {ALICE}"},
        json=payload,
    )
    assert response.status_code == 422


def test_suggestions_require_user_review(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/suggestions/generate",
        headers={"Authorization": f"Bearer {ALICE}"},
        json={"incoming_message": "Are you free tomorrow?", "availability": "busy"},
    )
    assert response.status_code == 200
    assert response.json()["requires_user_review"] is True
    assert "not available" in response.json()["suggestions"][0]


def test_calendar_endpoint_accepts_only_coarse_availability(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/calendar/context",
        headers={"Authorization": f"Bearer {ALICE}"},
        json={"availability": "available", "window_label": "Friday afternoon"},
    )
    assert response.status_code == 200
    assert response.json()["availability"] == "available"


def test_invalid_availability_is_rejected(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/calendar/context",
        headers={"Authorization": f"Bearer {ALICE}"},
        json={"availability": "maybe", "window_label": "Friday"},
    )
    assert response.status_code == 422


def test_feedback_does_not_echo_private_comment(monkeypatch):
    client = client_with_tokens(monkeypatch)
    response = client.post(
        "/v1/feedback",
        headers={"Authorization": f"Bearer {ALICE}"},
        json={"suggestion_id": "suggestion-1", "rating": "helpful", "comment": "private note"},
    )
    assert response.status_code == 200
    assert response.json() == {"accepted": True}


def test_short_tokens_fail_closed(monkeypatch):
    client = client_with_tokens(monkeypatch, '{"alice":"short"}')
    response = client.get("/v1/profile", headers={"Authorization": f"Bearer {ALICE}"})
    assert response.status_code == 503


def test_ai_analysis_used_when_explicitly_enabled(monkeypatch):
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
    assert services.analyze_message("Let's get together") == (
        True, True, False, "A meeting is proposed for tomorrow."
    )


def test_ai_suggestions_used_when_explicitly_enabled(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setattr(
        services, "request_structured",
        lambda *args, **kwargs: {"suggestions": ["Tomorrow works for me."]},
    )
    assert services.build_suggestions("Meet tomorrow?", "available", "friendly") == [
        "Tomorrow works for me."
    ]


def test_ai_failure_falls_back_without_exposing_exception(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")

    def fail(*args, **kwargs):
        raise AIProviderError("simulated provider failure")

    monkeypatch.setattr(services, "request_structured", fail)
    result = services.analyze_message("Can we meet tomorrow?")
    assert result[0] is True
    assert result[1] is True
