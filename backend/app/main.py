"""FastAPI application for the Intelligent SMS Assistant."""
from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .models import (
    CalendarContextRequest,
    CalendarContextResponse,
    FeedbackRequest,
    FeedbackResponse,
    MessageAnalyzeRequest,
    MessageAnalyzeResponse,
    PreferencesResponse,
    PreferencesUpdateRequest,
    SuggestionRequest,
    SuggestionResponse,
)
from .preferences import get_preferences, set_preferences
from .security import current_participant
from .services import analyze_message, build_suggestions

CONSENT_VERSION = "privacy-v1"

app = FastAPI(
    title="Intelligent SMS Assistant API",
    version="0.1.0",
    description=(
        "Consent-based API for private message analysis and reply suggestions. "
        "It never sends SMS or reads message threads."
    ),
)


@app.exception_handler(RequestValidationError)
async def redact_validation_input(request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic's default 422 payload can echo rejected input, which may contain
    # a private message excerpt or calendar detail. Return locations/messages only.
    safe_errors = [
        {key: error[key] for key in ("type", "loc", "msg") if key in error}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})


def _require_assistance(participant_id: str) -> dict:
    preferences = get_preferences(participant_id)
    if not preferences["assistance_enabled"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Assistance is disabled. Enable it in participant preferences first.",
        )
    return preferences


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/profile")
def profile(participant_id: str = Depends(current_participant)) -> dict[str, str]:
    return {"participant_id": participant_id}


@app.get("/v1/preferences", response_model=PreferencesResponse)
def read_preferences(
    participant_id: str = Depends(current_participant),
) -> PreferencesResponse:
    return PreferencesResponse(
        participant_id=participant_id,
        **get_preferences(participant_id),
    )


@app.put("/v1/preferences", response_model=PreferencesResponse)
def update_preferences(
    request: PreferencesUpdateRequest,
    participant_id: str = Depends(current_participant),
) -> PreferencesResponse:
    if request.consent_version != CONSENT_VERSION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please review and accept the current consent version: {CONSENT_VERSION}",
        )
    saved = set_preferences(
        participant_id=participant_id,
        assistance_enabled=request.assistance_enabled,
        ai_processing_consent=request.ai_processing_consent,
        consent_version=request.consent_version,
    )
    return PreferencesResponse(participant_id=participant_id, **saved)


@app.post("/v1/messages/analyze", response_model=MessageAnalyzeResponse)
def analyze(
    request: MessageAnalyzeRequest,
    participant_id: str = Depends(current_participant),
) -> MessageAnalyzeResponse:
    preferences = _require_assistance(participant_id)
    scheduling, date_time, clarification, summary = analyze_message(
        request.text,
        allow_ai=preferences["ai_processing_consent"],
    )
    return MessageAnalyzeResponse(
        participant_id=participant_id,
        scheduling_intent=scheduling,
        detected_date_or_time=date_time,
        needs_clarification=clarification,
        summary=summary,
    )


@app.post("/v1/calendar/context", response_model=CalendarContextResponse)
def calendar_context(
    request: CalendarContextRequest,
    participant_id: str = Depends(current_participant),
) -> CalendarContextResponse:
    _require_assistance(participant_id)
    # The client sends only a coarse availability value, never calendar events.
    return CalendarContextResponse(
        participant_id=participant_id,
        availability=request.availability,
    )


@app.post("/v1/suggestions/generate", response_model=SuggestionResponse)
def suggestions(
    request: SuggestionRequest,
    participant_id: str = Depends(current_participant),
) -> SuggestionResponse:
    preferences = _require_assistance(participant_id)
    return SuggestionResponse(
        participant_id=participant_id,
        suggestions=build_suggestions(
            request.incoming_message,
            request.availability,
            request.tone,
            allow_ai=preferences["ai_processing_consent"],
        ),
    )


@app.post("/v1/feedback", response_model=FeedbackResponse)
def feedback(
    request: FeedbackRequest,
    participant_id: str = Depends(current_participant),
) -> FeedbackResponse:
    _require_assistance(participant_id)
    # Feedback persistence/analytics is a later milestone. Do not log
    # message text or feedback comments.
    return FeedbackResponse()
