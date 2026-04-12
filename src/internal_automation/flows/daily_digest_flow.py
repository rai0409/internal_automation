from __future__ import annotations

from internal_automation.crews.daily_digest_crew import DailyDigestCrew
from internal_automation.schemas.digest import DailyDigestFinalOutput, DailyDigestInput, DailyDigestOutput
from internal_automation.storage.repository import AutomationRepository
from internal_automation.tools.digest_tools import extract_booking_change_summaries


class DailyDigestFlow:
    def __init__(self, repository: AutomationRepository, crew: DailyDigestCrew) -> None:
        self._repository = repository
        self._crew = crew

    def run(self, date_yyyy_mm_dd: str) -> dict:
        triaged_emails = self._repository.list_mail_triage_by_date(date_yyyy_mm_dd)
        meeting_summaries = self._repository.list_meeting_summaries_by_date(date_yyyy_mm_dd)
        booking_changes = extract_booking_change_summaries(triaged_emails)

        digest_input = DailyDigestInput(
            date=date_yyyy_mm_dd,
            triaged_emails=triaged_emails,
            meeting_summaries=meeting_summaries,
            booking_change_summaries=booking_changes,
        )
        output = self._crew.run(digest_input)
        normalized_output = _normalize_digest_output(
            date_yyyy_mm_dd=date_yyyy_mm_dd,
            output=output,
            meeting_summaries=meeting_summaries,
        )

        record_id = self._repository.save_daily_digest(
            external_id=date_yyyy_mm_dd,
            raw_input=digest_input.model_dump(),
            normalized_input=digest_input.model_dump(),
            ai_output=normalized_output,
            human_review_status="needs_review",
            # Stored record state; no outbound delivery action is performed in this flow.
            delivery_status="stored",
        )

        return {
            "flow": "digest",
            "record_id": record_id,
            "output": normalized_output,
        }


def _normalize_digest_output(
    *,
    date_yyyy_mm_dd: str,
    output: DailyDigestOutput,
    meeting_summaries: list[dict],
) -> dict:
    top_highlights = list(output.top_highlights or [])
    pending_items = list(output.pending_items or [])
    booking_changes = list(output.booking_changes or [])
    next_day_priorities = list(output.next_day_priorities or [])
    open_questions = _extract_open_questions_from_meeting_summaries(meeting_summaries)

    normalized_payload = {
        "date": date_yyyy_mm_dd,
        "top_highlights": top_highlights,
        "important_actions": pending_items,
        # Backward-compatible alias for existing consumers.
        "important_email_actions": pending_items,
        # Backward-compatible alias for existing consumers.
        "important_meeting_actions": next_day_priorities,
        "open_questions": open_questions,
        "carry_over": booking_changes,
        "pending_items": pending_items,
        "booking_changes": booking_changes,
        "next_day_priorities": next_day_priorities,
    }
    return DailyDigestFinalOutput.model_validate(normalized_payload).model_dump()


def _extract_open_questions_from_meeting_summaries(meeting_summaries: list[dict]) -> list[str]:
    seen: set[str] = set()
    aggregated: list[str] = []

    for meeting_summary in meeting_summaries:
        if not isinstance(meeting_summary, dict):
            continue

        candidates: list[object] = []
        candidates.append(meeting_summary.get("open_questions"))

        ai_output = meeting_summary.get("ai_output")
        if isinstance(ai_output, dict):
            candidates.append(ai_output.get("open_questions"))

        for candidate in candidates:
            if not isinstance(candidate, list):
                continue
            for item in candidate:
                if not isinstance(item, str):
                    continue
                normalized_item = item.strip()
                if not normalized_item or normalized_item in seen:
                    continue
                seen.add(normalized_item)
                aggregated.append(normalized_item)

    return aggregated
