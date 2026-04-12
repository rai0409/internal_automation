from __future__ import annotations

import json

from internal_automation.config import Settings
from internal_automation.main import main
from internal_automation.storage.sqlite_repository import SQLiteRepository


def _settings(tmp_path) -> Settings:
    return Settings.model_validate(
        {
            "APP_ENV": "test",
            "LOG_LEVEL": "INFO",
            "DATABASE_URL": f"sqlite:///{tmp_path}/review.db",
            "GOOGLE_CLIENT_SECRET_PATH": "credentials/client_secret.json",
            "GOOGLE_TOKEN_PATH": "credentials/token.json",
            "GMAIL_USER_ID": "me",
            "GMAIL_QUERY": "is:unread",
            "GCAL_CALENDAR_ID": "primary",
            "DEFAULT_TIMEZONE": "Asia/Tokyo",
            "EMAIL_MAX_CANDIDATE_SLOTS": 2,
        }
    )


def _seed_mail_triage(
    repo: SQLiteRepository,
    *,
    external_id: str,
    human_review_status: str = "needs_review",
) -> int:
    return repo.save_mail_triage(
        external_id=external_id,
        raw_input={"subject": "件名"},
        normalized_input={"subject": "件名"},
        ai_output={"category": "inquiry"},
        human_review_status=human_review_status,
        delivery_status="pending_draft",
    )


def _seed_meeting_summary(
    repo: SQLiteRepository,
    *,
    external_id: str,
    human_review_status: str = "needs_review",
) -> int:
    return repo.save_meeting_summary(
        external_id=external_id,
        raw_input={"title": "週次"},
        normalized_input={"title": "週次"},
        ai_output={"summary": "要約"},
        human_review_status=human_review_status,
        delivery_status="stored",
    )


def _seed_daily_digest(
    repo: SQLiteRepository,
    *,
    external_id: str,
    human_review_status: str = "needs_review",
) -> int:
    return repo.save_daily_digest(
        external_id=external_id,
        raw_input={"date": external_id},
        normalized_input={"date": external_id},
        ai_output={"top_highlights": ["h1"]},
        human_review_status=human_review_status,
        delivery_status="stored",
    )


def test_review_flow_list_pending(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    pending_id = _seed_mail_triage(repo, external_id="msg-pending", human_review_status="needs_review")
    _seed_mail_triage(repo, external_id="msg-auto-ok", human_review_status="auto_ok")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        ["prog", "--flow", "review", "--action", "list-pending"],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "list-pending"
    assert output["target"] == "mail"
    assert output["pending_count"] == 1
    assert len(output["records"]) == 1
    assert output["records"][0]["id"] == pending_id
    assert list(output["records"][0].keys()) == [
        "id",
        "external_id",
        "human_review_status",
        "delivery_status",
        "created_at",
    ]


def test_review_flow_update_status(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    record_id = _seed_mail_triage(repo, external_id="msg-update", human_review_status="needs_review")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--flow",
            "review",
            "--action",
            "update-status",
            "--record-id",
            str(record_id),
            "--human-review-status",
            "auto_ok",
            "--delivery-status",
            "draft_sent",
        ],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)
    pending_records = repo.list_pending_mail_triage_for_review()

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "update-status"
    assert output["target"] == "mail"
    assert output["success"] is True
    assert output["record_id"] == record_id
    assert output["updated_fields"]["human_review_status"] == "auto_ok"
    assert output["updated_fields"]["delivery_status"] == "draft_sent"
    assert pending_records == []


def test_review_flow_list_pending_for_meeting_target(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    pending_id = _seed_meeting_summary(repo, external_id="meeting-pending", human_review_status="needs_review")
    _seed_meeting_summary(repo, external_id="meeting-auto-ok", human_review_status="auto_ok")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        ["prog", "--flow", "review", "--target", "meeting", "--action", "list-pending"],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "list-pending"
    assert output["target"] == "meeting"
    assert output["pending_count"] == 1
    assert len(output["records"]) == 1
    assert output["records"][0]["id"] == pending_id


def test_review_flow_update_status_for_meeting_target(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    record_id = _seed_meeting_summary(repo, external_id="meeting-update", human_review_status="needs_review")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--flow",
            "review",
            "--target",
            "meeting",
            "--action",
            "update-status",
            "--record-id",
            str(record_id),
            "--human-review-status",
            "reviewed_ok",
        ],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)
    pending_records = repo.list_pending_meeting_summaries_for_review()

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "update-status"
    assert output["target"] == "meeting"
    assert output["success"] is True
    assert output["record_id"] == record_id
    assert output["updated_fields"]["human_review_status"] == "reviewed_ok"
    assert pending_records == []


def test_review_flow_list_pending_for_digest_target(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    pending_id = _seed_daily_digest(repo, external_id="2026-04-11", human_review_status="needs_review")
    _seed_daily_digest(repo, external_id="2026-04-12", human_review_status="auto_ok")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        ["prog", "--flow", "review", "--target", "digest", "--action", "list-pending"],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "list-pending"
    assert output["target"] == "digest"
    assert output["pending_count"] == 1
    assert len(output["records"]) == 1
    assert output["records"][0]["id"] == pending_id


def test_review_flow_update_status_for_digest_target(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    record_id = _seed_daily_digest(repo, external_id="2026-04-13", human_review_status="needs_review")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--flow",
            "review",
            "--target",
            "digest",
            "--action",
            "update-status",
            "--record-id",
            str(record_id),
            "--delivery-status",
            "delivered",
        ],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)
    pending_records = repo.list_pending_daily_digests_for_review()

    assert exit_code == 0
    assert output["flow"] == "review"
    assert output["action"] == "update-status"
    assert output["target"] == "digest"
    assert output["success"] is True
    assert output["record_id"] == record_id
    assert output["updated_fields"]["delivery_status"] == "delivered"
    assert len(pending_records) == 1
    assert pending_records[0]["id"] == record_id
    assert pending_records[0]["human_review_status"] == "needs_review"
    assert pending_records[0]["delivery_status"] == "delivered"


def test_review_flow_update_status_invalid_human_review_status_message(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    record_id = _seed_mail_triage(repo, external_id="msg-invalid-status", human_review_status="needs_review")

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--flow",
            "review",
            "--action",
            "update-status",
            "--target",
            "mail",
            "--record-id",
            str(record_id),
            "--human-review-status",
            "bad_status",
        ],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert (
        output["error"]
        == "Invalid value for --human-review-status: 'bad_status'. Allowed values: auto_ok, needs_review, rejected, reviewed_ok."
    )


def test_review_flow_update_status_missing_record_message(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)

    monkeypatch.setattr("internal_automation.main.get_settings", lambda: settings)
    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--flow",
            "review",
            "--action",
            "update-status",
            "--target",
            "mail",
            "--record-id",
            "9999",
            "--delivery-status",
            "draft_sent",
        ],
    )

    exit_code = main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert output["error"] == "Review record not found for target='mail' and --record-id=9999."
