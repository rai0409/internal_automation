from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from internal_automation.config import Settings
from internal_automation.crews.email_response_crew import EmailResponseCrew
from internal_automation.integrations.gcal_client import CalendarClient
from internal_automation.integrations.gmail_client import GmailClient
from internal_automation.storage.repository import AutomationRepository
from internal_automation.tools.calendar_tools import get_candidate_slots_for_email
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

                triage_output = self._crew.run(normalized_message)
                calendar_candidates: list[str] = []

                if triage_output.suggested_calendar_check:
                    start = datetime.now(ZoneInfo(self._settings.default_timezone))
                    calendar_candidates = get_candidate_slots_for_email(
                        calendar_client=self._calendar_client,
                        start=start,
                        days=14,
                        duration_minutes=60,
                        max_candidates=self._settings.email_max_candidate_slots,
                    )

                ai_output_payload = triage_output.model_dump()
                if calendar_candidates:
                    ai_output_payload["calendar_candidate_slots"] = calendar_candidates

                review_status = "needs_review" if triage_output.needs_human_review else "auto_ok"
                delivery_status = "dry_run_skipped" if dry_run else "pending_draft"

                record_id = self._repository.save_mail_triage(
                    external_id=normalized_message.gmail_message_id,
                    raw_input=message.model_dump(),
                    normalized_input=normalized_message.model_dump(),
                    ai_output=ai_output_payload,
                    human_review_status=review_status,
                    delivery_status=delivery_status,
                )

                draft_id = None
                if not dry_run:
                    draft_body = triage_output.reply_draft
                    if calendar_candidates:
                        draft_body += "\n\n候補日時:\n" + "\n".join(f"- {slot}" for slot in calendar_candidates)
                    draft_id = self._gmail_client.create_reply_draft(normalized_message, draft_body)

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
