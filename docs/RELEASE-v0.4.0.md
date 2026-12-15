## SecretGator v0.4.0 — upload PDF / Word / TXT / Markdown

**Feed the gator, not the cloud.**

### New: document upload

Drop a **PDF, Word (.docx), TXT or Markdown** file on the left panel (or use the 上传文件 button). The text
is extracted **locally** and inserted as an editable draft; redaction still runs offline, and the
two-stage gate still blocks un-redacted text from reaching your model.

- PDF text layer via PyMuPDF; **scanned pages are rendered at 200 DPI and OCR'd** (RapidOCR / PP-OCRv4), up to
  10 pages per file (the banner says how many pages used OCR).
- Word `.docx` paragraphs + tables; TXT/Markdown decoded as UTF-8 / UTF-16 / GB18030.
- Limits: 20 MB per file, 200,000 extracted characters — explicit error, never silent truncation.
- Not supported: old `.doc` (save as `.docx`), password-protected PDFs.

### Downloads — size and system requirements

| System | Architecture | Minimum version | File | Size |
|---|---|---|---|---|
| **Windows 10 / 11** | x64 | Windows 10 (x64) | `SecretGator.Setup.0.4.0.exe` | **256.91 MB** (269,384,452 B) |
| **Windows 10 / 11** | x64 | Windows 10 (x64) | `SecretGator-0.4.0-portable.exe` | **256.62 MB** (269,083,669 B) |
| **Linux** | x64 | Ubuntu 20.04+ / Debian 11+ (glibc ≥ 2.31) | `SecretGator-0.4.0-x86_64.AppImage` | **350.62 MB** (367,656,061 B) |
| **Linux** | x64 | Ubuntu 20.04+ / Debian 11+ (glibc ≥ 2.31) | `SecretGator-0.4.0-amd64.deb` | **314.68 MB** (329,966,656 B) |
| **macOS** (Apple Silicon) | arm64 | macOS 11+ | `SecretGator-0.4.0-arm64.dmg` | **253.66 MB** (265,983,169 B) |
| **macOS** (Apple Silicon) | arm64 | macOS 11+ | `SecretGator-0.4.0-arm64.zip` | **249.08 MB** (261,176,478 B) |

- Installed footprint: Windows ≈ 450 MB; no Python / Node / Docker needed on the user side.
- Installer grew from ≈192 MB (v0.3.0) to ≈257 MB: PyMuPDF + python-docx + lxml now ship in the backend
  alongside onnxruntime and the PP-OCRv4 OCR models.
- macOS is **arm64 only** (Apple Silicon; Intel not built yet); all builds are **unsigned**.
- First run: Windows SmartScreen → *More info → Run anyway*; macOS →
  `xattr -cr /Applications/SecretGator.app`; Linux →
  `chmod +x SecretGator-0.4.0-x86_64.AppImage && ./SecretGator-0.4.0-x86_64.AppImage`
  (or `sudo dpkg -i SecretGator-0.4.0-amd64.deb`).

### Everything else from 0.3.0

Offline redaction (21 entity types + validators), local OCR for pasted screenshots, animated 1.7 s startup
splash, BYOK OpenAI-compatible streaming analysis, DPAPI key protection on Windows (plaintext + warning
on Linux/macOS).
