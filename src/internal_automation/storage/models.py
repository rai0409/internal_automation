from __future__ import annotations

from pydantic import BaseModel


class StoredRecord(BaseModel):
    id: int
    external_id: str | None
    raw_input: dict
    normalized_input: dict
    ai_output: dict
    created_at: str
    updated_at: str
    human_review_status: str
    delivery_status: str
