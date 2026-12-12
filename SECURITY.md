# Security policy

SecretGator is a privacy tool, so security reports are taken seriously.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | ✅ |

## Reporting a vulnerability

Please **do not** open a public issue for a vulnerability. Use GitHub's
[private vulnerability reporting](https://github.com/Wyh-4/secretgator/security/advisories/new)
or contact the maintainer through the repository.

Include:

- affected version and platform
- a minimal reproduction (redact real data first)
- impact assessment (data leak, bypass of the two-stage gate, local privilege, ...)

You can expect an acknowledgement within a few days.

## Scope

In scope:

- bypassing `/api/analyze`'s server-side secret re-scan
- token / auth weaknesses of the local HTTP API
- redaction failures that let secrets through silently
- local API key disclosure (DPAPI storage, logs, error messages)

Out of scope:

- the fact that the Windows build is unsigned (no code-signing certificate yet)
- SmartScreen warnings
- third-party LLM providers' behaviour
