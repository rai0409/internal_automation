from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from internal_automation.config import Settings

logger = logging.getLogger(__name__)

GCAL_SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.readonly",
]


class CalendarEvent(BaseModel):
    event_id: str
    summary: str
    start_at: str
    end_at: str


class CalendarClient(Protocol):
    def list_events(self, start: datetime, end: datetime) -> list[CalendarEvent]: ...

    def get_busy_slots(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]: ...

    def suggest_candidate_slots(
        self,
        start: datetime,
        end: datetime,
        duration_minutes: int,
        max_candidates: int,
    ) -> list[str]: ...

    def prepare_tentative_event(
        self,
        summary: str,
        start: datetime,
        end: datetime,
        attendees: list[str],
    ) -> dict: ...

    def create_event(self, event_payload: dict) -> str | None: ...


class GoogleCalendarClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._calendar_id = settings.gcal_calendar_id
        self._timezone = ZoneInfo(settings.default_timezone)
        self._service = None

    def _authenticate(self):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        creds = None
        token_file = self._settings.token_file
        secret_file = self._settings.client_secret_file

        if token_file.exists():
            creds = Credentials.from_authorized_user_file(str(token_file), GCAL_SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not secret_file.exists():
                    raise FileNotFoundError(f"Google client secret not found: {secret_file}")
                flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), GCAL_SCOPES)
                creds = flow.run_local_server(port=0)

            token_file.parent.mkdir(parents=True, exist_ok=True)
            token_file.write_text(creds.to_json(), encoding="utf-8")

        return creds

    def _service_client(self):
        if self._service is not None:
            return self._service

        from googleapiclient.discovery import build

        creds = self._authenticate()
        self._service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        return self._service

    def list_events(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        service = self._service_client()
        response = (
            service.events()
            .list(
                calendarId=self._calendar_id,
                timeMin=start.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )

        events: list[CalendarEvent] = []
        for item in response.get("items", []):
            start_at = item.get("start", {}).get("dateTime") or item.get("start", {}).get("date")
            end_at = item.get("end", {}).get("dateTime") or item.get("end", {}).get("date")
            if not start_at or not end_at:
                continue
            events.append(
                CalendarEvent(
                    event_id=item.get("id", ""),
                    summary=item.get("summary", "(no title)"),
                    start_at=start_at,
                    end_at=end_at,
                )
            )
        return events

    def get_busy_slots(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
        busy: list[tuple[datetime, datetime]] = []
        for event in self.list_events(start, end):
            start_dt = _parse_datetime(event.start_at)
            end_dt = _parse_datetime(event.end_at)
            busy.append((start_dt, end_dt))
        return busy

    def suggest_candidate_slots(
        self,
        start: datetime,
        end: datetime,
        duration_minutes: int,
        max_candidates: int,
    ) -> list[str]:
        busy_slots = self.get_busy_slots(start, end)
        return _generate_candidate_slots(
            busy_slots=busy_slots,
            start=start,
            end=end,
            duration_minutes=duration_minutes,
            max_candidates=max_candidates,
            timezone_name=self._settings.default_timezone,
        )

    def prepare_tentative_event(
        self,
        summary: str,
        start: datetime,
        end: datetime,
        attendees: list[str],
    ) -> dict:
        return {
            "summary": summary,
            "start": {"dateTime": start.astimezone(self._timezone).isoformat(), "timeZone": self._settings.default_timezone},
            "end": {"dateTime": end.astimezone(self._timezone).isoformat(), "timeZone": self._settings.default_timezone},
            "attendees": [{"email": attendee} for attendee in attendees],
        }

    def create_event(self, event_payload: dict) -> str | None:
        try:
            service = self._service_client()
            created = (
                service.events()
                .insert(calendarId=self._calendar_id, body=event_payload)
                .execute()
            )
            return created.get("id")
        except Exception:
            logger.exception("Failed to create calendar event")
            return None


class FakeCalendarClient:
    def __init__(self, events: list[CalendarEvent] | None = None, timezone_name: str = "Asia/Tokyo") -> None:
        self._events = events or []
        self._timezone_name = timezone_name
        self.created_events: list[dict] = []

    def list_events(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        selected: list[CalendarEvent] = []
        for event in self._events:
            event_start = _parse_datetime(event.start_at)
            event_end = _parse_datetime(event.end_at)
            if event_start < end and event_end > start:
                selected.append(event)
        return selected

    def get_busy_slots(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
        return [(_parse_datetime(e.start_at), _parse_datetime(e.end_at)) for e in self.list_events(start, end)]

    def suggest_candidate_slots(
        self,
        start: datetime,
        end: datetime,
        duration_minutes: int,
        max_candidates: int,
    ) -> list[str]:
        return _generate_candidate_slots(
            busy_slots=self.get_busy_slots(start, end),
            start=start,
            end=end,
            duration_minutes=duration_minutes,
            max_candidates=max_candidates,
            timezone_name=self._timezone_name,
        )

    def prepare_tentative_event(
        self,
        summary: str,
        start: datetime,
        end: datetime,
        attendees: list[str],
    ) -> dict:
        return {
            "summary": summary,
            "start": {"dateTime": start.isoformat(), "timeZone": self._timezone_name},
            "end": {"dateTime": end.isoformat(), "timeZone": self._timezone_name},
            "attendees": [{"email": attendee} for attendee in attendees],
        }

    def create_event(self, event_payload: dict) -> str | None:
        event_id = f"fake-event-{len(self.created_events) + 1}"
        payload = dict(event_payload)
        payload["id"] = event_id
        self.created_events.append(payload)
        return event_id


def _parse_datetime(value: str) -> datetime:
    if len(value) == 10:
        return datetime.fromisoformat(f"{value}T00:00:00+00:00")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _generate_candidate_slots(
    busy_slots: list[tuple[datetime, datetime]],
    start: datetime,
    end: datetime,
    duration_minutes: int,
    max_candidates: int,
    timezone_name: str,
) -> list[str]:
    tz = ZoneInfo(timezone_name)
    step = timedelta(minutes=30)
    duration = timedelta(minutes=duration_minutes)

    candidates: list[str] = []
    cursor = start

    while cursor + duration <= end and len(candidates) < max_candidates:
        local_cursor = cursor.astimezone(tz)
        if 9 <= local_cursor.hour < 18:
            slot_end = cursor + duration
            if not _overlaps_busy(cursor, slot_end, busy_slots):
                candidates.append(cursor.astimezone(tz).isoformat())
        cursor += step

    return candidates


def _overlaps_busy(slot_start: datetime, slot_end: datetime, busy_slots: list[tuple[datetime, datetime]]) -> bool:
    for busy_start, busy_end in busy_slots:
        if slot_start < busy_end and slot_end > busy_start:
            return True
    return False
