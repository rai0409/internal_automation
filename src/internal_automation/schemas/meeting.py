from __future__ import annotations

from pydantic import BaseModel


class MeetingSummaryInput(BaseModel):
    meeting_title: str
    participants: list[str]
    transcript_text: str
    source: str


class MeetingSummaryOutput(BaseModel):
    summary: str
    decisions: list[str]
    action_items: list[str]
    open_questions: list[str]
