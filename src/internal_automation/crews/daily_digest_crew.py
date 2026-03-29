from __future__ import annotations

from pathlib import Path

from internal_automation.llm.base import LLMExecutor
from internal_automation.schemas.digest import DailyDigestInput, DailyDigestOutput


class DailyDigestCrew:
    def __init__(self, executor: LLMExecutor) -> None:
        self._executor = executor
        self._style_prompt = _load_style_prompt()

    def run(self, digest_input: DailyDigestInput) -> DailyDigestOutput:
        task_prompt = "当日の triage と meeting 情報から daily digest を作成してください。"
        return self._executor.run_structured(
            crew_name="daily_digest",
            system_prompt=self._style_prompt,
            task_prompt=task_prompt,
            input_payload=digest_input.model_dump(),
            output_model=DailyDigestOutput,
        )


def _load_style_prompt() -> str:
    prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "japanese_business_style.md"
    return prompt_path.read_text(encoding="utf-8")
