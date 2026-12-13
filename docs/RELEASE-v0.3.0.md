## SecretGator v0.3.0 — Windows / Linux / macOS

**Feed the gator, not the cloud.**

### Downloads

| Platform | Artifact |
|---|---|
| Windows 10/11 | `SecretGator.Setup.0.3.0.exe` (NSIS) · `SecretGator-0.3.0-portable.exe` |
| Linux x64 | `SecretGator-0.3.0-x86_64.AppImage` · `SecretGator-0.3.0-amd64.deb` |
| macOS Apple Silicon | `SecretGator-0.3.0-arm64.dmg` · `SecretGator-0.3.0-arm64.zip` |

Built by GitHub Actions on native runners (`release-matrix.yml`) — PyInstaller and electron-builder cannot
cross-compile, so each OS builds its own backend binary and installer.

### Run

- **Windows**: unsigned → SmartScreen **More info → Run anyway**.
- **Linux**: `chmod +x SecretGator-0.3.0-x86_64.AppImage && ./SecretGator-0.3.0-x86_64.AppImage`;
  or `sudo dpkg -i SecretGator-0.3.0-amd64.deb`.
- **macOS** (arm64, unsigned): `xattr -cr /Applications/SecretGator.app` on first run.

### What's inside

- Local-first redaction (regex + dictionary), offline OCR via RapidOCR/PP-OCRv4, 1.7 s animated splash.
- Two-stage gate: `/api/redact` never touches the network; `/api/analyze` refuses un-redacted secrets.
- Key storage: DPAPI on Windows; plaintext with an explicit warning on Linux/macOS (Keychain support planned).
- macOS build is **arm64 only**; Intel Macs are not built yet (backend binary is arch-specific).

### Known limitations

- Unsigned builds (no Apple Developer / code-signing certificate).
- OCR is a draft: no OCR engine is 100 % accurate — review before redacting.
- Windows-only features: DPAPI key encryption, system OCR fallback.
