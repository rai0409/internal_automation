from __future__ import annotations

from pathlib import Path

from internal_automation.llm.base import LLMExecutor
from internal_automation.schemas.meeting import MeetingSummaryInput, MeetingSummaryOutput


class MeetingSummaryCrew:
    def __init__(self, executor: LLMExecutor) -> None:
        self._executor = executor
        self._style_prompt = _load_style_prompt()

    def run(self, meeting_input: MeetingSummaryInput) -> MeetingSummaryOutput:
        task_prompt = (
            "会議 transcript を要約し、summary/decisions/action_items/open_questions を日本語で返してください。"
        )
        return self._executor.run_structured(
            crew_name="meeting_summary",
            system_prompt=self._style_prompt,
            task_prompt=task_prompt,
            input_payload=meeting_input.model_dump(),
            output_model=MeetingSummaryOutput,
        )


def _load_style_prompt() -> str:
    prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "japanese_business_style.md"
    return prompt_path.read_text(encoding="utf-8")
