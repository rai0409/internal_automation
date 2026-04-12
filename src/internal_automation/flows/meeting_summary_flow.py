from __future__ import annotations

from internal_automation.crews.meeting_summary_crew import MeetingSummaryCrew
from internal_automation.schemas.meeting import MeetingSummaryInput, MeetingSummaryOutput
from internal_automation.storage.repository import AutomationRepository


class MeetingSummaryFlow:
    def __init__(self, repository: AutomationRepository, crew: MeetingSummaryCrew) -> None:
        self._repository = repository
        self._crew = crew

    def run(self, meeting_input: MeetingSummaryInput) -> dict:
        output = self._crew.run(meeting_input)
        normalized_output = _normalize_meeting_output(output)

        record_id = self._repository.save_meeting_summary(
            external_id=meeting_input.meeting_title,
            raw_input=meeting_input.model_dump(),
            normalized_input=meeting_input.model_dump(),
            ai_output=normalized_output,
            human_review_status="needs_review",
            # Stored record state; no outbound delivery action is performed in this flow.
            delivery_status="stored",
        )

        return {
            "flow": "meeting",
            "record_id": record_id,
            "output": normalized_output,
        }


def _normalize_meeting_output(output: MeetingSummaryOutput) -> dict:
    normalized_payload = {
        "summary": output.summary,
        "decisions": list(output.decisions or []),
        "action_items": list(output.action_items or []),
        "open_questions": list(output.open_questions or []),
    }
    return MeetingSummaryOutput.model_validate(normalized_payload).model_dump()
