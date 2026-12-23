# Changelog

## v0.5.0 (2026-12-22)

### Added
- **Self-hosted LLM privacy gateway (middleware)**: a standalone OpenAI-compatible server
  (`python -m app.gateway_server`) that redacts sensitive data locally and forwards to the
  configured model. Small teams point their agents' `base_url` at it so secrets never leave
  the company network. Fixed port 8766 by default; the desktop app also exposes it on loopback.
- Gateway security settings, all env-configurable: gateway key (`SECRETGATOR_GATEWAY_KEY`),
  IP allowlist, per-IP rate limit, and an audit log (types + counts only, never raw values).
- Docker deployment: `backend/Dockerfile` + `docker-compose.yml` + `.env.example` + minimal
  `backend/requirements-gateway.txt` (5 packages, no OCR/PDF dependencies).
- Splash screen now shows the project logo instead of letters.
- **Bilingual UI (简体中文 / English)**: first-run language chooser (`LanguageGate`) plus full
  translations for all interface strings and entity labels; the choice is remembered and can be
  changed in Settings.
- **Linux builds are genuinely portable**: the backend is built on `python:3.12-slim-bullseye`
  (glibc 2.31), verified by `scripts/check-linux-glibc.py`, and smoke-tested on Ubuntu 20.04 and
  Debian 11 containers.
- Linux AppImage verified on a real Ubuntu 24.04 desktop VM (X11/XWayland): window loads, backend
  starts at v0.5.0, redaction works.

### Fixed
- Python 3.8 compatibility: replaced `str.removeprefix` with a manual prefix strip (found by
  deploying to a real CentOS 7 server; the local 3.13 test suite never caught it).
- Linux backend no longer requires glibc 2.38 (it was accidentally built on Ubuntu 24.04, which
  contradicted the README's "Ubuntu 20.04+" promise). Now glibc 2.31 baseline.
- Linux container build: `opencv-python` (GUI build, needs Qt5/X11) made the slim container's
  RapidOCR import fail with `libQt5Core... not found`; swapped to `opencv-python-headless`.
- Frontend build: stripped a UTF-8 BOM from `frontend/package.json` that made vite/PostCSS fail
  with `Unexpected token '\ufeff'`.
- CI packaging on ubuntu-24.04: `sudo chown` the Docker-built backend artifact back to the runner
  user, fixing `EPERM: operation not permitted, link ...` (fs.protected_hardlinks blocked
  hard-linking a root-owned file during electron-builder's Package step).

### Changed
- Version bumped to 0.5.0.

### Notes
- Linux AppImage needs FUSE 2. A fresh Ubuntu 24.04 desktop only ships FUSE 3; either install
  `libfuse2t64` or run the AppImage with `--appimage-extract-and-run`.

## v0.4.1 (2026-12-22)

### Changed
- Show a message when a dropped file type is unsupported or multiple files are dropped.
- Add keyboard navigation and accessibility labels to the bottom panel tabs.

## v0.4.0 (2026-12-15)

### Added
- **Document upload / drag-and-drop**: PDF, Word (`.docx`), TXT and Markdown files are parsed **locally**
  (`POST /api/extract`) and inserted into the editor as an editable draft. `.doc` is rejected with a hint to
  re-save as `.docx`.
- **Scanned PDFs**: pages without a text layer are rendered at 200 DPI and run through the local OCR
  engine (RapidOCR / PP-OCRv4), up to 10 pages per file; the banner reports how many pages used OCR.
- File size limit 20 MB / 200,000 extracted characters; oversized files get an explicit error (no silent
  truncation).
- Unit tests for TXT/MD/DOCX/PDF extraction and the endpoint contract (97 tests total).

### Changed
- Installer grows: the backend now bundles PyMuPDF, python-docx and lxml on top of onnxruntime + OCR models.
- Version bumped to 0.4.0.

### Known limitations
- Old `.doc` (Word 97-2003) is not supported — convert to `.docx`.
- Encrypted / password-protected PDFs cannot be opened.
- PDFs with more than 10 scanned (image-only) pages only OCR the first 10; the banner says so.

## v0.3.0 (in progress)

### Added
- **Multi-platform builds** via GitHub Actions: Windows (NSIS + portable), Linux (AppImage + deb),
  macOS (dmg + zip, unsigned). `release-matrix.yml` builds each OS on its own runner, since PyInstaller and
  electron-builder cannot cross-compile.
- **GitHub Pages landing page** at <https://wyh-4.github.io/secretgator/> (served from `docs/`).
- **Mainland-China mirrors** in both READMEs: jsDelivr for docs, ghproxy for installers.
- `afterPack` hook so the backend binary is `chmod +x` on Linux/macOS.
- macOS artifact is **Apple Silicon (arm64)**; Intel Macs are not built yet (the backend binary is arch-specific).

## v0.2.0 (2026-12-13)

### Added
- **Image paste + local OCR** (`POST /api/ocr`): paste a screenshot with Ctrl+V or drag it onto the left panel.
  RapidOCR / PP-OCRv4 with bundled models — offline, no runtime download. Dark screenshots are inverted and
  upscaled before recognition; the result lands in the editor as an editable draft with a "verify" banner.
- **Startup splash**: a 1.7 s animated splash (breathing halo + sliding progress bar + fade-out) shown while the
  local engine boots, so the main window never flashes in half-initialised.
- OCR engine fallback: Windows built-in OCR is used if RapidOCR is unavailable.
- `docs/HOW-IT-WORKS` gained an OCR section; README (EN/ZH) documents the accuracy caveat.

### Changed
- Version bumped to 0.2.0 across app, installer and health endpoint.

### Known limitations
- OCR is a draft: no engine is 100% accurate. Review the inserted text before redacting.
- Installer size grows (~250 MB) because onnxruntime + PP-OCRv4 models ship inside the package.
