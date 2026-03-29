from __future__ import annotations

from datetime import datetime, timedelta

from internal_automation.integrations.gcal_client import CalendarClient


def get_candidate_slots_for_email(
    calendar_client: CalendarClient,
    start: datetime,
    days: int = 14,
    duration_minutes: int = 60,
    max_candidates: int = 3,
) -> list[str]:
    end = start + timedelta(days=days)
    return calendar_client.suggest_candidate_slots(
        start=start,
        end=end,
        duration_minutes=duration_minutes,
        max_candidates=max_candidates,
    )
