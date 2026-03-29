from __future__ import annotations

from internal_automation.crews.daily_digest_crew import DailyDigestCrew
from internal_automation.schemas.digest import DailyDigestInput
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

        record_id = self._repository.save_daily_digest(
            external_id=date_yyyy_mm_dd,
            raw_input=digest_input.model_dump(),
            normalized_input=digest_input.model_dump(),
            ai_output=output.model_dump(),
            human_review_status="pending",
            delivery_status="stored",
        )

        return {
            "flow": "digest",
            "record_id": record_id,
            "output": output.model_dump(),
        }
