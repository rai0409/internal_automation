from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from internal_automation.storage.repository import AutomationRepository

TABLE_SCHEMAS = {
    "mail_triage_results": """
        CREATE TABLE IF NOT EXISTS mail_triage_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            external_id TEXT,
            raw_input TEXT NOT NULL,
            normalized_input TEXT NOT NULL,
            ai_output TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            human_review_status TEXT NOT NULL,
            delivery_status TEXT NOT NULL
        );
    """,
    "meeting_summaries": """
        CREATE TABLE IF NOT EXISTS meeting_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            external_id TEXT,
            raw_input TEXT NOT NULL,
            normalized_input TEXT NOT NULL,
            ai_output TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            human_review_status TEXT NOT NULL,
            delivery_status TEXT NOT NULL
        );
    """,
    "daily_digests": """
        CREATE TABLE IF NOT EXISTS daily_digests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            external_id TEXT,
            raw_input TEXT NOT NULL,
            normalized_input TEXT NOT NULL,
            ai_output TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            human_review_status TEXT NOT NULL,
            delivery_status TEXT NOT NULL
        );
    """,
}


class SQLiteRepository(AutomationRepository):
    def __init__(self, database_url: str) -> None:
        self._db_path = _sqlite_path_from_url(database_url)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _initialize(self) -> None:
        with self._connect() as conn:
            for statement in TABLE_SCHEMAS.values():
                conn.execute(statement)
            conn.commit()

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
        return self._insert(
            table="mail_triage_results",
            external_id=external_id,
            raw_input=raw_input,
            normalized_input=normalized_input,
            ai_output=ai_output,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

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
        return self._insert(
            table="meeting_summaries",
            external_id=external_id,
            raw_input=raw_input,
            normalized_input=normalized_input,
            ai_output=ai_output,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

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
        return self._insert(
            table="daily_digests",
            external_id=external_id,
            raw_input=raw_input,
            normalized_input=normalized_input,
            ai_output=ai_output,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

    def list_mail_triage_by_date(self, date_yyyy_mm_dd: str) -> list[dict]:
        return self._list_by_date("mail_triage_results", date_yyyy_mm_dd)

    def list_meeting_summaries_by_date(self, date_yyyy_mm_dd: str) -> list[dict]:
        return self._list_by_date("meeting_summaries", date_yyyy_mm_dd)

    def _insert(
        self,
        *,
        table: str,
        external_id: str | None,
        raw_input: dict,
        normalized_input: dict,
        ai_output: dict,
        human_review_status: str,
        delivery_status: str,
    ) -> int:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            cursor = conn.execute(
                f"""
                INSERT INTO {table}
                (external_id, raw_input, normalized_input, ai_output, created_at, updated_at, human_review_status, delivery_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    external_id,
                    json.dumps(raw_input, ensure_ascii=False),
                    json.dumps(normalized_input, ensure_ascii=False),
                    json.dumps(ai_output, ensure_ascii=False),
                    now,
                    now,
                    human_review_status,
                    delivery_status,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def _list_by_date(self, table: str, date_yyyy_mm_dd: str) -> list[dict]:
        with self._connect() as conn:
            cursor = conn.execute(
                f"""
                SELECT id, external_id, raw_input, normalized_input, ai_output, created_at, updated_at, human_review_status, delivery_status
                FROM {table}
                WHERE substr(created_at, 1, 10) = ?
                ORDER BY created_at ASC
                """,
                (date_yyyy_mm_dd,),
            )
            rows = cursor.fetchall()

        results: list[dict] = []
        for row in rows:
            results.append(
                {
                    "id": row[0],
                    "external_id": row[1],
                    "raw_input": json.loads(row[2]),
                    "normalized_input": json.loads(row[3]),
                    "ai_output": json.loads(row[4]),
                    "created_at": row[5],
                    "updated_at": row[6],
                    "human_review_status": row[7],
                    "delivery_status": row[8],
                }
            )
        return results


def _sqlite_path_from_url(database_url: str) -> Path:
    if not database_url.startswith("sqlite:///"):
        raise ValueError("DATABASE_URL must start with sqlite:///")
    raw = database_url.replace("sqlite:///", "", 1)
    return Path(raw).expanduser().resolve()
