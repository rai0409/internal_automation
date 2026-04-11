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
        human_review_status="needs_review",
        delivery_status="stored",
    )
    repo.save_meeting_summary(
        external_id="meeting-1",
        raw_input={"title": "週次"},
        normalized_input={"title": "週次"},
        ai_output={"summary": "要約"},
        human_review_status="needs_review",
        delivery_status="stored",
    )

    crew = DailyDigestCrew(FakeExecutor())
    flow = DailyDigestFlow(repository=repo, crew=crew)

    result = flow.run(date_yyyy_mm_dd=date)

    assert result["flow"] == "digest"
    assert result["output"]["date"] == date
    assert "top_highlights" in result["output"]
    assert "important_actions" in result["output"]
    assert "important_email_actions" in result["output"]
    assert "important_meeting_actions" in result["output"]
    assert "open_questions" in result["output"]
    assert "carry_over" in result["output"]
    assert isinstance(result["output"]["important_actions"], list)
    assert isinstance(result["output"]["pending_items"], list)
    assert isinstance(result["output"]["important_email_actions"], list)
    assert isinstance(result["output"]["important_meeting_actions"], list)
    assert isinstance(result["output"]["open_questions"], list)
    assert isinstance(result["output"]["carry_over"], list)
    assert result["output"]["important_actions"] == result["output"]["pending_items"]
    assert result["output"]["important_email_actions"] == result["output"]["pending_items"]
    assert result["output"]["important_meeting_actions"] == result["output"]["next_day_priorities"]


def test_daily_digest_flow_populates_open_questions_from_meetings(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/digest-open-questions.db")
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    repo.save_meeting_summary(
        external_id="meeting-oq-1",
        raw_input={"title": "週次1"},
        normalized_input={"title": "週次1"},
        ai_output={
            "summary": "要約1",
            "open_questions": ["仕様確定日", "担当アサイン"],
        },
        human_review_status="needs_review",
        delivery_status="stored",
    )
    repo.save_meeting_summary(
        external_id="meeting-oq-2",
        raw_input={"title": "週次2"},
        normalized_input={"title": "週次2"},
        ai_output={
            "summary": "要約2",
            "open_questions": ["担当アサイン", "リリース判定条件"],
        },
        human_review_status="needs_review",
        delivery_status="stored",
    )

    crew = DailyDigestCrew(FakeExecutor())
    flow = DailyDigestFlow(repository=repo, crew=crew)

    result = flow.run(date_yyyy_mm_dd=date)

    assert result["output"]["open_questions"] == [
        "仕様確定日",
        "担当アサイン",
        "リリース判定条件",
    ]


def test_daily_digest_flow_rerun_reuses_same_record_id(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/digest-rerun.db")
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    crew = DailyDigestCrew(FakeExecutor())
    flow = DailyDigestFlow(repository=repo, crew=crew)

    first = flow.run(date_yyyy_mm_dd=date)
    second = flow.run(date_yyyy_mm_dd=date)

    assert first["record_id"] == second["record_id"]
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM daily_digests WHERE external_id = ?", (date,)).fetchone()[0]
    assert count == 1
