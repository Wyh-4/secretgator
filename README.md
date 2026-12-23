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
- 📄 **Upload a document** — drop in a **PDF, Word (.docx), TXT or Markdown** file; text is extracted locally
  (scanned PDF pages are OCR'd) and lands in the editor as a reviewable draft.
- ✨ **A deliberate 1.7 s startup** — a smooth splash shows while the local engine boots, then hands over to the window.
- 🧠 **LLM-friendly output** — placeholders keep type and identity (`<IP_ADDRESS_1>` is always the same
  host), so the model still understands the incident.
- 🔑 **BYOK, no middleman** — you bring the base URL, model and key; nothing is proxied through a server.
- 🖥️ **Zero setup** — a signed-out-of-the-box Windows installer; no Python/Node/Docker on the user side.

## Linux desktop (verified on Ubuntu 24.04)

The Linux build ships as an **AppImage** and a **.deb**, and the v0.5.0 AppImage was verified on a real
Ubuntu 24.04 desktop VM (X11/XWayland): the window loads, the local backend starts, and redaction works.

- First run asks for the interface language (**简体中文 / English**); switch it later in **Settings → Interface language**.
- Redaction on the bundled sample: **12 items in ~9 ms**, replaced with typed placeholders
  (`<API_KEY_1>`, `<JWT_1>`, `<EMAIL_1>`, …).

![Language chooser on first launch](docs/screenshots/linux-language-chooser.png)
![English UI showing a redaction result](docs/screenshots/linux-en-redaction.png)
![Settings: interface language switcher](docs/screenshots/linux-settings-language.png)

Linux notes:

- Supported: Ubuntu 20.04+ / Debian 11+ (the backend is built against glibc 2.31 and smoke-tested in
  Ubuntu 20.04 and Debian 11 containers).
- If FUSE 2 is not installed (e.g. a fresh Ubuntu 24.04 desktop), run the AppImage with
  `./SecretGator-0.5.0-x86_64.AppImage --appimage-extract-and-run`, or install `libfuse2t64`.

## Self-hosted gateway (server middleware)

For small teams, SecretGator also runs as a **standalone gateway server** — no desktop app needed:

- Any OpenAI-compatible client points `base_url` at `http://<your-server>:8766/v1`.
- Requests are **redacted locally on your server** before being forwarded to the model provider,
  so secrets never leave the company network.
- Gateway key, IP allowlist, rate limiting and an audit log (types + counts, no raw values)
  are all one `.env` file away.

```bash
cp .env.example .env && docker compose up -d --build
```

See [docs/GATEWAY.md](docs/GATEWAY.md) for deployment, wiring and the egress-whitelist hardening guide.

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
- **Downloads** (v0.5.0, via ghproxy — swap `ghproxy.net` for `gh-proxy.com` if one is down):
  - Windows: [Setup](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator.Setup.0.5.0.exe) · [portable](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-portable.exe)
  - Linux: [AppImage](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-x86_64.AppImage) · [.deb](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-amd64.deb)
  - macOS (Apple Silicon): [dmg](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-arm64.dmg) · [zip](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-arm64.zip)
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

On first launch, choose English or Simplified Chinese. You can change the
interface language at any time in Settings. The selection is saved locally.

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

## FAQ

### 1. How big is the installer, really?

| System | Architecture | Minimum version | File | Download size |
|---|---|---|---|---|
| Windows 10/11 | x64 | Windows 10 | `SecretGator.Setup.0.5.0.exe` | **258.21 MB** (270,752,348 B) |
| Windows 10/11 | x64 | Windows 10 | `SecretGator-0.5.0-portable.exe` | **257.92 MB** (270,451,570 B) |
| Linux | x64 | Ubuntu 20.04+ / Debian 11+ | `SecretGator-0.5.0-x86_64.AppImage` | **320.89 MB** (336,473,196 B) |
| Linux | x64 | Ubuntu 20.04+ / Debian 11+ | `SecretGator-0.5.0-amd64.deb` | **285.29 MB** (299,145,312 B) |
| macOS (Apple Silicon) | arm64 | macOS 11+ | `SecretGator-0.5.0-arm64.dmg` | **255.04 MB** (267,424,310 B) |
| macOS (Apple Silicon) | arm64 | macOS 11+ | `SecretGator-0.5.0-arm64.zip` | **250.46 MB** (262,625,392 B) |

Installed footprint on Windows ≈ **450 MB**. The big constant is the backend: a PyInstaller one-file
binary of **180.3 MB** that bundles Python, onnxruntime, the PP-OCRv4 OCR models, PyMuPDF, python-docx and
lxml. Without OCR/PDF support the installer was ≈99 MB (v0.1.0); v0.3.0 was ≈192 MB; document support
adds ≈65 MB. AppImage/deb are larger because they embed the Electron runtime with little compression.

### 2. Where is my API key stored?

| OS | Path |
|---|---|
| Windows | `%APPDATA%\SecretGator\config.json` |
| macOS | `~/Library/Application Support/SecretGator/config.json` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/SecretGator/config.json` |

- On Windows the key goes through **DPAPI** (`CryptProtectData`) and is stored as
  `api_key_enc: "dpapi:<base64>"`. It is bound to your Windows user profile: another user or another
  machine cannot decrypt it.
- Elsewhere (or if DPAPI fails) the key is stored as plaintext `api_key` in the same file, with
  `encrypted: false`; the UI shows a red warning. The file is written with `0600` permissions where the
  OS honours it.
- The renderer never receives the key: `GET /api/config` returns only `has_api_key: true` and
  `key_hint` (e.g. `sk-…a1b2`). The key is never written to logs.
- Resolution order: request override → config file → `SECRETGATOR_API_KEY` environment variable.
- Override the directory with `SECRETGATOR_CONFIG_DIR` (useful for portable installs).

### 3. Can it talk to any OpenAI-compatible endpoint?

Yes. The backend uses the official `openai` SDK with a configurable `base_url`:

- Base URL must start with `http://` or `https://` (a trailing slash is stripped); default
  `https://api.openai.com/v1`.
- Works with OpenAI, DeepSeek, Qwen/DashScope compatible mode, Moonshot, vLLM, LM Studio, OneAPI and
  Ollama (`http://localhost:11434/v1`), as long as the endpoint implements `POST /chat/completions`
  with streaming.
- Requests use `stream=true`, `temperature=0.3`, `max_tokens=2048`, 120 s timeout; the UI renders the
  SSE stream token by token.
- Not supported: Anthropic-native `/messages`, OpenAI `/responses`-only endpoints, or Azure OpenAI
  without the deployment-specific URL (`https://<resource>.openai.azure.com/openai/deployments/<model>/`).
  Put a compatible proxy in front if needed.
- The analysis call only ever receives the **redacted** text; the server rejects un-redacted secrets with
  HTTP 400 before contacting the provider.

### 4. How accurate is the OCR?

There is no 100% OCR. What we measured on this machine (i5-12450HX, RapidOCR / PP-OCRv4):

- Clean white background, 28 px text: 7 lines recognised, one character error
  (`API_KEY` → `APl_KEY`); `数据库`, `版本`, phone, e-mail, connection string, coordinates all correct.
- Dark-theme screenshot (1360×880, this app's own UI): 62 lines; body text mostly correct, but small or
  low-contrast strings can slip (`v0.1.0` → `ve.1.0`). That is why dark images are inverted and upscaled
  to 1600 px before recognition.
- Speed: first call ≈9.5 s (model init + inference), warm calls ≈5 s on this CPU; image size and CPU
  matter. The Windows built-in OCR fallback is faster (~1.4 s) but less accurate
  (`数据库` → `数扌居库`), so RapidOCR is the default.
- The result is inserted as an **editable draft** with a "verify before redacting" banner. Human review
  is the part that gets you to "correct", not the engine.

### 5. What happens when DPAPI is not available?

- `dpapi_available()` is false on Linux/macOS, and can be false on Windows if `CryptProtectData` fails
  (e.g. restricted service accounts).
- The app does **not** refuse to save: it falls back to plaintext in `config.json` (`api_key`, no
  `api_key_enc`), keeps working normally, and reports `encrypted: false` / `dpapi_available: false`.
- The Settings screen then shows: *"当前系统未启用加密存储，API Key 将以明文保存在本机配置文件中。
  请限制此电脑的访问权限，避免密钥泄露。"* and the status reads **未启用（明文存储）**.
- Protection then relies on file permissions (`0600`) plus full-disk encryption (BitLocker / FileVault /
  LUKS). On Windows, editing and re-saving the key re-encrypts it with DPAPI.
- If a stored `dpapi:…` value cannot be decrypted (config copied to another user/machine), it is treated
  as "no key" and you are asked to enter it again — no crash, no silent wrong key.

### 6. Which files can I upload?

`PDF`, `Word (.docx)`, `TXT` and `Markdown` — via the **上传文件** button or drag-and-drop.

- Extraction is fully local (`POST /api/extract`); the text lands in the editor as an editable draft.
- **Scanned PDFs**: pages without a text layer are rendered at 200 DPI and recognised with the local OCR
  engine — up to **10 pages per file**; the banner reports how many pages went through OCR.
- Limits: **20 MB** per file, **200,000 characters** extracted; exceeding either gives an explicit error
  (nothing is silently truncated).
- Not supported: old `.doc` (re-save as `.docx`), encrypted/password-protected PDFs, other formats
  (images go through the OCR paste path instead).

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

## Contributing

Issues and PRs are welcome — especially **new regression samples** (`backend/samples/`), false-positive
reports from real logs (please redact them yourself 🙂), and additional entity types.
Run `npm run smoke` and `pytest` before opening a PR.

## License

MIT © 2026 Wyh-4
