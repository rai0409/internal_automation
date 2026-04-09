from __future__ import annotations

from internal_automation.policies.email_policy import (
    apply_deterministic_triage_hints,
    apply_human_review_policy,
    is_draft_allowed,
    should_force_human_review,
)
from internal_automation.rules.mail_rules import MailRuleSignals
from internal_automation.schemas.email import EmailTriageOutput


def _triage_output(**overrides) -> EmailTriageOutput:
    payload = {
        "category": "inquiry",
        "urgency": "medium",
        "reply_draft": "承知しました。",
        "confidence": 0.9,
        "needs_human_review": False,
        "extracted_booking_date": None,
        "extracted_customer_name": "customer",
        "extracted_request_type": "inquiry",
        "suggested_calendar_check": False,
    }
    payload.update(overrides)
    return EmailTriageOutput.model_validate(payload)


def _signals(**overrides) -> MailRuleSignals:
    payload = {
        "is_auto_sender": False,
        "is_promotional_like": False,
        "is_scout_like": False,
        "has_unsubscribe_marker": False,
        "looks_like_scheduling_request": False,
        "looks_like_cancel_request": False,
        "looks_like_reschedule_request": False,
        "is_noise_like": False,
    }
    payload.update(overrides)
    return MailRuleSignals(**payload)


def test_should_force_human_review_keeps_existing_conditions() -> None:
    assert should_force_human_review(
        category="booking_change_cancel",
        urgency="medium",
        suggested_calendar_check=False,
    )
    assert should_force_human_review(
        category="inquiry",
        urgency="high",
        suggested_calendar_check=False,
    )
    assert should_force_human_review(
        category="inquiry",
        urgency="medium",
        suggested_calendar_check=True,
    )


def test_apply_deterministic_triage_hints_sets_calendar_check() -> None:
    triage = _triage_output(suggested_calendar_check=False)

    apply_deterministic_triage_hints(
        triage_output=triage,
        rule_signals=_signals(looks_like_reschedule_request=True),
    )
    apply_human_review_policy(triage_output=triage)

    assert triage.suggested_calendar_check is True
    assert triage.needs_human_review is True


def test_draft_policy_disallows_noise_signals() -> None:
    triage = _triage_output(category="inquiry")
    allowed = is_draft_allowed(
        triage_output=triage,
        rule_signals=_signals(is_auto_sender=True, has_unsubscribe_marker=True, is_noise_like=True),
    )
    assert allowed is False


def test_draft_policy_allows_non_noise() -> None:
    triage = _triage_output(category="inquiry")
    allowed = is_draft_allowed(
        triage_output=triage,
        rule_signals=_signals(),
    )
    assert allowed is True
