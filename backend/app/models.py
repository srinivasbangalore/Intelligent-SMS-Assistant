"""Strict request and response models for the v1 API."""
from __future__ import annotations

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
    availability: Availability
    window_label: str = Field(min_length=1, max_length=120)

    @field_validator("window_label")
    @classmethod
    def label_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("window_label must not be blank")
        return value


class CalendarContextResponse(StrictModel):
    participant_id: str
    availability: Availability
    window_label: str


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
