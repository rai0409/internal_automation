# internal_automation

日本語業務向けの軽量社内自動化 MVP です。主経路は Gmail API / Google Calendar API の本番接続で、テスト時のみ fake client と fake executor を使います。

## 機能

- Gmail unread メールの取得
- メール分類と日本語返信 draft 生成
- 必要時の Calendar 空き予定参照
- triage 結果 / meeting summary / daily digest の SQLite 保存
- CLI 実行

## 前提

- Python 3.11
- [uv](https://docs.astral.sh/uv/)
- Google Cloud OAuth クライアント

## セットアップ

```bash
cp .env.example .env
uv sync
```

`credentials/client_secret.json` を配置し、必要に応じて `credentials/token.json` を初回認証で生成してください。

## 実行例

```bash
uv run python -m internal_automation.main --flow email --max-messages 10 --dry-run
uv run python -m internal_automation.main --flow email --max-messages 10
uv run python -m internal_automation.main --flow meeting --input sample.json
uv run python -m internal_automation.main --flow digest --date 2026-03-26
```

## テスト

```bash
uv run pytest
```

テストは実 API を叩きません。fake Gmail/Calendar client + fake executor を使用します。
