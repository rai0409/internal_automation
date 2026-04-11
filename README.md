# internal_automation (Current Behavior)

Gmail / Calendar / 会議議事録を対象に、3つの flow を CLI で実行する Python プロジェクトです。  
本 README は「現行実装の契約」を説明します。

## Current Execution Units

- `email`
- `meeting`
- `digest`

`src/internal_automation/main.py` の `--flow` で上記 3 種類を実行します。

## Quick Start

```bash
cd /home/rai/internal_automation
uv sync
uv run pytest
```

flow 実行例:

```bash
# email (dry-run: draft は作成しない)
uv run python -m internal_automation.main --flow email --dry-run --max-messages 10

# meeting (--input は MeetingSummaryInput 1件の JSON)
uv run python -m internal_automation.main --flow meeting --input sample.json

# digest (対象日を明示)
uv run python -m internal_automation.main --flow digest --date 2026-04-09
```

## Storage (SQLite)

`DATABASE_URL`（例: `sqlite:///./internal_automation.db`）で指定した SQLite に保存します。  
保存テーブル:

- `mail_triage_results`
- `meeting_summaries`
- `daily_digests`

各テーブルの保存レコードには共通で以下の状態項目があります。

- `human_review_status`
- `delivery_status`

## Flow Contracts (Current)

### 1) Email Flow

対象: unread メールを取得して処理（`GMAIL_QUERY` と `max_messages` に従う）。

現行動作:

- `--dry-run` では reply draft を作成しない
- 非 dry-run では reply draft を作成しうる
- `suggested_calendar_check=true` の場合、候補日時計算が走りうる
- `calendar_candidate_slots` は最終出力に list で含まれる（空 list を含む）
- `booking_change_cancel` / `scheduling_request` / `urgency=high` / `suggested_calendar_check=true` で `needs_human_review=true` を強制

最終 triage 出力（主なキー）:

- `category`, `urgency`, `reply_draft`, `confidence`, `needs_human_review`
- `extracted_booking_date`, `extracted_customer_name`, `extracted_request_type`
- `suggested_calendar_check`, `calendar_candidate_slots`
- `audit`（`draft_allowed`, `draft_created`, `draft_skipped_by_dry_run`）

### 2) Meeting Flow

`--input` で受けた `MeetingSummaryInput` 1件を処理し、以下を保存します。

- `summary`
- `decisions`
- `action_items`
- `open_questions`

### 3) Digest Flow

対象日（`--date`）単位で、保存済み `triaged emails` と `meeting summaries` を集約します。

現行出力の意味:

- `date`, `top_highlights`, `carry_over` は安定キー
- `important_actions` は現行の汎用 action フィールド（本線）
- `next_day_priorities` は翌日優先事項
- `important_email_actions` と `important_meeting_actions` は backward-compatible / provisional alias
  - 現行実装では `important_email_actions` は `pending_items` 由来
  - `important_meeting_actions` は `next_day_priorities` 由来
- `open_questions` は保存済み meeting summaries から deterministic に集約（重複除去）
- `carry_over` は `booking_changes` ベースで構成

## Environment Variables (`.env.example`)

主要項目:

- `APP_ENV`, `LOG_LEVEL`: 実行環境・ログレベル
- `DATABASE_URL`: SQLite 接続先
- `GOOGLE_CLIENT_SECRET_PATH`, `GOOGLE_TOKEN_PATH`: Google OAuth クレデンシャル/トークンのローカルパス
- `GMAIL_USER_ID`, `GMAIL_QUERY`: Gmail 取得対象
- `GCAL_CALENDAR_ID`: 参照カレンダー
- `ANTHROPIC_API_KEY`, `CREWAI_MODEL`: LLM 実行設定
- `DEFAULT_TIMEZONE`: 日時解釈のタイムゾーン
- `EMAIL_MAX_CANDIDATE_SLOTS`: 候補日時の最大件数

運用注意:

- OAuth credential / token はローカル管理し、Git に含めない
- `.env` に秘密情報を保存する場合はリポジトリ外部流出を防ぐ

## License

This repository is source-available for personal study, research, and evaluation.  
Commercial use requires prior written permission and a separate paid license.  
See `LICENSE` for details.
