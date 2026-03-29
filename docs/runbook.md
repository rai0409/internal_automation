# Runbook

## 1. Google Cloud 準備

1. Google Cloud Console で project を作成
2. Gmail API / Google Calendar API を有効化
3. OAuth 同意画面を設定（内部利用）
4. OAuth クライアント ID (Desktop app 推奨) を作成
5. ダウンロードした JSON を `credentials/client_secret.json` に配置

## 2. 環境変数

1. `.env.example` を `.env` にコピー
2. 最低限以下を設定
   - `GOOGLE_CLIENT_SECRET_PATH=credentials/client_secret.json`
   - `GOOGLE_TOKEN_PATH=credentials/token.json`
   - `OPENAI_API_KEY=<your key>`
   - `CREWAI_MODEL=<model name>`

## 3. 初回認証

- 初回実行時に `token.json` が無い場合、OAuth フローが起動
- 認証完了後 `credentials/token.json` に token cache が保存される
- token 破損時は `token.json` を削除して再認証

## 4. CLI 実行

```bash
uv sync
uv run python -m internal_automation.main --flow email --max-messages 10 --dry-run
uv run python -m internal_automation.main --flow email --max-messages 10
uv run python -m internal_automation.main --flow meeting --input sample.json
uv run python -m internal_automation.main --flow digest --date 2026-03-26
```

## 5. dry-run と本番 draft 作成の違い

- `--dry-run`:
  - Gmail draft を作成しない
  - triage 結果は SQLite に保存
- dry-run なし:
  - Gmail thread に返信 draft を作成
  - triage と draft 情報を実運用に近い形で検証可能

## 6. トラブルシュート

- `CrewAI runtime requires OPENAI_API_KEY and CREWAI_MODEL`
  - `.env` の `OPENAI_API_KEY` / `CREWAI_MODEL` を設定
- `Google client secret not found`
  - `credentials/client_secret.json` の配置パスを確認
- OAuth でブラウザ認証できない
  - 別端末で認証可能な環境を使うか、ネットワーク制約を確認
- Gmail 取得 0 件
  - `GMAIL_QUERY` を見直し（例: `is:unread newer_than:30d`）
