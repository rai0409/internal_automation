from __future__ import annotations

from internal_automation.rules.mail_rules import MailRuleSignals
from internal_automation.schemas.email import EmailTriageOutput

_HUMAN_REVIEW_CATEGORIES = {"booking_change_cancel", "scheduling_request"}


def apply_deterministic_triage_hints(*, triage_output: EmailTriageOutput, rule_signals: MailRuleSignals) -> None:
    if (
        rule_signals.looks_like_scheduling_request
        or rule_signals.looks_like_cancel_request
        or rule_signals.looks_like_reschedule_request
    ):
        triage_output.suggested_calendar_check = True


def should_force_human_review(*, category: str, urgency: str, suggested_calendar_check: bool) -> bool:
    if category in _HUMAN_REVIEW_CATEGORIES:
        return True
    if suggested_calendar_check:
        return True
    if urgency == "high":
        return True
    return False


def apply_human_review_policy(*, triage_output: EmailTriageOutput) -> None:
    if should_force_human_review(
        category=triage_output.category,
        urgency=triage_output.urgency,
        suggested_calendar_check=triage_output.suggested_calendar_check,
    ):
        triage_output.needs_human_review = True


def is_draft_allowed(*, triage_output: EmailTriageOutput, rule_signals: MailRuleSignals) -> bool:
    if rule_signals.is_noise_like:
        return False
    return True
