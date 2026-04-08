# Workflow Automation for Gmail, Calendar, and Internal Operations

Automate repetitive inbox and scheduling workflows with reviewable Python logic.

## What this solves

Operations teams often spend too much time on repetitive email handling, draft creation, inbox triage, and calendar checks.

This project reduces manual work while keeping the workflow reviewable, explicit, and safe for real internal operations.

## Example workflow

Unread email -> Triage -> Draft -> Calendar check -> Human review

## Demo

![Workflow overview](docs/images/workflow_overview.png)

## What it does

- reads and classifies incoming email
- supports reply drafting for review
- checks calendar context when needed
- keeps workflow outputs structured and reviewable
- supports internal automation patterns for operational work

## Quick start

```bash
uv sync
uv run pytest
uv run python -m internal_automation.main --flow email --dry-run
```

## Repository layout

```text
.
├── docs/
├── examples/
├── src/
│   └── internal_automation/
├── tests/
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
└── uv.lock
```

## Notes

Real OAuth credentials are stored locally and intentionally excluded from version control.

## License

This repository is source-available for personal study, research, and evaluation.  
Commercial use requires prior written permission and a separate paid license.  
See `LICENSE` for details.
