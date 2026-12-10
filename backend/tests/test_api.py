from fastapi.testclient import TestClient

from app.main import app
from app.config import participant_tokens


def setup_module() -> None:
    participant_tokens.cache_clear()


def client_with_token(monkeypatch):
    monkeypatch.setenv("ASSISTANT_API_TOKENS", '{"alice":"test-token-alice"}')
    participant_tokens.cache_clear()
    return TestClient(app)


def test_health_is_public():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_profile_requires_authentication():
    response = TestClient(app).get("/v1/profile")
    assert response.status_code == 401


def test_profile_returns_authenticated_participant(monkeypatch):
    client = client_with_token(monkeypatch)
    response = client.get("/v1/profile", headers={"Authorization": "Bearer test-token-alice"})
    assert response.status_code == 200
    assert response.json() == {"participant_id": "alice"}


def test_message_analysis_detects_scheduling(monkeypatch):
    client = client_with_token(monkeypatch)
    response = client.post(
        "/v1/messages/analyze",
        headers={"Authorization": "Bearer test-token-alice"},
        json={"text": "Can we meet tomorrow at 3pm?"},
    )
    assert response.status_code == 200
    assert response.json()["scheduling_intent"] is True
    assert response.json()["detected_date_or_time"] is True


def test_suggestions_require_user_review(monkeypatch):
    client = client_with_token(monkeypatch)
    response = client.post(
        "/v1/suggestions/generate",
        headers={"Authorization": "Bearer test-token-alice"},
        json={"incoming_message": "Are you free tomorrow?", "availability": "busy"},
    )
    assert response.status_code == 200
    assert response.json()["requires_user_review"] is True
    assert "not available" in response.json()["suggestions"][0]


def test_calendar_endpoint_accepts_only_coarse_availability(monkeypatch):
    client = client_with_token(monkeypatch)
    response = client.post(
        "/v1/calendar/context",
        headers={"Authorization": "Bearer test-token-alice"},
        json={"availability": "available", "window_label": "Friday afternoon"},
    )
    assert response.status_code == 200
    assert response.json()["availability"] == "available"
