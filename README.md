# SecretGator

[![GitHub stars](https://img.shields.io/github/stars/Wyh-4/secretgator?style=social)](https://github.com/Wyh-4/secretgator/stargazers)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6)](https://github.com/Wyh-4/secretgator/releases)
[![Release](https://img.shields.io/github/v/release/Wyh-4/secretgator)](https://github.com/Wyh-4/secretgator/releases)
[![CI](https://github.com/Wyh-4/secretgator/actions/workflows/ci.yml/badge.svg)](https://github.com/Wyh-4/secretgator/actions/workflows/ci.yml)

> **Feed the gator, not the cloud.**
> Redact secrets locally, *then* send the safe text to your LLM.

[English](./README.md) · [简体中文](./README.zh.md)

### ⬇ [Download for Windows](https://github.com/Wyh-4/secretgator/releases/latest) · [Portable build](https://github.com/Wyh-4/secretgator/releases/latest) · [中文说明](README.zh.md)

**First-run steps (v0.3.0)**

- **macOS (arm64, unsigned):** [SecretGator-0.3.0-arm64.dmg](https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-arm64.dmg); if blocked by Gatekeeper, run `xattr -cr /Applications/SecretGator.app`.
- **Linux:** [AppImage](https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-x86_64.AppImage) or [.deb](https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-amd64.deb); run `chmod +x SecretGator-0.3.0-x86_64.AppImage && ./SecretGator-0.3.0-x86_64.AppImage` (or install the `.deb`).
- **Windows:** [Setup](https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator.Setup.0.3.0.exe) or [portable](https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-portable.exe); if SmartScreen appears, choose **More info → Run anyway**.

![SecretGator in action: paste a log, secrets become typed placeholders](docs/screenshots/demo.gif)

SecretGator is a local-first desktop app for one very common, very risky moment: you want to paste an
error log into a cloud LLM, but the log contains an API key, an internal IP, a database password or a
customer's phone number.

It replaces those values with typed placeholders (`<API_KEY_1>`, `<IP_ADDRESS_1>`, …) **on your machine,
with no network access**, shows you exactly what changed, and only then — if you explicitly click
analyze — sends the sanitized text to the model **you** configured with **your own** API key.

- 🔌 **Offline by design** — redaction runs 100% locally; unplug the network and it still works.
- 📷 **Paste a screenshot** — a built-in OCR engine (PP-OCRv4, bundled models, no download) turns an image
  into an editable draft, so you can redact a screenshot of a log without retyping it.
- ✨ **A deliberate 1.7 s startup** — a smooth splash shows while the local engine boots, then hands over to the window.
- 🧠 **LLM-friendly output** — placeholders keep type and identity (`<IP_ADDRESS_1>` is always the same
  host), so the model still understands the incident.
- 🔑 **BYOK, no middleman** — you bring the base URL, model and key; nothing is proxied through a server.
- 🖥️ **Zero setup** — a signed-out-of-the-box Windows installer; no Python/Node/Docker on the user side.

## Why it exists

Sending a stack trace to GPT/Claude is normal engineering life. Sending the stack trace **with
`sk-proj-…`, `postgresql://root:p@ss@10.0.0.12/prod` and a customer's ID card in it** is a data breach.
Existing tools are either SaaS (your data leaves anyway), library-level (not usable by non-developers),
or redact blindly to `***` (destroying the context the model needs).

SecretGator is the missing last step before "copy → paste into ChatGPT".

## Mirrors for mainland China

If `github.com` is blocked or slow:

- **Docs** — [简体中文](https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.zh.md) ·
  [HOW-IT-WORKS](https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/docs/HOW-IT-WORKS.md) (jsDelivr)
- **Landing page** — <https://wyh-4.github.io/secretgator/>
- **Downloads** (v0.3.0, via ghproxy — swap `ghproxy.net` for `gh-proxy.com` if one is down):
  - Windows: [Setup](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator.Setup.0.3.0.exe) · [portable](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-portable.exe)
  - Linux: [AppImage](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-x86_64.AppImage) · [.deb](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-amd64.deb)
  - macOS (Apple Silicon): [dmg](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.3.0/SecretGator-0.3.0-arm64.dmg)
- **Repo JSON (anonymous API)** — <https://api.github.com/repos/Wyh-4/secretgator>

## What it catches

| Group | Types |
|---|---|
| Credentials | `API_KEY` (OpenAI/AWS/GitHub/Slack/Google/Stripe/generic assignments), `PRIVATE_KEY` (PEM), `JWT`, `CONNECTION_STRING` (mysql/postgres/mongo/redis/jdbc/password=/密码：), `INTERNAL_HOST` (`*.internal`, `*.corp`, …) |
| Network & devices | `IP_ADDRESS` (IPv4 + IPv6), `MAC_ADDRESS` |
| Personal | `EMAIL`, `PHONE_NUMBER`, `ID_CARD` (checksum-validated), `BANK_CARD` (Luhn), `WECHAT`, `QQ`, `BIRTH_DATE`, `AGE` |
| Soft privacy (dictionary + cue rules) | `PERSON` (Chinese surnames, resume-style names, `WANG Yuhan`), `ORGANIZATION` (`…有限公司`, `…大学`, `院系：`), `LOCATION` (`地址：`, gazetteer), `MAJOR`, `CERTIFICATE`, `STUDENT_ID` |
| False-positive guards | `v1.2.3`, `version 1.2.3.4`, `12:30:45`, `2024-01-02`, `39.9042,116.4074`, order numbers, timestamps, UUIDs are **not** touched |

Real-world check on a 7,036-character resume: **64 redactions in ~10 ms**, zero leftovers for name,
phone, email, WeChat, QQ, birth date, age, student ID, certificate numbers, school, college, major and
hometown — while version strings, timestamps, coordinates and order numbers survived.

## Images and OCR (new in 0.2.0)

Paste an image with `Ctrl+V` (or drop it on the left panel) and SecretGator runs **local OCR**:

- engine: RapidOCR / PP-OCRv4, models bundled in the installer, **no network, no model download**
- preprocessing: dark screenshots are inverted, scaled to 1600 px, grayscaled — this matters a lot for
  dark-themed terminals and this app's own UI
- output: an **editable draft** inserted into the left panel, with a clear "verify before redacting" banner

**Honest accuracy:** OCR is never 100%. On clean, white-background text we measured near-perfect results
(including `数据库` and `版本`), but confusions such as `l` ↔ `I` can still appear. That is exactly why the
result is an editable draft, not an auto-submit: the human review step is the "100%" part. Every OCR run
also shows the engine and elapsed time in the banner.

The OCR path never touches the network; the image is processed in memory/on disk locally and deleted
after recognition.

## How it works

```
paste log ──► regex layer ──► soft-privacy layer ──► placeholder map ──► safe text
               (secrets)      (names/orgs/places)      (<TYPE_N>, stable)      │
                                                                              ▼
                                                              你确认后才可点「AI 智能分析」
                                                                              │
                                                                              ▼
                                                    one-shot /api/analyze → your OpenAI-compatible API
                                                    (server re-scans for secrets; 400 if found)
```

- **Two physically separated stages.** `/api/redact` accepts raw text and never talks to the network;
  `/api/analyze` accepts only already-redacted text, and re-scans it server-side as a last gate.
- **Regex first, then soft privacy.** Dangerous secrets are removed before any dictionary scanning.
- **Stable numbering.** The same value maps to the same placeholder everywhere in the document; each
  type has its own counter, so `<IP_ADDRESS_1>` and `<PERSON_1>` never collide.
- **Mapping stays local.** Entities are returned to the UI for highlighting/restoring and never leave
  the machine; the mapping table lives in memory for the session only.

**Want the full, auditable explanation?** → [`docs/HOW-IT-WORKS.md`](docs/HOW-IT-WORKS.md) walks through the pipeline internals, the false-positive guards, the two-stage gate, the local API hardening, and exactly how to verify each claim yourself in five minutes — including an honest list of what it does *not* protect against.

## Architecture

| Layer | Stack | Responsibility |
|---|---|---|
| UI | React 18 + Vite + TypeScript + Tailwind, dark frameless window | split view, highlights, status light, mapping table, SSE stream |
| Shell | Electron 33 + electron-builder | frameless window, silently spawns the backend, random localhost port + one-time token, kills the process tree on exit |
| Core | Python 3.13 + FastAPI/uvicorn, PyInstaller single-file | regex + soft-privacy pipeline, config/DPAPI, BYOK streaming client |
| Packaging | PyInstaller `--onefile`, electron-builder NSIS + portable | 21 MB backend, ~99 MB installer, ~2.3 s to first window |

The three layers speak only over `http://127.0.0.1:<random-port>` with an `X-DR-Token` header.
The backend never listens on a public interface, and no telemetry or update check exists.

## Quick start

### Option A — installer (Windows 10/11 x64)

Download `SecretGator Setup <version>.exe` from Releases, run it, done.
The build is currently **unsigned**, so SmartScreen may warn once: *More info → Run anyway*.
Install to an English-only path (the Electron runtime cannot start from some non-ASCII/blocked paths).

### Option B — from source

```powershell
git clone https://github.com/Wyh-4/secretgator.git
cd secretgator

python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

npm install
npm --prefix frontend install

npm run dev        # backend (8765) + Vite (5173) + Electron window
npm run smoke      # 13 backend contract checks
npm test           # placeholders, false-positive guards, resume regressions (76 tests)
```

Build artifacts:

```powershell
npm run build:web       # frontend/dist
npm run build:backend   # backend/dist/secretgator-backend.exe (PyInstaller onefile)
npm run dist:win        # dist_electron/SecretGator Setup <version>.exe + portable
```

> **Environment note:** build and run from a normal ASCII path. On some hardened machines, executables
> launched from certain directories are blocked by policy — that is an OS restriction, not a bug.

## API at a glance

| Method | Path | Network | Purpose |
|---|---|---|---|
| GET | `/api/health` | no | liveness for the Electron splash gate (no token) |
| POST | `/api/redact` | **no** | `{text, options}` → `{redacted_text, entities, spans, stats}` |
| POST | `/api/ocr` | **no** | `{image: dataURL}` → `{text, lines, engine, elapsed_ms}`（本地 OCR） |
| POST | `/api/analyze` | yes (your key) | `{redacted_text}` → SSE `start/delta/done/error` |
| GET/PUT | `/api/config` | no | base URL / model / masked key status |
| POST | `/api/config/test` | yes | connectivity check with readable Chinese errors |

All endpoints except `/api/health` require `X-DR-Token`; the token is generated per launch and handed
to the renderer over IPC, never written to logs.

## Security model

1. **Loopback only.** Random port on `127.0.0.1`, no public bind, no port forwarding.
2. **One-time token.** `secrets.token_hex(32)` per launch; not persisted.
3. **Secrets at rest.** Windows DPAPI (`CryptProtectData`) encrypts the API key in
   `%APPDATA%\SecretGator\config.json`; `GET /api/config` only returns `key_hint`.
4. **No content logging.** `access_log=False`; the Electron log masks tokens and never logs payloads.
5. **Two-stage gate.** `/api/analyze` rejects text containing strong-format secrets with HTTP 400.
6. **Hardened renderer.** `contextIsolation`, `nodeIntegration:false`, `will-navigate` blocked,
   `window.open` denied, no remote module.

## Measured on this machine

| Metric | Value |
|---|---|
| Backend handshake (PyInstaller exe → ready) | ≈ 1.0 s |
| Double-click → window visible | ≈ 2.3 s |
| Redaction, 678-char log | 2–7 ms |
| Redaction, 7,036-char resume (64 hits) | ≈ 10 ms |
| Installer / backend exe | 98.8 MB / 21.0 MB |
| Tests | 76 pytest + 13 smoke, green |

## Limitations & roadmap

- Soft privacy is **dictionary + cue rules**, not a learned NER model: rare names or organizations
  without a suffix may be missed. Precision is prioritized over recall; `enable_ner=false` disables it.
- **Windows only** for now (NSIS + portable). macOS needs signing/notarization.
- **Unsigned build** → SmartScreen prompt on first run.
- Single text block (≤ 200,000 chars); no batch files, directory scans or DB connections yet.
- OCR is a local draft: no OCR engine is 100% accurate, so always review the inserted text before redacting.

Planned: custom dictionary / allow-list, batch mode, macOS build, signed releases, more entity types
(usernames, file paths, internal URLs) and a "paranoid mode" that also masks project/award names.

## Known gaps — help us map unknown secret types

SecretGator currently ships **21 entity types** with validators (see the table above), but real-world logs
keep producing secret formats nobody has written a rule for yet: proprietary tokens, internal IDs, signed
URLs, hardware identifiers, tenant secrets, one-off "password is the next field" conventions. We would
rather collect real shapes than guess regexes blindly — a wrong regex either misses a secret or redacts
half a log.

**If you have seen such a value (with the real content replaced by a fake one), open an issue with:**

1. the **shape** — e.g. `acme_sk_[A-Za-z0-9]{32}` or `X-Tenant-Secret: <uuid>`
2. **where** it appears (log line / config key / header / resume field)
3. a **redacted example** and, if possible, a **negative example** that must *not* be redacted
4. whether a checksum/prefix can validate it (prefixes like `sk-`, fixed length, base64 padding…)

We will add the rule to `backend/app/redactor/regex_layer.py`, a validator to `validators.py` when
possible, and a regression case to `backend/tests/`. This is an intentionally open-ended task — see
[#4](https://github.com/Wyh-4/secretgator/issues/4) for the running list.

## FAQ

**Does it work offline?**
Yes. Redaction (regex layer, soft-privacy layer, dictionaries) and local OCR run on your machine with no network calls. The network is only used when you click "AI analysis" with an API key set, and then only the already-redacted text is sent.

**Where is my API key stored?**
On Windows the key is encrypted with DPAPI (`CryptProtectData`) in `%APPDATA%\SecretGator\config.json`, and the API only returns a `key_hint`. Where DPAPI isn't available, the key is stored in plaintext in the local config file and `GET /api/config` reports `encrypted: false`.

**Can I use Ollama or another OpenAI-compatible endpoint?**
Yes. You set the Base URL, model and API key yourself, and the analyzer speaks the OpenAI-compatible protocol. Ollama exposes an OpenAI-compatible API under `/v1`, but this project has not tested that setup specifically, so open an issue if it doesn't work.

**Why is the installer about 99 MB?**
The NSIS installer contains Electron (Chromium + Node) and the Python backend (about 21 MB as a single-file exe). The backend bundles the OCR models and onnxruntime, so the OCR works fully offline.

**Is OCR 100% accurate?**
No. OCR output is an editable draft. Always review the inserted text before you redact or share it.

## Contributing

Issues and PRs are welcome — especially **new regression samples** (`backend/samples/`), false-positive
reports from real logs (please redact them yourself 🙂), and additional entity types.
Run `npm run smoke` and `pytest` before opening a PR.

## License

MIT © 2026 Wyh-4
