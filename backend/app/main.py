"""FastAPI application for the Intelligent SMS Assistant."""
from __future__ import annotations

from fastapi import Depends, FastAPI

from .models import (
    CalendarContextRequest,
    CalendarContextResponse,
    FeedbackRequest,
    FeedbackResponse,
    MessageAnalyzeRequest,
    MessageAnalyzeResponse,
    SuggestionRequest,
    SuggestionResponse,
)
from .security import current_participant
from .services import analyze_message, build_suggestions

app = FastAPI(
    title="Intelligent SMS Assistant API",
    version="0.1.0",
    description=(
        "Consent-based API for private message analysis and reply suggestions. "
        "It never sends SMS or reads message threads."
    ),
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/profile")
def profile(participant_id: str = Depends(current_participant)) -> dict[str, str]:
    return {"participant_id": participant_id}


@app.post("/v1/messages/analyze", response_model=MessageAnalyzeResponse)
def analyze(
    request: MessageAnalyzeRequest,
    participant_id: str = Depends(current_participant),
) -> MessageAnalyzeResponse:
    scheduling, date_time, clarification, summary = analyze_message(request.text)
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
    # The client sends only a coarse availability value, never calendar events.
    return CalendarContextResponse(
        participant_id=participant_id,
        availability=request.availability,
        window_label=request.window_label,
    )


@app.post("/v1/suggestions/generate", response_model=SuggestionResponse)
def suggestions(
    request: SuggestionRequest,
    participant_id: str = Depends(current_participant),
) -> SuggestionResponse:
    return SuggestionResponse(
        participant_id=participant_id,
        suggestions=build_suggestions(
            request.incoming_message, request.availability, request.tone
        ),
    )


@app.post("/v1/feedback", response_model=FeedbackResponse)
def feedback(
    request: FeedbackRequest,
    participant_id: str = Depends(current_participant),
) -> FeedbackResponse:
    # Persistence/analytics will be added in a later milestone. Do not log
    # message text or feedback comments in this initial privacy-first version.
    return FeedbackResponse()
