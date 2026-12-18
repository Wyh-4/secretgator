# How SecretGator works (and why you can trust it)

> This document is deliberately concrete: every claim below points at code you can read, a command you
> can run, or an observable behaviour you can reproduce offline. If something here is wrong, that is a
> bug — please open an issue.

## 1. What threat we actually solve

You are about to paste a production log, a stack trace or a config snippet into a cloud LLM. The text
contains an API key, an internal IP, a database password or a customer's phone number. Nobody
intends to leak it, but one Ctrl+V does.

SecretGator puts a **local, auditable gate** between "the text in your clipboard" and "the text sent to a
model":

```
clipboard ──► 127.0.0.1:random-port (local HTTP + one-time token)
                   │
                   ├─ 1. regex layer        ← secrets first
                   ├─ 2. soft-privacy layer ← names / orgs / places
                   ├─ 3. placeholder map    ← <TYPE_N>, stable numbering
                   ▼
            safe text (stays on your machine)
                   │  user reviews it, then explicitly clicks "AI 智能分析"
                   ▼
            your base_url + your key ──► your provider
```

Nothing leaves the machine in step 1–3. Step 4 only happens on a click, only with the redacted text,
and only to the endpoint **you** configured.

## 2. The redaction pipeline

### 2.1 Regex layer first — `backend/app/redactor/regex_layer.py`

Order matters. Dangerous, fixed-format secrets are matched and replaced **before** any soft-privacy
scanning, so an API key never reaches the code that looks at names and places.

Covered: OpenAI/AWS/GitHub/Slack/Google/Stripe/SendGrid keys and generic `api_key=` assignments, PEM private
keys, JWTs, connection strings with credentials (`scheme://user:pass@host/db`, `password=…`, `密码：…`),
IPv4/IPv6, MAC addresses, e-mails, Chinese mobile numbers, 18/15-digit ID cards, Luhn bank cards,
internal hostnames (`*.internal`, `*.corp`, …), WeChat/QQ IDs, birth dates, ages, certificate/student
numbers.

### 2.2 Validators are why it does not over-redact — `backend/app/redactor/validators.py`

A regex hit is only accepted if a validator agrees:

| Candidate | Must pass |
|---|---|
| IPv4 | four octets, 0–255, no leading zeros, and not in a version-number context (`version 1.2.3.4`, `v1.2.3`) |
| ID card | valid birth date **and** the weighted checksum (so `11010519491231002X` passes, a random 18-digit number does not) |
| Bank card | Luhn checksum, 16–19 digits |
| Phone | `1[3-9]` + 9 digits after normalization |
| JWT / MAC / e-mail | structural checks |

This is why `v1.2.3`, `12:30:45`, `2024-01-02`, `39.9042,116.4074`, order numbers and timestamps survive
(regression-tested in `backend/tests/test_pipeline.py` and `backend/samples/false_positive_cases.txt`).

### 2.3 Soft privacy is dictionary + cue rules, zero downloads — `backend/app/redactor/ner_layer.py`

There is **no model download at runtime** and no network call. Names, organizations and locations come
from word lists shipped inside the package (`backend/app/redactor/data/*.txt`) plus cue patterns:

- `姓名：` / `联系人：` / `X求职意向` / `X先生` → `PERSON`
- `…有限公司` / `…大学` / `院系：` / `学校：` → `ORGANIZATION`
- `地址：` / `籍贯：` / province·city gazetteer → `LOCATION`
- `专业：` → `MAJOR`

The trade-off is stated openly: recall is lower than a learned NER model (rare names, organizations
without a suffix), precision is high. `options.enable_ner=false` skips this layer entirely.

### 2.4 Overlap resolution and stable placeholders — `backend/app/redactor/placeholder.py`

Matches are ranked by type priority, then length, then position; overlapping matches are dropped
deterministically. Surviving spans are replaced left-to-right with `<TYPE_N>`:

- the same value always gets the same placeholder (`<IP_ADDRESS_1>` = the same host everywhere);
- each type has its own counter, so `<IP_ADDRESS_1>` and `<PERSON_1>` never collide;
- normalization is type-aware (phones ignore separators, e-mails/keys compare case-insensitively);
- the mapping is returned to the UI only, lives in memory for the session, and is never persisted.

The output stays readable for a model: *"the k8s node `<IP_ADDRESS_1>` cannot reach `<CONNECTION_STRING_1>`"*
still tells the story. Blind `***` would not.

