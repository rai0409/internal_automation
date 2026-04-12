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
from internal_automation.storage.sqlite_repository import SQLiteRepository
from internal_automation.tools.meeting_tools import load_meeting_input

logger = logging.getLogger(__name__)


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
        raise ValueError("--flow review requires --action")
    target = args.target or "mail"

    if args.action == "list-pending":
        if target == "mail":
            records = repository.list_pending_mail_triage_for_review()
        elif target == "meeting":
            records = repository.list_pending_meeting_summaries_for_review()
        elif target == "digest":
            records = repository.list_pending_daily_digests_for_review()
        else:
            raise ValueError(f"Unsupported review target: {target}")
        return {
            "flow": "review",
            "action": "list-pending",
            "records": records,
        }

    if args.action == "update-status":
        if args.record_id is None:
            raise ValueError("--action update-status requires --record-id")
        if target == "mail":
            updated_fields = repository.update_mail_triage_review_status(
                record_id=args.record_id,
                human_review_status=args.human_review_status,
                delivery_status=args.delivery_status,
            )
        elif target == "meeting":
            updated_fields = repository.update_meeting_summary_review_status(
                record_id=args.record_id,
                human_review_status=args.human_review_status,
                delivery_status=args.delivery_status,
            )
        elif target == "digest":
            updated_fields = repository.update_daily_digest_review_status(
                record_id=args.record_id,
                human_review_status=args.human_review_status,
                delivery_status=args.delivery_status,
            )
        else:
            raise ValueError(f"Unsupported review target: {target}")
        return {
            "flow": "review",
            "action": "update-status",
            "success": True,
            "record_id": args.record_id,
            "updated_fields": updated_fields,
        }

    raise ValueError(f"Unsupported review action: {args.action}")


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
