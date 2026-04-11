from __future__ import annotations

from internal_automation.tools.calendar_tools import build_prioritized_calendar_candidate_slots


def test_fallback_candidates_are_rounded_to_half_hour() -> None:
    slots = build_prioritized_calendar_candidate_slots(
        fallback_candidates=[
            "2026-04-06T09:14:46+09:00",
            "2026-04-06T09:44:46+09:00",
        ],
        max_candidates=4,
        timezone_name="Asia/Tokyo",
        requested_slot=None,
    )

    assert slots == [
        "2026-04-06T09:00:00+09:00",
        "2026-04-06T09:30:00+09:00",
    ]


def test_requested_slot_is_first_and_nearby_candidates_follow() -> None:
    slots = build_prioritized_calendar_candidate_slots(
        fallback_candidates=[
            "2026-04-06T09:14:46+09:00",
            "2026-04-06T09:44:46+09:00",
            "2026-04-06T13:02:00+09:00",
        ],
        max_candidates=3,
        timezone_name="Asia/Tokyo",
        requested_slot="2026-04-06T14:00:00+09:00",
    )

    assert slots[0] == "2026-04-06T14:00:00+09:00"
    assert slots[1] == "2026-04-06T13:00:00+09:00"
    assert slots[2] == "2026-04-06T09:30:00+09:00"


def test_same_day_then_next_business_day_priority() -> None:
    slots = build_prioritized_calendar_candidate_slots(
        fallback_candidates=[
            "2026-04-07T10:00:00+09:00",
            "2026-04-06T15:00:00+09:00",
            "2026-04-08T10:00:00+09:00",
        ],
        max_candidates=4,
        timezone_name="Asia/Tokyo",
        requested_slot="2026-04-06T14:00:00+09:00",
    )

    assert slots[0] == "2026-04-06T14:00:00+09:00"
    assert slots[1] == "2026-04-06T15:00:00+09:00"
    assert slots[2] == "2026-04-07T10:00:00+09:00"
    assert slots[3] == "2026-04-08T10:00:00+09:00"
