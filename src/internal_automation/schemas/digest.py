from __future__ import annotations

from pydantic import BaseModel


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
