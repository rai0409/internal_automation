from __future__ import annotations

from internal_automation.integrations.gmail_client import FakeGmailClient
from internal_automation.schemas.email import EmailMessageInput


def test_fake_gmail_client_basic_behavior() -> None:
    messages = [
        EmailMessageInput(
            gmail_message_id="m1",
            thread_id="t1",
            subject="件名1",
            from_address="a@example.com",
            to_address="team@example.com",
            received_at="2026-03-26T09:00:00+09:00",
            body_text="本文1",
        ),
        EmailMessageInput(
            gmail_message_id="m2",
            thread_id="t2",
            subject="件名2",
            from_address="b@example.com",
            to_address="team@example.com",
            received_at="2026-03-26T10:00:00+09:00",
            body_text="本文2",
        ),
    ]

    client = FakeGmailClient(messages)
    unread = client.list_unread_message_ids(max_results=10)
    assert unread == ["m1", "m2"]

    message = client.get_message("m1")
    draft_id = client.create_reply_draft(message, "返信案")

    assert draft_id == "draft-1"
    assert len(client.created_drafts) == 1
    assert client.list_unread_message_ids(max_results=10) == ["m2"]
