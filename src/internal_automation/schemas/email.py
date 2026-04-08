from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CategoryType = Literal[
    "booking_new",
    "booking_change_cancel",
    "inquiry",
    "billing_contract",
    "urgent_issue",
    "info_or_noise",
]
UrgencyType = Literal["high", "medium", "low"]


class EmailMessageInput(BaseModel):
    gmail_message_id: str | None = None
    thread_id: str | None = None
    subject: str
    from_address: str
    to_address: str
    received_at: str
    body_text: str
    snippet: str | None = None
    thread_context: str | None = None


class EmailTriageOutput(BaseModel):
    category: CategoryType
    urgency: UrgencyType
    reply_draft: str
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human_review: bool
    extracted_booking_date: str | None = None
    extracted_customer_name: str | None = None
    extracted_request_type: str | None = None
    suggested_calendar_check: bool = False


class EmailTriageAudit(BaseModel):
    draft_allowed: bool
    draft_created: bool
    draft_skipped_by_dry_run: bool


class EmailTriageFinalOutput(BaseModel):
    category: CategoryType
    urgency: UrgencyType
    reply_draft: str
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human_review: bool
    extracted_booking_date: str | None = None
    extracted_customer_name: str | None = None
    extracted_request_type: str | None = None
    suggested_calendar_check: bool = False
    calendar_candidate_slots: list[str] = Field(default_factory=list)
    audit: EmailTriageAudit
