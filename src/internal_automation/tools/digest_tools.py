from __future__ import annotations


def extract_booking_change_summaries(triaged_emails: list[dict]) -> list[dict]:
    return [
        item
        for item in triaged_emails
        if item.get("ai_output", {}).get("category") == "booking_change_cancel"
    ]
