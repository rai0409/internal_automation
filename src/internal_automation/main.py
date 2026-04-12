from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from internal_automation.config import get_settings
from internal_automation.crews.daily_digest_crew import DailyDigestCrew
from internal_automation.crews.email_response_crew import EmailResponseCrew
from internal_automation.crews.meeting_summary_crew import MeetingSummaryCrew
from internal_automation.flows.daily_digest_flow import DailyDigestFlow
from internal_automation.flows.email_triage_flow import EmailTriageFlow
from internal_automation.flows.meeting_summary_flow import MeetingSummaryFlow
from internal_automation.integrations.gcal_client import GoogleCalendarClient
from internal_automation.integrations.gmail_client import GoogleGmailClient
from internal_automation.llm.crewai_executor import CrewAIExecutor
from internal_automation.storage.sqlite_repository import (
    CANONICAL_DELIVERY_STATUSES,
    CANONICAL_HUMAN_REVIEW_STATUSES,
    SQLiteRepository,
)
from internal_automation.tools.meeting_tools import load_meeting_input

logger = logging.getLogger(__name__)
REVIEW_ACTIONS = ("list-pending", "update-status")
REVIEW_TARGETS = ("mail", "meeting", "digest")


def main() -> int:
    args = _parse_args()
    settings = get_settings()
    _configure_logging(settings.log_level)

    try:
        repository = SQLiteRepository(settings.database_url)

        if args.flow == "review":
            result = _run_review_flow(repository=repository, args=args)
        else:
            executor = CrewAIExecutor(model=settings.crewai_model, api_key=settings.anthropic_api_key)

            if args.flow == "email":
                gmail_client = GoogleGmailClient(settings)
                gcal_client = GoogleCalendarClient(settings)
                crew = EmailResponseCrew(executor)
                flow = EmailTriageFlow(
                    settings=settings,
                    gmail_client=gmail_client,
                    calendar_client=gcal_client,
                    repository=repository,
                    crew=crew,
                )
                result = flow.run(max_messages=args.max_messages, dry_run=args.dry_run)
            elif args.flow == "meeting":
                if not args.input:
                    raise ValueError("--flow meeting requires --input")
                meeting_input = load_meeting_input(args.input)
                crew = MeetingSummaryCrew(executor)
                flow = MeetingSummaryFlow(repository=repository, crew=crew)
                result = flow.run(meeting_input)
            elif args.flow == "digest":
                date_yyyy_mm_dd = args.date or datetime.now(ZoneInfo(settings.default_timezone)).strftime("%Y-%m-%d")
                crew = DailyDigestCrew(executor)
                flow = DailyDigestFlow(repository=repository, crew=crew)
                result = flow.run(date_yyyy_mm_dd=date_yyyy_mm_dd)
            else:
                raise ValueError(f"Unsupported flow: {args.flow}")

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        logger.exception("Execution failed")
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1


def _run_review_flow(*, repository: SQLiteRepository, args: argparse.Namespace) -> dict:
    if not args.action:
        allowed_actions = ", ".join(REVIEW_ACTIONS)
        raise ValueError(f"Missing --action for --flow review. Allowed values: {allowed_actions}.")
    target = args.target or "mail"

    if args.action == "list-pending":
        records = _list_pending_records_for_target(repository=repository, target=target)
        return {
            "flow": "review",
            "action": "list-pending",
            "target": target,
            "pending_count": len(records),
            "records": [_format_pending_record(record) for record in records],
        }

    if args.action == "update-status":
        if args.record_id is None:
            raise ValueError("Missing --record-id for --action update-status.")
        try:
            updated_fields = _update_status_for_target(
                repository=repository,
                target=target,
                record_id=args.record_id,
                human_review_status=args.human_review_status,
                delivery_status=args.delivery_status,
            )
        except ValueError as exc:
            raise ValueError(
                _format_update_status_error(
                    error=exc,
                    target=target,
                    record_id=args.record_id,
                    human_review_status=args.human_review_status,
                    delivery_status=args.delivery_status,
                )
            ) from exc
        return {
            "flow": "review",
            "action": "update-status",
            "target": target,
            "success": True,
            "record_id": args.record_id,
            "updated_fields": updated_fields,
        }

    allowed_actions = ", ".join(REVIEW_ACTIONS)
    raise ValueError(f"Invalid --action for --flow review: {args.action!r}. Allowed values: {allowed_actions}.")


def _list_pending_records_for_target(*, repository: SQLiteRepository, target: str) -> list[dict]:
    if target == "mail":
        return repository.list_pending_mail_triage_for_review()
    if target == "meeting":
        return repository.list_pending_meeting_summaries_for_review()
    if target == "digest":
        return repository.list_pending_daily_digests_for_review()
    allowed_targets = ", ".join(REVIEW_TARGETS)
    raise ValueError(f"Invalid --target for review flow: {target!r}. Allowed values: {allowed_targets}.")


def _update_status_for_target(
    *,
    repository: SQLiteRepository,
    target: str,
    record_id: int,
    human_review_status: str | None,
    delivery_status: str | None,
) -> dict:
    if target == "mail":
        return repository.update_mail_triage_review_status(
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )
    if target == "meeting":
        return repository.update_meeting_summary_review_status(
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )
    if target == "digest":
        return repository.update_daily_digest_review_status(
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )
    allowed_targets = ", ".join(REVIEW_TARGETS)
    raise ValueError(f"Invalid --target for review flow: {target!r}. Allowed values: {allowed_targets}.")


def _format_pending_record(record: dict) -> dict:
    return {
        "id": record.get("id"),
        "external_id": record.get("external_id"),
        "human_review_status": record.get("human_review_status"),
        "delivery_status": record.get("delivery_status"),
        "created_at": record.get("created_at"),
    }


def _format_update_status_error(
    *,
    error: ValueError,
    target: str,
    record_id: int,
    human_review_status: str | None,
    delivery_status: str | None,
) -> str:
    raw_message = str(error)
    if raw_message.startswith("Invalid human_review_status:"):
        allowed = ", ".join(sorted(CANONICAL_HUMAN_REVIEW_STATUSES))
        return (
            f"Invalid value for --human-review-status: {human_review_status!r}. "
            f"Allowed values: {allowed}."
        )
    if raw_message.startswith("Invalid delivery_status:"):
        allowed = ", ".join(sorted(CANONICAL_DELIVERY_STATUSES))
        return f"Invalid value for --delivery-status: {delivery_status!r}. Allowed values: {allowed}."
    if raw_message == "Either human_review_status or delivery_status must be provided":
        return "No status update provided. Set --human-review-status and/or --delivery-status."
    if "record not found" in raw_message:
        return f"Review record not found for target={target!r} and --record-id={record_id}."
    return raw_message


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="internal_automation CLI")
    parser.add_argument("--flow", required=True, choices=["email", "meeting", "digest", "review"])
    parser.add_argument("--max-messages", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--input", type=str)
    parser.add_argument("--date", type=str)
    parser.add_argument("--action", choices=["list-pending", "update-status"])
    parser.add_argument("--target", choices=["mail", "meeting", "digest"], default="mail")
    parser.add_argument("--record-id", type=int)
    parser.add_argument("--human-review-status", type=str)
    parser.add_argument("--delivery-status", type=str)
    return parser.parse_args()


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


if __name__ == "__main__":
    raise SystemExit(main())
