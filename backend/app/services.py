"""Small, deterministic message helpers for the initial API milestone.

These rules are intentionally transparent and are not presented as an
LLM-powered interpretation. A model provider can be added behind this module.
"""
from __future__ import annotations

import re

_SCHEDULING_TERMS = re.compile(
    r"\b(meet|meeting|schedule|available|availability|free|"
    r"what time|when works|calendar|appointment|lunch|dinner|tomorrow|"
    r"today|tonight|next week)\b",
    re.IGNORECASE,
)
_DATE_TIME_TERMS = re.compile(
    r"\b(today|tomorrow|tonight|monday|tuesday|wednesday|thursday|"
    r"friday|saturday|sunday|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|"
    r"apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|"
    r"\b\d{1,2}(?::\d{2})?\s?(?:am|pm)\b|\b\d{1,2}/\d{1,2}\b",
    re.IGNORECASE,
)


def analyze_message(text: str) -> tuple[bool, bool, bool, str]:
    scheduling = bool(_SCHEDULING_TERMS.search(text))
    date_time = bool(_DATE_TIME_TERMS.search(text))
    clarification = scheduling and not date_time
    if scheduling and date_time:
        summary = "This message may involve scheduling and includes a possible date or time."
    elif scheduling:
        summary = "This message may involve scheduling; a date or time may need clarification."
    else:
        summary = "No obvious scheduling intent was detected by the basic rule set."
    return scheduling, date_time, clarification, summary


def build_suggestions(message: str, availability: str, tone: str) -> list[str]:
    """Return editable reply starters; never send messages."""
    if availability == "available":
        core = "That time could work for me. What time did you have in mind?"
    elif availability == "busy":
        core = "I’m not available then. Could we find another time?"
    else:
        core = "Let me check my schedule and get back to you."

    if tone == "professional":
        core = core.replace("That time could work for me.", "That time may work for me.")
        core = core.replace("I’m not available then.", "Unfortunately, I’m unavailable then.")
    elif tone == "neutral":
        core = core.replace("That time could work for me.", "That may work.")
        core = core.replace("Let me check my schedule and get back to you.", "I’ll check my schedule and reply.")

    return [core, "Thanks for checking with me. Could you share a couple of possible times?"]
