# Contributing to SecretGator

Thanks for helping make logs safe to share. This project is small and the rules are simple.

## The most valuable contributions

1. **False positives / false negatives from real logs.** Open an issue with a *minimal* snippet
   (redact anything sensitive yourself first) and what you expected.
2. **Regression samples.** Add a case to `backend/samples/` — but never a real key, token or personal
   data. Use low-entropy placeholders; tests can synthesize realistic-looking tokens at runtime.
3. **New entity types** (usernames, file paths, internal URLs, ...). Include unit tests.
4. **UI / UX** improvements that keep the two-stage safety model intact.

## Development

```bash
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt   # Windows
npm install
npm --prefix frontend install

npm run dev        # backend + vite + electron
pytest backend/tests -q
npm run smoke
```

Requirements:

- Python 3.13, Node.js 20+
- Keep `X-DR-Token` auth on every endpoint except `/api/health`
- `/api/analyze` must never accept raw text — it only takes `redacted_text` and re-scans it
- Do not add network calls to the redaction path

## Commit style

Conventional Commits, English subject ≤ 72 chars, body may be Chinese/English:

```
feat: add IP allow-list for internal ranges
fix: keep MAC address detection from matching timestamps
```

## Pull requests

- One logical change per PR
- `pytest backend/tests -q` and `npm --prefix frontend run build` must pass (CI runs both)
- If you change the redaction pipeline, add a sample + test

## License

By contributing you agree your changes are released under the MIT license.
