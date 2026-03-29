from __future__ import annotations

from datetime import datetime, timezone

from internal_automation.config import Settings
from internal_automation.crews.email_response_crew import EmailResponseCrew
from internal_automation.flows.email_triage_flow import EmailTriageFlow
from internal_automation.integrations.gcal_client import CalendarEvent, FakeCalendarClient
from internal_automation.integrations.gmail_client import FakeGmailClient
from internal_automation.llm.fake_executor import FakeExecutor
from internal_automation.schemas.email import EmailMessageInput
from internal_automation.storage.sqlite_repository import SQLiteRepository


def _settings(tmp_path) -> Settings:
    return Settings.model_validate(
        {
            "APP_ENV": "test",
            "LOG_LEVEL": "INFO",
            "DATABASE_URL": f"sqlite:///{tmp_path}/test.db",
            "GOOGLE_CLIENT_SECRET_PATH": "credentials/client_secret.json",
            "GOOGLE_TOKEN_PATH": "credentials/token.json",
            "GMAIL_USER_ID": "me",
            "GMAIL_QUERY": "is:unread",
            "GCAL_CALENDAR_ID": "primary",
            "DEFAULT_TIMEZONE": "Asia/Tokyo",
            "EMAIL_MAX_CANDIDATE_SLOTS": 2,
        }
    )


def _messages() -> list[EmailMessageInput]:
    return [
        EmailMessageInput(
            gmail_message_id="msg-1",
            thread_id="thread-1",
            subject="予約の変更希望",
            from_address="customer@example.com",
            to_address="team@example.com",
            received_at="2026-03-26T09:00:00+09:00",
            body_text="2026-03-29 の予約をキャンセルしたいです。",
        ),
        EmailMessageInput(
            gmail_message_id="msg-2",
            thread_id="thread-2",
            subject="新規予約相談",
            from_address="lead@example.com",
            to_address="team@example.com",
            received_at="2026-03-26T09:30:00+09:00",
            body_text="来週の打合せ日程を相談したいです。",
        ),
    ]


def test_email_flow_dry_run_and_sqlite_save(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(_messages())
    calendar_client = FakeCalendarClient(
        events=[
            CalendarEvent(
                event_id="e1",
                summary="busy",
                start_at="2026-03-27T10:00:00+09:00",
                end_at="2026-03-27T11:00:00+09:00",
            )
        ]
    )
    crew = EmailResponseCrew(FakeExecutor())
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=True)

    assert result["flow"] == "email"
    assert result["dry_run"] is True
    assert result["success"] == 2
    assert len(gmail_client.created_drafts) == 0
    assert result["results"][0]["triage"]["category"] == "booking_change_cancel"

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    saved = repository.list_mail_triage_by_date(today)
    assert len(saved) == 2


def test_email_flow_create_draft(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(_messages())
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(FakeExecutor())
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=False)

    assert result["dry_run"] is False
    assert result["success"] == 2
    assert len(gmail_client.created_drafts) == 2
    assert all(item["draft_id"] is not None for item in result["results"])
