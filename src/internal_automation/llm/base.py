from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel

OutputT = TypeVar("OutputT", bound=BaseModel)


class LLMExecutor(ABC):
    @abstractmethod
    def run_structured(
        self,
        *,
        crew_name: str,
        system_prompt: str,
        task_prompt: str,
        input_payload: dict[str, Any],
        output_model: type[OutputT],
    ) -> OutputT:
        raise NotImplementedError
