from __future__ import annotations

import pytest

from internal_automation.storage.sqlite_repository import SQLiteRepository


def _seed_mail_triage(repo: SQLiteRepository, *, human_review_status: str, delivery_status: str) -> int:
    return repo.save_mail_triage(
        external_id="msg",
        raw_input={"subject": "件名"},
        normalized_input={"subject": "件名"},
        ai_output={"category": "inquiry"},
        human_review_status=human_review_status,
        delivery_status=delivery_status,
    )


def test_list_pending_mail_triage_for_review(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    pending_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    _seed_mail_triage(
        repo,
        human_review_status="auto_ok",
        delivery_status="pending_draft",
    )

    records = repo.list_pending_mail_triage_for_review()

    assert len(records) == 1
    assert records[0]["id"] == pending_id
    assert records[0]["human_review_status"] == "needs_review"
    assert records[0]["delivery_status"] == "pending_draft"


def test_update_mail_triage_review_status_updates_human_and_delivery_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )

    updated_human = repo.update_mail_triage_review_status(
        record_id=record_id,
        human_review_status="reviewed_ok",
    )
    updated_delivery = repo.update_mail_triage_review_status(
        record_id=record_id,
        delivery_status="sent",
    )

    assert updated_human["human_review_status"] == "reviewed_ok"
    assert updated_delivery["delivery_status"] == "sent"


def test_update_mail_triage_review_status_raises_for_invalid_record_id(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=9999, human_review_status="reviewed")


def test_update_mail_triage_review_status_raises_when_no_fields_are_provided(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id)
