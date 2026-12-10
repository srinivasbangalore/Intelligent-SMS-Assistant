"""Request and response models for the v1 API."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


Availability = Literal["available", "busy", "unknown"]


class MessageAnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)
    language: str | None = Field(default=None, max_length=32)


class MessageAnalyzeResponse(BaseModel):
    participant_id: str
    scheduling_intent: bool
    detected_date_or_time: bool
    needs_clarification: bool
    summary: str


class CalendarContextRequest(BaseModel):
    availability: Availability
    window_label: str = Field(min_length=1, max_length=120)


class CalendarContextResponse(BaseModel):
    participant_id: str
    availability: Availability
    window_label: str


class SuggestionRequest(BaseModel):
    incoming_message: str = Field(min_length=1, max_length=10_000)
    availability: Availability = "unknown"
    tone: Literal["friendly", "neutral", "professional"] = "friendly"


class SuggestionResponse(BaseModel):
    participant_id: str
    suggestions: list[str]
    requires_user_review: Literal[True] = True


class FeedbackRequest(BaseModel):
    suggestion_id: str = Field(min_length=1, max_length=128)
    rating: Literal["helpful", "not_helpful"]
    comment: str | None = Field(default=None, max_length=1_000)


class FeedbackResponse(BaseModel):
    accepted: Literal[True] = True
