from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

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


def build_prioritized_calendar_candidate_slots(
    *,
    fallback_candidates: list[str],
    max_candidates: int,
    timezone_name: str,
    requested_slot: str | None = None,
) -> list[str]:
    normalized_fallback = _normalize_fallback_candidates(
        fallback_candidates=fallback_candidates,
        timezone_name=timezone_name,
    )
    if max_candidates <= 0:
        return []

    if not requested_slot:
        return normalized_fallback[:max_candidates]

    requested_dt = _parse_slot(requested_slot, timezone_name=timezone_name)
    if requested_dt is None:
        merged = [requested_slot]
        for slot in normalized_fallback:
            if slot == requested_slot:
                continue
            merged.append(slot)
            if len(merged) >= max_candidates:
                break
        return merged

    requested_iso = requested_dt.isoformat()
    prioritized_fallback = sorted(
        normalized_fallback,
        key=lambda slot: _fallback_sort_key(
            slot=slot,
            requested_dt=requested_dt,
            timezone_name=timezone_name,
        ),
    )

    merged = [requested_iso]
    for slot in prioritized_fallback:
        if slot == requested_iso:
            continue
        merged.append(slot)
        if len(merged) >= max_candidates:
            break
    return merged


def _normalize_fallback_candidates(*, fallback_candidates: list[str], timezone_name: str) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for slot in fallback_candidates:
        slot_dt = _parse_slot(slot, timezone_name=timezone_name)
        if slot_dt is None:
            continue
        rounded = _round_to_half_hour(slot_dt)
        rounded_iso = rounded.isoformat()
        if rounded_iso in seen:
            continue
        seen.add(rounded_iso)
        normalized.append(rounded_iso)
    return normalized


def _parse_slot(slot: str, *, timezone_name: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(slot.replace("Z", "+00:00"))
    except ValueError:
        return None
    tz = ZoneInfo(timezone_name)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz)


def _round_to_half_hour(value: datetime) -> datetime:
    rounded = value.replace(second=0, microsecond=0)
    minute = rounded.minute
    if minute < 15:
        return rounded.replace(minute=0)
    if minute < 45:
        return rounded.replace(minute=30)
    return (rounded + timedelta(hours=1)).replace(minute=0)


def _fallback_sort_key(*, slot: str, requested_dt: datetime, timezone_name: str) -> tuple[int, float, str]:
    slot_dt = _parse_slot(slot, timezone_name=timezone_name)
    if slot_dt is None:
        return (9, float("inf"), slot)
    day_priority = _day_priority(slot_date=slot_dt.date(), requested_date=requested_dt.date())
    distance = abs((slot_dt - requested_dt).total_seconds())
    return (day_priority, distance, slot)


def _day_priority(*, slot_date: date, requested_date: date) -> int:
    if slot_date == requested_date:
        return 0
    if slot_date == _next_business_day(requested_date):
        return 1
    return 2


def _next_business_day(base_date: date) -> date:
    cursor = base_date + timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor += timedelta(days=1)
    return cursor
