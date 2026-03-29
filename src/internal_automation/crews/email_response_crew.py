from __future__ import annotations

from pathlib import Path

from internal_automation.llm.base import LLMExecutor
from internal_automation.schemas.email import EmailMessageInput, EmailTriageOutput


class EmailResponseCrew:
    def __init__(self, executor: LLMExecutor) -> None:
        self._executor = executor
        self._style_prompt = _load_style_prompt()

    def run(self, email_input: EmailMessageInput) -> EmailTriageOutput:
        task_prompt = (
            "メールの意図を判定し、category/urgency を決め、日本語返信 draft を生成してください。\n"
            "booking_change_cancel と booking_new は厳密に区別し、変更/キャンセル語がある場合は booking_change_cancel を優先。\n"
            "日程未確定・情報不足・曖昧な依頼は needs_human_review=true。\n"
            "カレンダー確認が必要なら suggested_calendar_check=true。"
        )
        return self._executor.run_structured(
            crew_name="email_response",
            system_prompt=self._style_prompt,
            task_prompt=task_prompt,
            input_payload=email_input.model_dump(),
            output_model=EmailTriageOutput,
        )


def _load_style_prompt() -> str:
    prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "japanese_business_style.md"
    return prompt_path.read_text(encoding="utf-8")
