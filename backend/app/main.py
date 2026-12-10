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
    MessageIngestRequest,
    MessageIngestResponse,
    ConversationListResponse,
    ConversationSummary,
    ConversationMessagesResponse,
    ConversationMessage,
    MessageAnalyzeResponse,
    PreferencesResponse,
    PreferencesUpdateRequest,
    SuggestionRequest,
    SuggestionResponse,
)
from .preferences import get_preferences, set_preferences
from .conversation_store import (
    ingest_message, list_conversations, list_messages, recent_messages,
    delete_conversation, delete_all_messages,
)
from .security import current_participant, current_shortcut_participant
from .services import analyze_message, analyze_conversation, build_suggestions

CONSENT_VERSION = "privacy-v1"

app = FastAPI(
    title="Intelligent SMS Assistant API",
    version="0.1.0",
    description=(
        "Consent-based API for private message analysis and reply suggestions. "
        "It never sends messages or accesses the Messages database; it only stores events explicitly submitted by a configured Shortcut."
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



@app.post("/v1/ingest/messages", response_model=MessageIngestResponse)
def ingest(
    request: MessageIngestRequest,
    participant_id: str = Depends(current_shortcut_participant),
) -> MessageIngestResponse:
    preferences = _require_assistance(participant_id)
    stored = ingest_message(
        participant_id=participant_id, conversation_id=request.conversation_id,
        sender=request.sender, text=request.text, received_at=request.received_at,
        source_message_id=request.source_message_id,
    )
    if stored["duplicate"]:
        scheduling, date_time, clarification = False, False, False
        summary = "Duplicate event ignored; it was already ingested."
    else:
        context = recent_messages(participant_id, request.conversation_id, limit=12)
        scheduling, date_time, clarification, summary = analyze_conversation(
            context, allow_ai=preferences["ai_processing_consent"]
        )
    return MessageIngestResponse(
        duplicate=stored["duplicate"], message_id=stored["message_id"],
        conversation_id=request.conversation_id, received_at=stored["received_at"],
        scheduling_intent=scheduling, detected_date_or_time=date_time,
        needs_clarification=clarification, summary=summary,
    )


@app.get("/v1/conversations", response_model=ConversationListResponse)
def conversations(participant_id: str = Depends(current_participant)) -> ConversationListResponse:
    _require_assistance(participant_id)
    return ConversationListResponse(conversations=[
        ConversationSummary(**item) for item in list_conversations(participant_id)
    ])


@app.get("/v1/conversations/{conversation_id}/messages", response_model=ConversationMessagesResponse)
def conversation_messages(
    conversation_id: str,
    limit: int = 50,
    participant_id: str = Depends(current_participant),
) -> ConversationMessagesResponse:
    _require_assistance(participant_id)
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 100")
    messages = list_messages(participant_id, conversation_id, limit=limit)
    return ConversationMessagesResponse(
        conversation_id=conversation_id,
        messages=[ConversationMessage(**item) for item in messages],
    )


@app.delete("/v1/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: str,
    participant_id: str = Depends(current_participant),
) -> dict[str, int | bool]:
    # Deletion remains available even when assistance has been switched off.
    deleted = delete_conversation(participant_id, conversation_id)
    return {"deleted": True, "messages_deleted": deleted}


@app.delete("/v1/messages")
def remove_all_messages(
    participant_id: str = Depends(current_participant),
) -> dict[str, int | bool]:
    # Allow deletion even when assistance has already been switched off.
    deleted = delete_all_messages(participant_id)
    return {"deleted": True, "messages_deleted": deleted}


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
