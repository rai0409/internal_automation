from __future__ import annotations

import json
from pathlib import Path

from internal_automation.schemas.meeting import MeetingSummaryInput


def load_meeting_input(path: str) -> MeetingSummaryInput:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return MeetingSummaryInput.model_validate(payload)
