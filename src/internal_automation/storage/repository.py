from __future__ import annotations

from abc import ABC, abstractmethod


class AutomationRepository(ABC):
    @abstractmethod
    def save_mail_triage(
        self,
        *,
        external_id: str | None,
        raw_input: dict,
        normalized_input: dict,
        ai_output: dict,
        human_review_status: str,
        delivery_status: str,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def save_meeting_summary(
        self,
        *,
        external_id: str | None,
        raw_input: dict,
        normalized_input: dict,
        ai_output: dict,
        human_review_status: str,
        delivery_status: str,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def save_daily_digest(
        self,
        *,
        external_id: str | None,
        raw_input: dict,
        normalized_input: dict,
        ai_output: dict,
        human_review_status: str,
        delivery_status: str,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def list_mail_triage_by_date(self, date_yyyy_mm_dd: str) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def list_meeting_summaries_by_date(self, date_yyyy_mm_dd: str) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def list_pending_mail_triage_for_review(self) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def list_pending_meeting_summaries_for_review(self) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def list_pending_daily_digests_for_review(self) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def update_mail_triage_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        raise NotImplementedError

    @abstractmethod
    def update_meeting_summary_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        raise NotImplementedError

    @abstractmethod
    def update_daily_digest_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        raise NotImplementedError
