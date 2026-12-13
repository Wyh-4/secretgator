# Changelog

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
