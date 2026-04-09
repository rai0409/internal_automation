from __future__ import annotations

import pytest
from pydantic import ValidationError

from internal_automation.schemas.digest import DailyDigestFinalOutput, DailyDigestInput, DailyDigestOutput
from internal_automation.schemas.email import (
    EmailMessageInput,
    EmailTriageAudit,
    EmailTriageFinalOutput,
    EmailTriageOutput,
)
from internal_automation.schemas.meeting import MeetingSummaryInput, MeetingSummaryOutput


def test_email_schema_validation_success() -> None:
    email = EmailMessageInput(
        subject="件名",
        from_address="a@example.com",
        to_address="b@example.com",
        received_at="2026-03-26T10:00:00+09:00",
        body_text="本文",
    )
    output = EmailTriageOutput(
        category="inquiry",
        urgency="medium",
        reply_draft="承知しました。",
        confidence=0.9,
        needs_human_review=False,
    )
    final_output = EmailTriageFinalOutput(
        category="inquiry",
        urgency="medium",
        reply_draft="承知しました。",
        confidence=0.9,
        needs_human_review=False,
        calendar_candidate_slots=[],
        audit=EmailTriageAudit(
            draft_allowed=True,
            draft_created=False,
            draft_skipped_by_dry_run=True,
        ),
    )
    assert email.subject == "件名"
    assert output.category == "inquiry"
    assert final_output.calendar_candidate_slots == []


def test_email_schema_validation_failure() -> None:
    with pytest.raises(ValidationError):
        EmailTriageOutput(
            category="invalid",
            urgency="medium",
            reply_draft="承知しました。",
            confidence=0.9,
            needs_human_review=False,
        )


def test_meeting_digest_schema_validation() -> None:
    meeting = MeetingSummaryInput(
        meeting_title="定例",
        participants=["A"],
        transcript_text="決定: 実施する",
        source="minutes",
    )
    meeting_out = MeetingSummaryOutput(
        summary="要約",
        decisions=["実施"],
        action_items=["担当割り当て"],
        open_questions=["期限"],
    )
    digest_in = DailyDigestInput(
        date="2026-03-26",
        triaged_emails=[],
        meeting_summaries=[],
        booking_change_summaries=[],
    )
    digest_out = DailyDigestOutput(
        top_highlights=["ハイライト"],
        pending_items=["保留"],
        booking_changes=["変更なし"],
        next_day_priorities=["優先対応"],
    )
    digest_final_out = DailyDigestFinalOutput(
        date="2026-03-26",
        top_highlights=["ハイライト"],
        important_actions=["保留"],
        important_email_actions=["保留"],
        important_meeting_actions=["優先対応"],
        open_questions=[],
        carry_over=["変更なし"],
        pending_items=["保留"],
        booking_changes=["変更なし"],
        next_day_priorities=["優先対応"],
    )
    assert meeting.meeting_title == "定例"
    assert meeting_out.summary == "要約"
    assert digest_in.date == "2026-03-26"
    assert digest_out.top_highlights[0] == "ハイライト"
    assert digest_final_out.date == "2026-03-26"
    assert digest_final_out.important_actions[0] == "保留"
