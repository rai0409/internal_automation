from __future__ import annotations

from pydantic import BaseModel, Field


class DailyDigestInput(BaseModel):
    date: str
    triaged_emails: list[dict]
    meeting_summaries: list[dict]
    booking_change_summaries: list[dict]


class DailyDigestOutput(BaseModel):
    top_highlights: list[str]
    pending_items: list[str]
    booking_changes: list[str]
    next_day_priorities: list[str]


class DailyDigestFinalOutput(BaseModel):
    date: str
    top_highlights: list[str] = Field(default_factory=list)
    important_actions: list[str] = Field(default_factory=list)
    important_email_actions: list[str] = Field(default_factory=list)
    important_meeting_actions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    carry_over: list[str] = Field(default_factory=list)
    pending_items: list[str] = Field(default_factory=list)
    booking_changes: list[str] = Field(default_factory=list)
    next_day_priorities: list[str] = Field(default_factory=list)
