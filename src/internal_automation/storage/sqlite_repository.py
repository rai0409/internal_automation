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

# Status semantics are intentionally explicit and shared across tables:
# - human_review_status answers "is human approval still required?"
# - delivery_status answers "what is the delivery progression state?"
# These are orthogonal dimensions and must not be conflated.
# Dry-run details belong to flow/audit payloads, not to status vocabulary.
CANONICAL_HUMAN_REVIEW_STATUSES = frozenset(
    {
        # Human review is still required.
        "needs_review",
        # System judged the item safe without human review.
        "auto_ok",
        # Human explicitly reviewed and approved.
        "reviewed_ok",
        # Human explicitly rejected / did not approve.
        "rejected",
    }
)
CANONICAL_DELIVERY_STATUSES = frozenset(
    {
        # No delivery action is relevant for this state/record.
        "not_applicable",
        # Delivery preparation is expected, but no draft exists yet.
        "pending_draft",
        # A draft exists but has not been sent.
        "draft_created",
        # A draft/outbound message has been sent.
        "draft_sent",
        # Persisted only; no delivery action has occurred yet.
        "stored",
        # Final delivery has completed for the applicable workflow.
        "delivered",
    }
)
# Pending review semantics are exact and intentionally narrow.
PENDING_REVIEW_STATUS = "needs_review"
ALLOWED_TABLES = frozenset(TABLE_SCHEMAS.keys())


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
        external_id = _normalize_external_id(external_id)
        human_review_status = _normalize_and_validate_human_review_status(human_review_status)
        delivery_status = _normalize_and_validate_delivery_status(delivery_status)
        if external_id is not None:
            # mail_triage_results: idempotent by external_id (reuse existing row, no overwrite).
            existing_id = self._find_id_by_external_id(table="mail_triage_results", external_id=external_id)
            if existing_id is not None:
                return existing_id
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
        external_id = _normalize_external_id(external_id)
        human_review_status = _normalize_and_validate_human_review_status(human_review_status)
        delivery_status = _normalize_and_validate_delivery_status(delivery_status)
        # meeting_summaries: append-only even when external_id matches.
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
        external_id = _normalize_external_id(external_id)
        human_review_status = _normalize_and_validate_human_review_status(human_review_status)
        delivery_status = _normalize_and_validate_delivery_status(delivery_status)
        if external_id is not None:
            # daily_digests: upsert by external_id (update existing row, preserve id/created_at).
            existing_id = self._find_id_by_external_id(table="daily_digests", external_id=external_id)
            if existing_id is not None:
                return self._update_daily_digest_existing_row(
                    record_id=existing_id,
                    raw_input=raw_input,
                    normalized_input=normalized_input,
                    ai_output=ai_output,
                    human_review_status=human_review_status,
                    delivery_status=delivery_status,
                )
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

    def list_pending_mail_triage_for_review(self) -> list[dict]:
        return self._list_pending_for_review("mail_triage_results")

    def list_pending_meeting_summaries_for_review(self) -> list[dict]:
        return self._list_pending_for_review("meeting_summaries")

    def list_pending_daily_digests_for_review(self) -> list[dict]:
        return self._list_pending_for_review("daily_digests")

    def update_mail_triage_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        return self._update_review_status(
            table="mail_triage_results",
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

    def update_meeting_summary_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        return self._update_review_status(
            table="meeting_summaries",
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

    def update_daily_digest_review_status(
        self,
        *,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        return self._update_review_status(
            table="daily_digests",
            record_id=record_id,
            human_review_status=human_review_status,
            delivery_status=delivery_status,
        )

    def _list_pending_for_review(self, table: str) -> list[dict]:
        _validate_table_name(table)
        with self._connect() as conn:
            cursor = conn.execute(
                f"""
                SELECT id, external_id, created_at, human_review_status, delivery_status
                FROM {table}
                WHERE human_review_status = ?
                ORDER BY created_at ASC
                """,
                (PENDING_REVIEW_STATUS,),
            )
            rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "external_id": row[1],
                "created_at": row[2],
                "human_review_status": row[3],
                "delivery_status": row[4],
            }
            for row in rows
        ]

    def _update_review_status(
        self,
        *,
        table: str,
        record_id: int,
        human_review_status: str | None = None,
        delivery_status: str | None = None,
    ) -> dict:
        _validate_table_name(table)
        if human_review_status is None and delivery_status is None:
            raise ValueError("Either human_review_status or delivery_status must be provided")
        if human_review_status is not None:
            human_review_status = _normalize_and_validate_human_review_status(human_review_status)
        if delivery_status is not None:
            delivery_status = _normalize_and_validate_delivery_status(delivery_status)

        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            existing = conn.execute(
                f"""
                SELECT id, human_review_status, delivery_status
                FROM {table}
                WHERE id = ?
                """,
                (record_id,),
            ).fetchone()
            if existing is None:
                raise ValueError(f"{table} record not found: id={record_id}")

            fields: list[str] = []
            values: list[object] = []
            if human_review_status is not None:
                fields.append("human_review_status = ?")
                values.append(human_review_status)
            if delivery_status is not None:
                fields.append("delivery_status = ?")
                values.append(delivery_status)
            fields.append("updated_at = ?")
            values.append(now)
            values.append(record_id)

            conn.execute(
                f"""
                UPDATE {table}
                SET {", ".join(fields)}
                WHERE id = ?
                """,
                values,
            )
            conn.commit()

            updated = conn.execute(
                f"""
                SELECT human_review_status, delivery_status
                FROM {table}
                WHERE id = ?
                """,
                (record_id,),
            ).fetchone()

        if updated is None:
            raise ValueError(f"{table} record not found after update: id={record_id}")
        return {
            "human_review_status": updated[0],
            "delivery_status": updated[1],
        }

    def _find_id_by_external_id(self, *, table: str, external_id: str) -> int | None:
        _validate_table_name(table)
        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT id
                FROM {table}
                WHERE external_id = ?
                ORDER BY id ASC
                LIMIT 1
                """,
                (external_id,),
            ).fetchone()
        if row is None:
            return None
        return int(row[0])

    def _update_daily_digest_existing_row(
        self,
        *,
        record_id: int,
        raw_input: dict,
        normalized_input: dict,
        ai_output: dict,
        human_review_status: str,
        delivery_status: str,
    ) -> int:
        # Persistence behavior (upsert) does not alter status semantics themselves.
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT id
                FROM daily_digests
                WHERE id = ?
                """,
                (record_id,),
            ).fetchone()
            if existing is None:
                raise ValueError(f"daily_digests record not found: id={record_id}")

            conn.execute(
                """
                UPDATE daily_digests
                SET raw_input = ?,
                    normalized_input = ?,
                    ai_output = ?,
                    updated_at = ?,
                    human_review_status = ?,
                    delivery_status = ?
                WHERE id = ?
                """,
                (
                    json.dumps(raw_input, ensure_ascii=False),
                    json.dumps(normalized_input, ensure_ascii=False),
                    json.dumps(ai_output, ensure_ascii=False),
                    now,
                    human_review_status,
                    delivery_status,
                    record_id,
                ),
            )
            conn.commit()
        return record_id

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
        _validate_table_name(table)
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
        _validate_table_name(table)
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


def _normalize_and_validate_human_review_status(status: str) -> str:
    if status not in CANONICAL_HUMAN_REVIEW_STATUSES:
        allowed = ", ".join(sorted(CANONICAL_HUMAN_REVIEW_STATUSES))
        raise ValueError(f"Invalid human_review_status: {status!r}. Allowed values: {allowed}")
    return status


def _normalize_and_validate_delivery_status(status: str) -> str:
    if status not in CANONICAL_DELIVERY_STATUSES:
        allowed = ", ".join(sorted(CANONICAL_DELIVERY_STATUSES))
        raise ValueError(f"Invalid delivery_status: {status!r}. Allowed values: {allowed}")
    return status


def _normalize_external_id(external_id: str | None) -> str | None:
    if external_id is None:
        return None
    normalized = external_id.strip()
    if normalized == "":
        return None
    return normalized


def _validate_table_name(table: str) -> None:
    if table not in ALLOWED_TABLES:
        allowed = ", ".join(sorted(ALLOWED_TABLES))
        raise ValueError(f"Unsupported table name: {table!r}. Allowed values: {allowed}")
