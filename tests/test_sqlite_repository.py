from __future__ import annotations

import pytest

from internal_automation.storage.sqlite_repository import (
    CANONICAL_DELIVERY_STATUSES,
    CANONICAL_HUMAN_REVIEW_STATUSES,
    PENDING_REVIEW_STATUS,
    SQLiteRepository,
)


def _seed_mail_triage(
    repo: SQLiteRepository,
    *,
    human_review_status: str,
    delivery_status: str,
    external_id: str | None = "msg",
    raw_subject: str = "件名",
) -> int:
    return repo.save_mail_triage(
        external_id=external_id,
        raw_input={"subject": raw_subject},
        normalized_input={"subject": raw_subject},
        ai_output={"category": "inquiry"},
        human_review_status=human_review_status,
        delivery_status=delivery_status,
    )


def _seed_meeting_summary(
    repo: SQLiteRepository,
    *,
    human_review_status: str,
    delivery_status: str,
    external_id: str = "meeting",
) -> int:
    return repo.save_meeting_summary(
        external_id=external_id,
        raw_input={"title": "週次"},
        normalized_input={"title": "週次"},
        ai_output={"summary": "要約"},
        human_review_status=human_review_status,
        delivery_status=delivery_status,
    )


def _seed_daily_digest(
    repo: SQLiteRepository,
    *,
    human_review_status: str,
    delivery_status: str,
    external_id: str,
) -> int:
    return repo.save_daily_digest(
        external_id=external_id,
        raw_input={"date": external_id},
        normalized_input={"date": external_id},
        ai_output={"top_highlights": ["h1"]},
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
    _seed_mail_triage(
        repo,
        human_review_status="reviewed_ok",
        delivery_status="pending_draft",
    )
    _seed_mail_triage(
        repo,
        human_review_status="rejected",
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
    updated_both = repo.update_mail_triage_review_status(
        record_id=record_id,
        human_review_status="auto_ok",
        delivery_status="draft_sent",
    )

    assert updated_human["human_review_status"] == "reviewed_ok"
    assert updated_both["human_review_status"] == "auto_ok"
    assert updated_both["delivery_status"] == "draft_sent"


def test_update_mail_triage_review_status_raises_for_invalid_record_id(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=9999, human_review_status="reviewed_ok")


def test_update_mail_triage_review_status_raises_when_no_fields_are_provided(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id)


def test_save_mail_triage_reuses_existing_record_for_same_external_id(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = _seed_mail_triage(
        repo,
        external_id="msg-dup",
        raw_subject="first",
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    second_id = _seed_mail_triage(
        repo,
        external_id="msg-dup",
        raw_subject="second",
        human_review_status="auto_ok",
        delivery_status="stored",
    )

    assert first_id == second_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM mail_triage_results").fetchone()[0]
        row = conn.execute(
            "SELECT raw_input, human_review_status, delivery_status FROM mail_triage_results WHERE id = ?",
            (first_id,),
        ).fetchone()
    assert count == 1
    assert row is not None
    # duplicate save does not overwrite the first row
    assert "first" in row[0]
    assert row[1] == "needs_review"
    assert row[2] == "pending_draft"


def test_save_mail_triage_with_none_external_id_still_inserts(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = _seed_mail_triage(
        repo,
        external_id=None,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    second_id = _seed_mail_triage(
        repo,
        external_id=None,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )

    assert second_id != first_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM mail_triage_results").fetchone()[0]
    assert count == 2


def test_save_mail_triage_with_blank_external_id_treated_as_none(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = _seed_mail_triage(
        repo,
        external_id="   ",
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    second_id = _seed_mail_triage(
        repo,
        external_id="",
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )

    assert second_id != first_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM mail_triage_results").fetchone()[0]
        null_external_id_count = conn.execute(
            "SELECT COUNT(*) FROM mail_triage_results WHERE external_id IS NULL"
        ).fetchone()[0]
    assert count == 2
    assert null_external_id_count == 2


def test_save_daily_digest_with_blank_external_id_treated_as_none(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = _seed_daily_digest(
        repo,
        external_id="   ",
        human_review_status="needs_review",
        delivery_status="stored",
    )
    second_id = _seed_daily_digest(
        repo,
        external_id="",
        human_review_status="reviewed_ok",
        delivery_status="delivered",
    )

    assert second_id != first_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM daily_digests").fetchone()[0]
        null_external_id_count = conn.execute(
            "SELECT COUNT(*) FROM daily_digests WHERE external_id IS NULL"
        ).fetchone()[0]
    assert count == 2
    assert null_external_id_count == 2


def test_save_meeting_summary_with_same_external_id_is_append_only(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = _seed_meeting_summary(
        repo,
        external_id="meeting-dup",
        human_review_status="needs_review",
        delivery_status="stored",
    )
    second_id = _seed_meeting_summary(
        repo,
        external_id="meeting-dup",
        human_review_status="auto_ok",
        delivery_status="stored",
    )

    assert second_id != first_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM meeting_summaries WHERE external_id = 'meeting-dup'").fetchone()[0]
    assert count == 2


def test_list_pending_meeting_summaries_for_review(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    pending_id = _seed_meeting_summary(
        repo,
        external_id="meeting-needs-review",
        human_review_status="needs_review",
        delivery_status="stored",
    )
    _seed_meeting_summary(
        repo,
        external_id="meeting-auto-ok",
        human_review_status="auto_ok",
        delivery_status="stored",
    )
    _seed_meeting_summary(
        repo,
        external_id="meeting-reviewed-ok",
        human_review_status="reviewed_ok",
        delivery_status="stored",
    )
    _seed_meeting_summary(
        repo,
        external_id="meeting-rejected",
        human_review_status="rejected",
        delivery_status="stored",
    )

    records = repo.list_pending_meeting_summaries_for_review()

    assert len(records) == 1
    assert records[0]["id"] == pending_id
    assert records[0]["human_review_status"] == "needs_review"


def test_update_meeting_summary_review_status_updates_fields(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_meeting_summary(
        repo,
        external_id="meeting-update",
        human_review_status="needs_review",
        delivery_status="stored",
    )

    updated_human = repo.update_meeting_summary_review_status(record_id=record_id, human_review_status="reviewed_ok")
    updated_delivery = repo.update_meeting_summary_review_status(record_id=record_id, delivery_status="delivered")
    updated_both = repo.update_meeting_summary_review_status(
        record_id=record_id,
        human_review_status="auto_ok",
        delivery_status="stored",
    )

    assert updated_human["human_review_status"] == "reviewed_ok"
    assert updated_delivery["delivery_status"] == "delivered"
    assert updated_both["human_review_status"] == "auto_ok"
    assert updated_both["delivery_status"] == "stored"


def test_update_meeting_summary_review_status_raises_for_invalid_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_meeting_summary(
        repo,
        external_id="meeting-invalid",
        human_review_status="needs_review",
        delivery_status="stored",
    )

    with pytest.raises(ValueError):
        repo.update_meeting_summary_review_status(record_id=record_id, human_review_status="invalid_status")
    with pytest.raises(ValueError):
        repo.update_meeting_summary_review_status(record_id=record_id, delivery_status="invalid_status")


def test_list_pending_daily_digests_for_review(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    pending_id = _seed_daily_digest(
        repo,
        external_id="2026-04-11",
        human_review_status="needs_review",
        delivery_status="stored",
    )
    _seed_daily_digest(
        repo,
        external_id="2026-04-12",
        human_review_status="auto_ok",
        delivery_status="stored",
    )
    _seed_daily_digest(
        repo,
        external_id="2026-04-13",
        human_review_status="reviewed_ok",
        delivery_status="stored",
    )
    _seed_daily_digest(
        repo,
        external_id="2026-04-14",
        human_review_status="rejected",
        delivery_status="stored",
    )

    records = repo.list_pending_daily_digests_for_review()

    assert len(records) == 1
    assert records[0]["id"] == pending_id
    assert records[0]["human_review_status"] == "needs_review"


def test_update_daily_digest_review_status_updates_fields(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_daily_digest(
        repo,
        external_id="2026-04-15",
        human_review_status="needs_review",
        delivery_status="stored",
    )

    updated_human = repo.update_daily_digest_review_status(record_id=record_id, human_review_status="reviewed_ok")
    updated_delivery = repo.update_daily_digest_review_status(record_id=record_id, delivery_status="delivered")
    updated_both = repo.update_daily_digest_review_status(
        record_id=record_id,
        human_review_status="auto_ok",
        delivery_status="stored",
    )

    assert updated_human["human_review_status"] == "reviewed_ok"
    assert updated_delivery["delivery_status"] == "delivered"
    assert updated_both["human_review_status"] == "auto_ok"
    assert updated_both["delivery_status"] == "stored"


def test_update_daily_digest_review_status_raises_for_invalid_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_daily_digest(
        repo,
        external_id="2026-04-16",
        human_review_status="needs_review",
        delivery_status="stored",
    )

    with pytest.raises(ValueError):
        repo.update_daily_digest_review_status(record_id=record_id, human_review_status="invalid_status")
    with pytest.raises(ValueError):
        repo.update_daily_digest_review_status(record_id=record_id, delivery_status="invalid_status")


def test_save_daily_digest_upserts_by_external_id_and_preserves_created_at(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    first_id = repo.save_daily_digest(
        external_id="2026-04-11",
        raw_input={"date": "2026-04-11", "run": 1},
        normalized_input={"date": "2026-04-11", "run": 1},
        ai_output={"top_highlights": ["v1"]},
        human_review_status="needs_review",
        delivery_status="stored",
    )
    with repo._connect() as conn:
        first_row = conn.execute(
            "SELECT created_at, updated_at FROM daily_digests WHERE id = ?",
            (first_id,),
        ).fetchone()

    second_id = repo.save_daily_digest(
        external_id="2026-04-11",
        raw_input={"date": "2026-04-11", "run": 2},
        normalized_input={"date": "2026-04-11", "run": 2},
        ai_output={"top_highlights": ["v2"]},
        human_review_status="reviewed_ok",
        delivery_status="delivered",
    )

    assert second_id == first_id
    with repo._connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM daily_digests").fetchone()[0]
        row = conn.execute(
            "SELECT raw_input, ai_output, created_at, updated_at, human_review_status, delivery_status FROM daily_digests WHERE id = ?",
            (first_id,),
        ).fetchone()
    assert count == 1
    assert row is not None
    assert "\"run\": 2" in row[0]
    assert "v2" in row[1]
    assert first_row is not None
    assert row[2] == first_row[0]
    assert row[3] >= first_row[1]
    assert row[4] == "reviewed_ok"
    assert row[5] == "delivered"


def test_save_mail_triage_raises_for_invalid_human_review_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        _seed_mail_triage(
            repo,
            human_review_status="invalid_status",
            delivery_status="pending_draft",
        )


def test_save_mail_triage_raises_for_invalid_delivery_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        _seed_mail_triage(
            repo,
            human_review_status="needs_review",
            delivery_status="invalid_status",
        )


def test_update_mail_triage_review_status_raises_for_invalid_human_review_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id, human_review_status="invalid_status")


def test_update_mail_triage_review_status_raises_for_invalid_delivery_status(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id, delivery_status="invalid_status")


def test_save_mail_triage_accepts_all_canonical_human_review_statuses(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    statuses = ["needs_review", "auto_ok", "reviewed_ok", "rejected"]

    for idx, status in enumerate(statuses):
        _seed_mail_triage(
            repo,
            external_id=f"msg-canonical-human-{idx}",
            human_review_status=status,
            delivery_status="stored",
        )

    with repo._connect() as conn:
        rows = conn.execute(
            "SELECT human_review_status FROM mail_triage_results WHERE external_id LIKE 'msg-canonical-human-%' ORDER BY id ASC"
        ).fetchall()
    assert [row[0] for row in rows] == statuses


def test_save_mail_triage_accepts_all_canonical_delivery_statuses(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    statuses = ["not_applicable", "pending_draft", "draft_created", "draft_sent", "stored", "delivered"]

    for idx, status in enumerate(statuses):
        _seed_mail_triage(
            repo,
            external_id=f"msg-canonical-delivery-{idx}",
            human_review_status="needs_review",
            delivery_status=status,
        )

    with repo._connect() as conn:
        rows = conn.execute(
            "SELECT delivery_status FROM mail_triage_results WHERE external_id LIKE 'msg-canonical-delivery-%' ORDER BY id ASC"
        ).fetchall()
    assert [row[0] for row in rows] == statuses


def test_save_mail_triage_rejects_legacy_alias_statuses(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        _seed_mail_triage(
            repo,
            human_review_status="pending",
            delivery_status="stored",
        )
    with pytest.raises(ValueError):
        _seed_mail_triage(
            repo,
            human_review_status="needs_review",
            delivery_status="dry_run_skipped",
        )


def test_update_mail_triage_review_status_rejects_legacy_alias_statuses(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    record_id = _seed_mail_triage(
        repo,
        human_review_status="needs_review",
        delivery_status="pending_draft",
    )
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id, human_review_status="reviewed")
    with pytest.raises(ValueError):
        repo.update_mail_triage_review_status(record_id=record_id, delivery_status="sent")


def test_internal_table_guard_rejects_unknown_table_name(tmp_path) -> None:
    repo = SQLiteRepository(f"sqlite:///{tmp_path}/repo.db")
    with pytest.raises(ValueError):
        repo._list_by_date("unknown_table", "2026-04-11")


def test_canonical_status_vocabularies_and_pending_rule_are_unchanged() -> None:
    assert CANONICAL_HUMAN_REVIEW_STATUSES == {
        "needs_review",
        "auto_ok",
        "reviewed_ok",
        "rejected",
    }
    assert CANONICAL_DELIVERY_STATUSES == {
        "not_applicable",
        "pending_draft",
        "draft_created",
        "draft_sent",
        "stored",
        "delivered",
    }
    assert PENDING_REVIEW_STATUS == "needs_review"
