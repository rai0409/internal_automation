from __future__ import annotations

from internal_automation.crews.meeting_summary_crew import MeetingSummaryCrew
from internal_automation.schemas.meeting import MeetingSummaryInput
from internal_automation.storage.repository import AutomationRepository


class MeetingSummaryFlow:
    def __init__(self, repository: AutomationRepository, crew: MeetingSummaryCrew) -> None:
        self._repository = repository
        self._crew = crew

    def run(self, meeting_input: MeetingSummaryInput) -> dict:
        output = self._crew.run(meeting_input)

        record_id = self._repository.save_meeting_summary(
            external_id=meeting_input.meeting_title,
            raw_input=meeting_input.model_dump(),
            normalized_input=meeting_input.model_dump(),
            ai_output=output.model_dump(),
            human_review_status="pending",
            delivery_status="stored",
        )

        return {
            "flow": "meeting",
            "record_id": record_id,
            "output": output.model_dump(),
        }
