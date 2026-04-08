from __future__ import annotations

from datetime import datetime, timezone

from internal_automation.crews.meeting_summary_crew import MeetingSummaryCrew
from internal_automation.flows.meeting_summary_flow import MeetingSummaryFlow
from internal_automation.llm.fake_executor import FakeExecutor
from internal_automation.schemas.meeting import MeetingSummaryInput
from internal_automation.storage.sqlite_repository import SQLiteRepository


def test_meeting_flow_structured_output(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/meeting.db")
    crew = MeetingSummaryCrew(FakeExecutor())
    flow = MeetingSummaryFlow(repository=repo, crew=crew)

    result = flow.run(
        MeetingSummaryInput(
            meeting_title="週次会議",
            participants=["田中", "鈴木"],
            transcript_text="決定: 4月の対応方針を確定する。",
            source="minutes",
        )
    )

    assert result["flow"] == "meeting"
    assert "summary" in result["output"]
    assert "decisions" in result["output"]
    assert "action_items" in result["output"]
    assert "open_questions" in result["output"]
    assert isinstance(result["output"]["decisions"], list)
    assert isinstance(result["output"]["action_items"], list)
    assert isinstance(result["output"]["open_questions"], list)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    saved = repo.list_meeting_summaries_by_date(today)
    assert len(saved) == 1
