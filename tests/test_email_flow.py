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


class StaticEmailExecutor(FakeExecutor):
    def __init__(self, triage_payload: dict) -> None:
        self._triage_payload = triage_payload

    def run_structured(self, **kwargs):  # type: ignore[override]
        output_model = kwargs["output_model"]
        return output_model.model_validate(self._triage_payload)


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


def test_booking_change_cancel_forces_human_review(tmp_path) -> None:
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

    result = flow.run(max_messages=10, dry_run=True)

    triage = result["results"][0]["triage"]
    assert triage["category"] == "booking_change_cancel"
    assert triage["needs_human_review"] is True


def test_suggested_calendar_check_true_forces_human_review(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(
        [
            EmailMessageInput(
                gmail_message_id="calendar-check-1",
                thread_id="thread-calendar-check",
                subject="一般問い合わせ",
                from_address="lead@example.com",
                to_address="team@example.com",
                received_at="2026-03-26T13:10:00+09:00",
                body_text="サービスについて質問です。",
            )
        ]
    )
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(
        StaticEmailExecutor(
            {
                "category": "inquiry",
                "urgency": "medium",
                "reply_draft": "承知しました。",
                "confidence": 0.95,
                "needs_human_review": False,
                "extracted_booking_date": None,
                "extracted_customer_name": "lead",
                "extracted_request_type": "inquiry",
                "suggested_calendar_check": True,
            }
        )
    )
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=True)
    assert result["results"][0]["triage"]["needs_human_review"] is True


def test_high_urgency_forces_human_review(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(
        [
            EmailMessageInput(
                gmail_message_id="high-urgency-1",
                thread_id="thread-high-urgency",
                subject="一般問い合わせ",
                from_address="lead@example.com",
                to_address="team@example.com",
                received_at="2026-03-26T13:20:00+09:00",
                body_text="詳細確認をお願いします。",
            )
        ]
    )
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(
        StaticEmailExecutor(
            {
                "category": "inquiry",
                "urgency": "high",
                "reply_draft": "承知しました。",
                "confidence": 0.95,
                "needs_human_review": False,
                "extracted_booking_date": None,
                "extracted_customer_name": "lead",
                "extracted_request_type": "inquiry",
                "suggested_calendar_check": False,
            }
        )
    )
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=True)
    assert result["results"][0]["triage"]["needs_human_review"] is True


def test_dry_run_audit_fields_distinguish_draft_status(tmp_path) -> None:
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

    result = flow.run(max_messages=10, dry_run=True)
    audit = result["results"][0]["triage"]["audit"]

    assert audit["draft_allowed"] is True
    assert audit["draft_created"] is False
    assert audit["draft_skipped_by_dry_run"] is True
    assert result["results"][0]["draft_id"] is None
    assert len(gmail_client.created_drafts) == 0


def test_email_flow_output_contract_has_stable_fields(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(
        [
            EmailMessageInput(
                gmail_message_id="stable-contract-1",
                thread_id="thread-stable-contract",
                subject="一般問い合わせ",
                from_address="lead@example.com",
                to_address="team@example.com",
                received_at="2026-03-26T13:20:00+09:00",
                body_text="詳細確認をお願いします。",
            )
        ]
    )
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(
        StaticEmailExecutor(
            {
                "category": "inquiry",
                "urgency": "medium",
                "reply_draft": "承知しました。",
                "confidence": 0.95,
                "needs_human_review": False,
                "extracted_booking_date": None,
                "extracted_customer_name": "lead",
                "extracted_request_type": "inquiry",
                "suggested_calendar_check": False,
            }
        )
    )
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=True)
    triage = result["results"][0]["triage"]

    assert triage["category"] == "inquiry"
    assert triage["urgency"] == "medium"
    assert triage["reply_draft"]
    assert triage["confidence"] == 0.95
    assert triage["needs_human_review"] is False
    assert triage["extracted_booking_date"] is None
    assert triage["extracted_customer_name"] == "lead"
    assert triage["extracted_request_type"] == "inquiry"
    assert triage["suggested_calendar_check"] is False
    assert triage["calendar_candidate_slots"] == []
    assert isinstance(triage["audit"], dict)
    assert triage["audit"]["draft_allowed"] is True
    assert triage["audit"]["draft_created"] is False
    assert triage["audit"]["draft_skipped_by_dry_run"] is True


