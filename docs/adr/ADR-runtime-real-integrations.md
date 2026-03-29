# ADR: Runtime で実連携を先行採用する

- Date: 2026-03-26
- Status: Accepted

## Context

要件は「mock ではなく最小の本番接続で、すぐ使える状態」の実現。
MVP の価値は email triage の実運用開始速度にある。

## Decision

1. Runtime 主経路は Gmail API + Google Calendar API を採用
2. Slack / Teams / Zoom 連携は後続フェーズへ延期
3. 保存先は SQLite を採用
4. fake client / fake executor は test 専用に限定

## Rationale

- Gmail/Calendar は今回の業務フローの必須依存であり、早期に統合リスクを検証する必要がある
- Slack/Teams/Zoom は導入範囲が広く MVP スコープを超える
- SQLite は配布と運用が軽く、MVP の速度に最適
- テストで fake を使うことで deterministic / 高速 / API 非依存を実現

## Consequences

- Runtime は OAuth 設定と API 有効化が前提
- テストは完全オフラインで CI 実行しやすい
- 将来の外部連携追加時は interface を維持して拡張可能
