from __future__ import annotations

import base64
import logging
import re
from datetime import datetime, timezone
from email.mime.text import MIMEText
from email.utils import parseaddr, parsedate_to_datetime
from typing import Protocol

from internal_automation.config import Settings
from internal_automation.schemas.email import EmailMessageInput
from internal_automation.tools.mail_tools import normalize_text

logger = logging.getLogger(__name__)

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


class GmailClient(Protocol):
    def list_unread_message_ids(self, max_results: int, query: str | None = None) -> list[str]: ...

    def get_message(self, message_id: str) -> EmailMessageInput: ...

    def create_reply_draft(self, message: EmailMessageInput, reply_text: str) -> str: ...


class GoogleGmailClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._user_id = settings.gmail_user_id
        self._default_query = settings.gmail_query
        self._service = None

    def _authenticate(self):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        creds = None
        token_file = self._settings.token_file
        secret_file = self._settings.client_secret_file

        if token_file.exists():
            creds = Credentials.from_authorized_user_file(str(token_file), GMAIL_SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not secret_file.exists():
                    raise FileNotFoundError(f"Google client secret not found: {secret_file}")
                flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), GMAIL_SCOPES)
                creds = flow.run_local_server(port=0)

            token_file.parent.mkdir(parents=True, exist_ok=True)
            token_file.write_text(creds.to_json(), encoding="utf-8")

        return creds

    def _service_client(self):
        if self._service is not None:
            return self._service

        from googleapiclient.discovery import build

        creds = self._authenticate()
        self._service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        return self._service

    def list_unread_message_ids(self, max_results: int, query: str | None = None) -> list[str]:
        service = self._service_client()
        q = query or self._default_query
        response = (
            service.users()
            .messages()
            .list(userId=self._user_id, q=q, maxResults=max_results)
            .execute()
        )
        messages = response.get("messages", [])
        return [message["id"] for message in messages if "id" in message]

    def get_message(self, message_id: str) -> EmailMessageInput:
        service = self._service_client()
        raw_message = (
            service.users()
            .messages()
            .get(userId=self._user_id, id=message_id, format="full")
            .execute()
        )

        payload = raw_message.get("payload", {})
        headers = {h.get("name", "").lower(): h.get("value", "") for h in payload.get("headers", [])}
        body_text = self._extract_body_text(payload)
        normalized_body = normalize_text(body_text or raw_message.get("snippet", ""))

        date_header = headers.get("date")
        received_at = self._normalize_date(date_header)

        return EmailMessageInput(
            gmail_message_id=raw_message.get("id"),
            thread_id=raw_message.get("threadId"),
            subject=headers.get("subject", "(no subject)"),
            from_address=headers.get("from", "unknown@example.com"),
            to_address=headers.get("to", self._user_id),
            received_at=received_at,
            body_text=normalized_body,
            snippet=raw_message.get("snippet"),
            thread_context=None,
        )

    def create_reply_draft(self, message: EmailMessageInput, reply_text: str) -> str:
        service = self._service_client()
        mime_message = MIMEText(reply_text, _subtype="plain", _charset="utf-8")
        reply_target = self._extract_reply_target(message)
        mime_message["to"] = reply_target
        mime_message["subject"] = self._build_reply_subject(message.subject)

        encoded_message = base64.urlsafe_b64encode(mime_message.as_bytes()).decode("utf-8")
        draft_body: dict[str, dict[str, str]] = {"message": {"raw": encoded_message}}

        if message.thread_id:
            draft_body["message"]["threadId"] = message.thread_id

        response = service.users().drafts().create(userId=self._user_id, body=draft_body).execute()
        return response.get("id", "")

    @staticmethod
    def _extract_reply_target(message: EmailMessageInput) -> str:
        candidates = [
            getattr(message, "thread_context", None),  # reply-to を流用
            message.from_address,
        ]
        for candidate in candidates:
            if not candidate:
                continue
            _, email_addr = parseaddr(candidate)
            if email_addr:
                return email_addr
        raise ValueError(
            f"Could not extract a valid reply address from from_address={message.from_address!r}, thread_context={getattr(message, 'thread_context', None)!r}"
        )
    @staticmethod
    def _normalize_date(date_header: str | None) -> str:
        if not date_header:
            return datetime.now(timezone.utc).isoformat()
        try:
            return parsedate_to_datetime(date_header).isoformat()
        except Exception:
            logger.warning("Failed to parse message date: %s", date_header)
            return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _decode_base64(data: str | None) -> str:
        if not data:
            return ""
        try:
            return base64.urlsafe_b64decode(data.encode("utf-8")).decode("utf-8", errors="ignore")
        except Exception:
            logger.exception("Failed to decode Gmail body data")
            return ""

    def _extract_body_text(self, payload: dict) -> str:
        text_parts: list[str] = []
        html_parts: list[str] = []

        def walk(part: dict) -> None:
            mime_type = part.get("mimeType", "")
            body = part.get("body", {})
            data = body.get("data")

            if mime_type == "text/plain" and data:
                text_parts.append(self._decode_base64(data))
            elif mime_type == "text/html" and data:
                html_parts.append(self._decode_base64(data))

            for child in part.get("parts", []):
                walk(child)

        walk(payload)

        if text_parts:
            return "\n".join(text_parts)
        if html_parts:
            merged = "\n".join(html_parts)
            return re.sub(r"<[^>]+>", " ", merged)
        if payload.get("body", {}).get("data"):
            return self._decode_base64(payload["body"]["data"])
        return ""

    @staticmethod
    def _build_reply_subject(subject: str) -> str:
        if subject.lower().startswith("re:"):
            return subject
        return f"Re: {subject}"


class FakeGmailClient:
    def __init__(self, messages: list[EmailMessageInput]) -> None:
        self._messages = {m.gmail_message_id or f"fake-{idx}": m for idx, m in enumerate(messages)}
        self._unread_ids = list(self._messages.keys())
        self.created_drafts: list[dict[str, str]] = []

    def list_unread_message_ids(self, max_results: int, query: str | None = None) -> list[str]:
        del query
        return self._unread_ids[:max_results]

    def get_message(self, message_id: str) -> EmailMessageInput:
        if message_id not in self._messages:
            raise KeyError(f"Unknown message id: {message_id}")
        return self._messages[message_id]

    def create_reply_draft(self, message: EmailMessageInput, reply_text: str) -> str:
        draft_id = f"draft-{len(self.created_drafts) + 1}"
        self.created_drafts.append(
            {
                "draft_id": draft_id,
                "thread_id": message.thread_id or "",
                "message_id": message.gmail_message_id or "",
                "reply_text": reply_text,
            }
        )
        if message.gmail_message_id in self._unread_ids:
            self._unread_ids.remove(message.gmail_message_id)
        return draft_id