def test_requested_new_datetime_is_first_calendar_candidate(tmp_path, monkeypatch) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(
        [
            EmailMessageInput(
                gmail_message_id="change-time-1",
                thread_id="thread-change-time",
                subject="会議時間の相談",
                from_address="customer@example.com",
                to_address="team@example.com",
                received_at="2026-03-26T13:30:00+09:00",
                body_text="明日のmeetingを13:00から14:00に変更したい",
            )
        ]
    )
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(
        StaticEmailExecutor(
            {
                "category": "booking_change_cancel",
                "urgency": "medium",
                "reply_draft": "承知しました。",
                "confidence": 0.95,
                "needs_human_review": False,
                "extracted_booking_date": "2026-04-06",
                "extracted_customer_name": "customer",
                "extracted_request_type": "meeting時間変更(13:00→14:00)",
                "suggested_calendar_check": True,
            }
        )
    )
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    monkeypatch.setattr(
        "internal_automation.flows.email_triage_flow.get_candidate_slots_for_email",
        lambda **kwargs: [
            "2026-04-06T09:14:46+09:00",
            "2026-04-06T09:44:46+09:00",
        ],
    )

    result = flow.run(max_messages=10, dry_run=True)
    slots = result["results"][0]["triage"]["calendar_candidate_slots"]

    assert slots[0] == "2026-04-06T14:00:00+09:00"
    assert slots[1] == "2026-04-06T09:30:00+09:00"


def test_no_reply_noise_message_does_not_create_draft(tmp_path) -> None:
    settings = _settings(tmp_path)
    repository = SQLiteRepository(settings.database_url)
    gmail_client = FakeGmailClient(
        [
            EmailMessageInput(
                gmail_message_id="noise-1",
                thread_id="thread-noise",
                subject="Monthly newsletter",
                from_address="no-reply@news.example.com",
                to_address="team@example.com",
                received_at="2026-03-26T15:30:00+09:00",
                body_text="配信停止はこちら / unsubscribe",
            )
        ]
    )
    calendar_client = FakeCalendarClient()
    crew = EmailResponseCrew(
        StaticEmailExecutor(
            {
                "category": "inquiry",
                "urgency": "medium",
                "reply_draft": "承知しました。",
                "confidence": 0.95,
                "needs_human_review": False,
                "extracted_booking_date": None,
                "extracted_customer_name": "lead",
                "extracted_request_type": "inquiry",
                "suggested_calendar_check": False,
            }
        )
    )
    flow = EmailTriageFlow(
        settings=settings,
        gmail_client=gmail_client,
        calendar_client=calendar_client,
        repository=repository,
        crew=crew,
    )

    result = flow.run(max_messages=10, dry_run=False)
    triage = result["results"][0]["triage"]

    assert result["success"] == 1
    assert result["results"][0]["draft_id"] is None
    assert len(gmail_client.created_drafts) == 0
    assert triage["audit"]["draft_allowed"] is False
    assert triage["audit"]["draft_created"] is False
    assert triage["audit"]["draft_skipped_by_dry_run"] is False


def test_email_flow_rerun_reuses_existing_mail_triage_records(tmp_path) -> None:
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

    first = flow.run(max_messages=10, dry_run=True)
    second = flow.run(max_messages=10, dry_run=True)

    assert first["success"] == 2
    assert second["success"] == 2
    assert second["results"][0]["record_id"] == first["results"][0]["record_id"]
    assert second["results"][1]["record_id"] == first["results"][1]["record_id"]
    with repository._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM mail_triage_results").fetchone()[0]
    assert count == 2