### 2.5 Idempotent and deterministic

`redact(redact(text)) == redact(text)`: placeholders are recognised and never re-redacted. Running the
same input twice on the same version gives byte-identical output. No randomness, no clock, no network.

## 3. The two-stage gate

`backend/app/main.py`

- `POST /api/redact` — accepts raw text; **contains no network code**.
- `POST /api/analyze` — accepts only `redacted_text`. Before calling the provider it runs
  `find_strong_secrets()` again; if anything secret-shaped is still present it returns **HTTP 400** with
  the detected types instead of sending. If no key is configured it also returns 400 (never 500).

The UI enforces the same rule: the analyze button stays disabled until a redaction result exists and is
not stale. But the guarantee does not depend on the UI — the server refuses raw input regardless.

## 4. Local API hardening

- Backend binds `127.0.0.1` only, port chosen by the OS (`:0`), never a public interface.
- Every request except `/api/health` requires `X-DR-Token`, a 64-hex token generated per launch
  (`secrets.token_hex(32)`), handed to the renderer over Electron IPC, never logged, never on disk.
- CORS is restricted to loopback origins / `file://` / `app://secretgator`.
- `access_log=False`: request payloads are never logged; Electron's `backend.log` masks tokens.
- API key at rest: Windows DPAPI (`CryptProtectData`) → `config.json` stores `dpapi:…`; `GET /api/config`
  returns only `has_api_key` + `key_hint`. Non-DPAPI platforms fall back to plaintext and say so
  (`encrypted:false`), with a red warning in the UI.
- Renderer: `contextIsolation:true`, `nodeIntegration:false`, navigation blocked, `window.open` denied.

## 5. Verify it yourself (5 minutes)

```bash
# 1. no network on the redaction path
#    (pull the network cable / disable Wi-Fi, then:)
npm run backend
curl -s -X POST http://127.0.0.1:8765/api/redact \
  -H "X-DR-Token: dev-local-token" -H "Content-Type: application/json" \
  -d '{"text":"key=sk-proj-sample-placeholder-000000 ip=10.0.0.5"}'
# → 200 with <API_KEY_1> / <IP_ADDRESS_1>; the machine is offline

# 2. token gate
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:8765/api/redact \
  -H "Content-Type: application/json" -d '{"text":"10.0.0.5"}'
# → 401

# 3. analyze refuses un-redacted secrets
curl -s -X POST http://127.0.0.1:8765/api/analyze \
  -H "X-DR-Token: dev-local-token" -H "Content-Type: application/json" \
  -d '{"redacted_text":"key sk-proj-sample-placeholder-000000"}'
# → 400 "检测到疑似未脱敏的敏感信息（API_KEY）…"

# 4. test suite
pytest backend/tests -q     # 76 tests: hits, consistency, false positives, idempotency, spans, limits
npm run smoke               # 13 end-to-end checks against a real spawned backend
```

## 6. What this does NOT protect against

Honesty matters more than marketing:

- **A compromised operating system** — malware with your user rights can read memory, the clipboard and
  (outside DPAPI's protection boundary) anything you type. No local tool can fix that.
- **Your provider's retention policy** — once you click analyze, the redacted text leaves the machine and
  the provider's terms apply. Placeholders reduce risk, they do not anonymise you legally.
- **Screenshots / screen recording / shoulder surfing.**
- **Model reconstruction** — a placeholder's *type* is visible by design; if you consider "a 10.x IP
  exists in this log" sensitive, redact before pasting (or don't use the analyze stage).
- **Rule-based recall** — unusual names and suffix-less organizations can be missed; review the mapping
  table before sending.

## 7. Audit map

| Concern | Where to read |
|---|---|
| Regex patterns | `backend/app/redactor/regex_layer.py` |
| Validators (checksums, false-positive guards) | `backend/app/redactor/validators.py` |
| Soft privacy rules & word lists | `backend/app/redactor/ner_layer.py`, `backend/app/redactor/data/` |
| Placeholder numbering & spans | `backend/app/redactor/placeholder.py` |
| Pipeline order | `backend/app/redactor/pipeline.py` |
| HTTP routes, token, two-stage gate | `backend/app/main.py` |
| Key storage (DPAPI) | `backend/app/settings.py` |
| Electron shell, spawn, cleanup | `electron/main.js`, `electron/preload.js` |
| Regression corpus | `backend/samples/`, `backend/tests/` |

MIT licensed — fork it, pin it, audit it, ship it.
