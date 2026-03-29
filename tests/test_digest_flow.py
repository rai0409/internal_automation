from __future__ import annotations

from datetime import datetime, timezone

from internal_automation.crews.daily_digest_crew import DailyDigestCrew
from internal_automation.flows.daily_digest_flow import DailyDigestFlow
from internal_automation.llm.fake_executor import FakeExecutor
from internal_automation.storage.sqlite_repository import SQLiteRepository


def test_daily_digest_flow_structured_output(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/digest.db")
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    repo.save_mail_triage(
        external_id="msg-1",
        raw_input={"subject": "予約変更"},
        normalized_input={"subject": "予約変更"},
        ai_output={"category": "booking_change_cancel"},
        human_review_status="pending",
        delivery_status="stored",
    )
    repo.save_meeting_summary(
        external_id="meeting-1",
        raw_input={"title": "週次"},
        normalized_input={"title": "週次"},
        ai_output={"summary": "要約"},
        human_review_status="pending",
        delivery_status="stored",
    )

    crew = DailyDigestCrew(FakeExecutor())
    flow = DailyDigestFlow(repository=repo, crew=crew)

    result = flow.run(date_yyyy_mm_dd=date)

    assert result["flow"] == "digest"
    assert "top_highlights" in result["output"]
    assert isinstance(result["output"]["pending_items"], list)
