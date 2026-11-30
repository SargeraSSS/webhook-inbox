# Webhook Inbox WIP

A service for inspecting webhooks. Create an "inbox" and get a URL like
`http://localhost:8000/hook/a8f3k2`. Every request sent to that URL (any
method, any path) is stored and shows up on the inbox page in real time
via SSE.

Features:
- accepts any HTTP request: method, path, query, headers and raw body;
- live page updates without reloading;
- configurable response (status, body, delay) for testing retries;
- HMAC-SHA256 signature verification (`X-Hub-Signature-256`, GitHub-style).

**Stack:** FastAPI, SQLAlchemy 2.0 (async), SQLite, TypeScript, React, pytest.

## Running

```bash
uv sync
uv run fastapi dev src/webhook_inbox/main.py
```

API docs: http://localhost:8000/docs
