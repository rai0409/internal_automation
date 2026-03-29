# Architecture

## 概要

`internal_automation` は Gmail / Google Calendar / CrewAI / SQLite を接続した CLI ベースの MVP です。
主経路は本番接続で、実運用を最短で開始できる構成にしています。

## コンポーネント

- Gmail Integration (`integrations/gmail_client.py`)
  - unread message list
  - message detail + 本文正規化
  - thread 紐付け draft 作成
- Calendar Integration (`integrations/gcal_client.py`)
  - primary calendar event 取得
  - busy slot 集約
  - 候補日時生成
  - 仮イベント payload 作成（作成 API は optional）
- Crew Layer (`crews/*`, `llm/*`)
  - `EmailResponseCrew`: category/urgency/reply draft
  - `MeetingSummaryCrew`: summary/decisions/action_items/open_questions
  - `DailyDigestCrew`: top highlights / pending / priorities
  - runtime: `CrewAIExecutor`
  - test: `FakeExecutor`
- Storage Layer (`storage/sqlite_repository.py`)
  - `mail_triage_results`
  - `meeting_summaries`
  - `daily_digests`
- Flows (`flows/*`)
  - email triage flow を中心に、meeting/digest を同設計で最小追加

## runtime と test の境界

- Runtime:
  - `GoogleGmailClient` / `GoogleCalendarClient` / `CrewAIExecutor`
  - 実 API を直接利用
- Test:
  - `FakeGmailClient` / `FakeCalendarClient` / `FakeExecutor`
  - API 非依存で deterministic

Flow は interface 越しに依存し、実装差し替えで境界を維持しています。

## mock 主経路にしない理由

- 目的が「最速で使える運用 MVP」のため、Gmail/Calendar 接続の実装リスクを初期で顕在化する必要がある
- 本番 API の認証・payload 差分・運用制約は mock で代替できない
- テストは fake に分離し、再現性と速度を確保する
