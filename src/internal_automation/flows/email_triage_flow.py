from __future__ import annotations

import logging
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from internal_automation.config import Settings
from internal_automation.crews.email_response_crew import EmailResponseCrew
from internal_automation.integrations.gcal_client import CalendarClient
from internal_automation.integrations.gmail_client import GmailClient
from internal_automation.policies.email_policy import (
    apply_deterministic_triage_hints,
    apply_human_review_policy,
    is_draft_allowed,
)
from internal_automation.rules.mail_rules import build_mail_rule_signals
from internal_automation.schemas.email import EmailTriageFinalOutput, EmailTriageOutput
from internal_automation.storage.repository import AutomationRepository
from internal_automation.tools.calendar_tools import (
    build_prioritized_calendar_candidate_slots,
    get_candidate_slots_for_email,
)
from internal_automation.tools.mail_tools import normalize_text

logger = logging.getLogger(__name__)


class EmailTriageFlow:
    def __init__(
        self,
        *,
        settings: Settings,
        gmail_client: GmailClient,
        calendar_client: CalendarClient,
        repository: AutomationRepository,
        crew: EmailResponseCrew,
    ) -> None:
        self._settings = settings
        self._gmail_client = gmail_client
        self._calendar_client = calendar_client
        self._repository = repository
        self._crew = crew

    def run(self, max_messages: int, dry_run: bool) -> dict:
        message_ids = self._gmail_client.list_unread_message_ids(max_results=max_messages)
        logger.info("Fetched %s unread messages", len(message_ids))

        results: list[dict] = []
        for message_id in message_ids:
            try:
                message = self._gmail_client.get_message(message_id)
                normalized_message = message.model_copy(
                    update={
                        "body_text": normalize_text(message.body_text),
                        "subject": message.subject.strip(),
                    }
                )
                rule_signals = build_mail_rule_signals(
                    subject=normalized_message.subject,
                    from_address=normalized_message.from_address,
                    body_text=normalized_message.body_text,
                )

                triage_output = self._crew.run(normalized_message)
                apply_deterministic_triage_hints(triage_output=triage_output, rule_signals=rule_signals)
                apply_human_review_policy(triage_output=triage_output)
                calendar_candidates: list[str] = []

                if triage_output.suggested_calendar_check:
                    requested_slot = _derive_requested_datetime_slot(
                        booking_date=triage_output.extracted_booking_date,
                        request_type=triage_output.extracted_request_type,
                        subject=normalized_message.subject,
                        body_text=normalized_message.body_text,
                        timezone_name=self._settings.default_timezone,
                    )
                    start = datetime.now(ZoneInfo(self._settings.default_timezone))
                    fallback_candidates = get_candidate_slots_for_email(
                        calendar_client=self._calendar_client,
                        start=start,
                        days=14,
                        duration_minutes=60,
                        max_candidates=self._settings.email_max_candidate_slots,
                    )
                    calendar_candidates = build_prioritized_calendar_candidate_slots(
                        fallback_candidates=fallback_candidates,
                        max_candidates=self._settings.email_max_candidate_slots,
                        timezone_name=self._settings.default_timezone,
                        requested_slot=requested_slot,
                    )

                draft_allowed = is_draft_allowed(triage_output=triage_output, rule_signals=rule_signals)
                draft_id = None
                if draft_allowed and not dry_run:
                    draft_body = triage_output.reply_draft
                    if calendar_candidates:
                        draft_body += "\n\n候補日時:\n" + "\n".join(f"- {slot}" for slot in calendar_candidates)
                    draft_id = self._gmail_client.create_reply_draft(normalized_message, draft_body)

                draft_created = draft_id is not None
                audit_payload = {
                    "draft_allowed": draft_allowed,
                    "draft_created": draft_created,
                    "draft_skipped_by_dry_run": draft_allowed and dry_run and not draft_created,
                }
                ai_output_payload = _normalize_email_triage_output(
                    triage_output=triage_output,
                    calendar_candidate_slots=calendar_candidates,
                    audit_payload=audit_payload,
                )

                # Review state and delivery state are orthogonal.
                review_status = "needs_review" if triage_output.needs_human_review else "auto_ok"
                # Dry-run detail is tracked in audit_payload; delivery status remains canonical.
                delivery_status = "not_applicable" if dry_run else "pending_draft"

                record_id = self._repository.save_mail_triage(
                    external_id=normalized_message.gmail_message_id,
                    raw_input=message.model_dump(),
                    normalized_input=normalized_message.model_dump(),
                    ai_output=ai_output_payload,
                    human_review_status=review_status,
                    delivery_status=delivery_status,
                )

                results.append(
                    {
                        "status": "ok",
                        "record_id": record_id,
                        "message_id": normalized_message.gmail_message_id,
                        "thread_id": normalized_message.thread_id,
                        "triage": ai_output_payload,
                        "draft_id": draft_id,
                    }
                )
            except Exception as exc:
                logger.exception("Failed to process message: %s", message_id)
                results.append(
                    {
                        "status": "error",
                        "message_id": message_id,
                        "error": str(exc),
                    }
                )

        return {
            "flow": "email",
            "dry_run": dry_run,
            "processed": len(message_ids),
            "success": len([r for r in results if r["status"] == "ok"]),
            "failed": len([r for r in results if r["status"] == "error"]),
            "results": results,
        }


def _normalize_email_triage_output(
    *,
    triage_output: EmailTriageOutput,
    calendar_candidate_slots: list[str],
    audit_payload: dict[str, bool],
) -> dict:
    payload = triage_output.model_dump()
    payload["calendar_candidate_slots"] = list(calendar_candidate_slots or [])
    payload["audit"] = audit_payload
    return EmailTriageFinalOutput.model_validate(payload).model_dump()


_REQUESTED_TIME_ARROW_RE = re.compile(
    r"(\d{1,2})(?::|：|時)(\d{2})?\s*(?:分)?\s*(?:→|->|⇒|から)\s*(\d{1,2})(?::|：|時)(\d{2})?"
)


def _derive_requested_datetime_slot(
    *,
    booking_date: str | None,
    request_type: str | None,
    subject: str,
    body_text: str,
    timezone_name: str,
) -> str | None:
    if not booking_date:
        return None

    texts = [request_type or "", f"{subject}\n{body_text}"]
    for text in texts:
        match = _REQUESTED_TIME_ARROW_RE.search(text)
        if not match:
            continue
        hour_minute = _parse_hour_minute(match.group(3), match.group(4))
        if hour_minute is None:
            continue
        hour, minute = hour_minute
        try:
            candidate = datetime.fromisoformat(f"{booking_date}T{hour:02d}:{minute:02d}:00")
        except ValueError:
            return None
        return candidate.replace(tzinfo=ZoneInfo(timezone_name)).isoformat()
    return None


def _parse_hour_minute(hour_text: str | None, minute_text: str | None) -> tuple[int, int] | None:
    if hour_text is None:
        return None
    try:
        hour = int(hour_text)
        minute = int(minute_text) if minute_text is not None else 0
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour, minute
