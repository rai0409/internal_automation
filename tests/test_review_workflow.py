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


def _seed_mail_triage(repo: SQLiteRepository, *, human_review_status: str = "needs_review") -> int:
    return repo.save_mail_triage(
        external_id="msg-1",
        raw_input={"subject": "件名"},
        normalized_input={"subject": "件名"},
        ai_output={"category": "inquiry"},
        human_review_status=human_review_status,
        delivery_status="pending_draft",
    )


def test_review_flow_list_pending(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    pending_id = _seed_mail_triage(repo, human_review_status="needs_review")
    _seed_mail_triage(repo, human_review_status="auto_ok")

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
    assert len(output["records"]) == 1
    assert output["records"][0]["id"] == pending_id


def test_review_flow_update_status(monkeypatch, capsys, tmp_path) -> None:
    settings = _settings(tmp_path)
    repo = SQLiteRepository(settings.database_url)
    record_id = _seed_mail_triage(repo, human_review_status="needs_review")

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
    assert output["success"] is True
    assert output["record_id"] == record_id
    assert output["updated_fields"]["human_review_status"] == "auto_ok"
    assert output["updated_fields"]["delivery_status"] == "draft_sent"
    assert pending_records == []
