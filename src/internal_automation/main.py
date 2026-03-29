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


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="internal_automation CLI")
    parser.add_argument("--flow", required=True, choices=["email", "meeting", "digest"])
    parser.add_argument("--max-messages", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--input", type=str)
    parser.add_argument("--date", type=str)
    return parser.parse_args()


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


if __name__ == "__main__":
    raise SystemExit(main())
