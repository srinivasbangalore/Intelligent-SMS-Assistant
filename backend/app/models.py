"""Strict request and response models for the v1 API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Availability = Literal["available", "busy", "unknown"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MessageAnalyzeRequest(StrictModel):
    text: str = Field(min_length=1, max_length=10_000)
    language: str | None = Field(default=None, max_length=32)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text must not be blank")
        return value


class MessageAnalyzeResponse(StrictModel):
    participant_id: str
    scheduling_intent: bool
    detected_date_or_time: bool
    needs_clarification: bool
    summary: str


class CalendarContextRequest(StrictModel):
    # Deliberately accept only a coarse status; never send calendar labels or events.
    availability: Availability


class CalendarContextResponse(StrictModel):
    participant_id: str
    availability: Availability


class SuggestionRequest(StrictModel):
    incoming_message: str = Field(min_length=1, max_length=10_000)
    availability: Availability = "unknown"
    tone: Literal["friendly", "neutral", "professional"] = "friendly"

    @field_validator("incoming_message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("incoming_message must not be blank")
        return value


class SuggestionResponse(StrictModel):
    participant_id: str
    suggestions: list[str]
    requires_user_review: Literal[True] = True


class FeedbackRequest(StrictModel):
    suggestion_id: str = Field(min_length=1, max_length=128)
    rating: Literal["helpful", "not_helpful"]
    comment: str | None = Field(default=None, max_length=1_000)


class FeedbackResponse(StrictModel):
    accepted: Literal[True] = True


class PreferencesUpdateRequest(StrictModel):
    assistance_enabled: bool
    ai_processing_consent: bool
    consent_version: str = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def ai_consent_requires_assistance(self):
        if self.ai_processing_consent and not self.assistance_enabled:
            raise ValueError("AI processing consent requires assistance to be enabled")
        return self


class PreferencesResponse(StrictModel):
    participant_id: str
    assistance_enabled: bool
    ai_processing_consent: bool
    consent_version: str | None = None
    updated_at: str | None = None


class MessageIngestRequest(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    sender: str = Field(min_length=1, max_length=256)
    text: str = Field(min_length=1, max_length=5_000)
    received_at: datetime | None = None
    source_message_id: str | None = Field(default=None, max_length=128)

    @field_validator("conversation_id", "sender", "text")
    @classmethod
    def values_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MessageIngestResponse(StrictModel):
    accepted: Literal[True] = True
    duplicate: bool
    message_id: int
    conversation_id: str
    received_at: datetime
    scheduling_intent: bool
    detected_date_or_time: bool
    needs_clarification: bool
    summary: str


class ConversationSummary(StrictModel):
    conversation_id: str
    last_message_at: datetime
    message_count: int
    last_sender: str
    last_message_preview: str


class ConversationListResponse(StrictModel):
    conversations: list[ConversationSummary]


class ConversationMessage(StrictModel):
    message_id: int
    sender: str
    text: str
    received_at: datetime


class ConversationMessagesResponse(StrictModel):
    conversation_id: str
    messages: list[ConversationMessage]
