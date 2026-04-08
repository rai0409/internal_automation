# internal_automation

Python workflow automation for Japanese business email triage, reply drafting, and calendar-aware internal operations.

This project is built for teams that need to reduce manual work across inbox workflows, scheduling coordination, and lightweight internal support operations.

## What it does

- Fetches unread Gmail messages
- Classifies messages and drafts Japanese replies
- Checks calendar availability when needed
- Stores workflow results for later review
- Runs from a simple CLI flow

## Typical use cases

- Email triage and draft support
- Calendar-aware internal coordination
- Lightweight internal operations tooling
- AI-assisted inbox workflows
- CLI-based workflow automation

## Stack

Python, Anthropic API, Gmail API, Google Calendar API, Pydantic, SQLite

## Why this repo matters

Operations teams often lose time to repetitive inbox work, manual coordination, and inconsistent follow-up. This repository shows how to turn those tasks into structured, reviewable workflows without building a heavy internal platform first.

## Quick start

```bash
cp .env.example .env
uv sync
uv run python -m internal_automation.main --flow email --max-messages 10 --dry-run
```

## Notes

This repository is a good fit for teams that need:
- inbox automation
- Gmail / Calendar workflow support
- draft generation with human review
- lightweight internal tooling

## License

This repository is source-available for personal study, research, and evaluation.
Commercial use requires prior written permission and a separate paid license.
See `LICENSE` for details.
