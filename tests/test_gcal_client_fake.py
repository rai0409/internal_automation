from __future__ import annotations

from datetime import datetime

from internal_automation.integrations.gcal_client import CalendarEvent, FakeCalendarClient


def test_fake_calendar_busy_and_suggestions() -> None:
    events = [
        CalendarEvent(
            event_id="e1",
            summary="既存予定",
            start_at="2026-03-26T10:00:00+09:00",
            end_at="2026-03-26T11:00:00+09:00",
        )
    ]
    client = FakeCalendarClient(events=events)

    start = datetime.fromisoformat("2026-03-26T09:00:00+09:00")
    end = datetime.fromisoformat("2026-03-26T13:00:00+09:00")

    busy = client.get_busy_slots(start, end)
    assert len(busy) == 1

    candidates = client.suggest_candidate_slots(start, end, duration_minutes=60, max_candidates=3)
    assert candidates
    assert all("2026-03-26" in slot for slot in candidates)
