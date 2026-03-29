from __future__ import annotations

import json
import os
import re
from typing import Any

from pydantic import BaseModel

from internal_automation.llm.base import LLMExecutor, OutputT


class CrewAIExecutor(LLMExecutor):
    def __init__(self, model: str | None, api_key: str | None) -> None:
        self._model = model
        self._api_key = api_key

    def run_structured(
        self,
        *,
        crew_name: str,
        system_prompt: str,
        task_prompt: str,
        input_payload: dict[str, Any],
        output_model: type[OutputT],
    ) -> OutputT:
        if not self._api_key or not self._model:
            raise RuntimeError(
                "CrewAI runtime requires ANTHROPIC_API_KEY and CREWAI_MODEL in environment settings"
            )

        try:
            from crewai import Agent, Crew, Task
        except ImportError as exc:
            raise RuntimeError("CrewAI is not installed. Run `uv sync` first.") from exc

        llm_name = f"anthropic/{self._model}"
        os.environ["ANTHROPIC_API_KEY"] = self._api_key
        os.environ["MODEL"] = llm_name

        prompt = self._build_prompt(
            system_prompt=system_prompt,
            task_prompt=task_prompt,
            input_payload=input_payload,
            output_model=output_model,
        )

        agent = Agent(
            role=f"{crew_name} specialist",
            goal="業務入力を安全に解析し、JSON構造化出力を返す",
            backstory="あなたは日本語業務自動化アシスタントです。",
            allow_delegation=False,
            verbose=False,
            llm=llm_name,
        )
        task = Task(
            description=prompt,
            expected_output="JSON object only",
            agent=agent,
        )

        result = Crew(
            agents=[agent],
            tasks=[task],
            verbose=False,
        ).kickoff()

        payload = self._extract_json_payload(result)
        return output_model.model_validate(payload)

    @staticmethod
    def _build_prompt(
        system_prompt: str,
        task_prompt: str,
        input_payload: dict[str, Any],
        output_model: type[BaseModel],
    ) -> str:
        schema_text = json.dumps(output_model.model_json_schema(), ensure_ascii=False, indent=2)
        input_text = json.dumps(input_payload, ensure_ascii=False, indent=2)
        return (
            f"{system_prompt}\n\n"
            f"{task_prompt}\n\n"
            f"Input JSON:\n{input_text}\n\n"
            "Output requirements:\n"
            "- Return valid JSON only.\n"
            "- Do not wrap in markdown.\n"
            "- Keep keys exactly as schema.\n"
            f"JSON Schema:\n{schema_text}"
        )

    @staticmethod
    def _extract_json_payload(result: Any) -> dict[str, Any]:
        if isinstance(result, dict):
            return result

        raw_text = getattr(result, "raw", None)
        if raw_text is None:
            raw_text = getattr(result, "output", None)
        if raw_text is None:
            raw_text = str(result)

        if isinstance(raw_text, dict):
            return raw_text

        text = str(raw_text).strip()

        try:
            payload = json.loads(text)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise RuntimeError(f"CrewAI output is not valid JSON: {text}")

        payload = json.loads(match.group(0))
        if not isinstance(payload, dict):
            raise RuntimeError("CrewAI output JSON must be an object")
        return payload
