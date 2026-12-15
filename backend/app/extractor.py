"""文件文本提取：PDF（PyMuPDF，扫描页用本地 OCR 兜底）、Word(.docx)、TXT、Markdown。

设计取舍：
- 纯本地解析，不联网；PDF 文字层直接抽取，文字层为空/过少的页面渲染成图片走 RapidOCR。
- 扫描页 OCR 有页数上限（PDF_OCR_MAX_PAGES），避免一份 200 页扫描件卡住界面；超出部分在 warning 里说明。
- 只接受白名单扩展名；.doc 旧格式不支持（提示另存为 .docx）。
- 提取结果超过脱敏上限（200,000 字符）时明确报错，绝不静默截断（截断可能藏掉密钥）。
"""

from __future__ import annotations

import base64
import binascii
import io
import re
import time
import zipfile
from pathlib import Path

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TEXT_CHARS = 200_000
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}
PDF_OCR_MIN_CHARS = 12
PDF_OCR_MAX_PAGES = 10
PDF_RENDER_DPI = 200
ZIP_WORST_RATIO = 200  # 防 docx 解压炸弹

_FRIENDLY = {
    ".pdf": "PDF",
    ".docx": "Word (docx)",
    ".txt": "纯文本 (TXT)",
    ".md": "Markdown",
    ".markdown": "Markdown",
}


class ExtractError(RuntimeError):
    """文件解析失败（格式不支持、损坏、超限等），由 API 层转成中文错误。"""


def _extension(filename: str) -> str:
    name = (filename or "").strip()
    if not name:
        raise ExtractError("缺少文件名。")
    ext = Path(name).suffix.lower()
    if ext == ".doc":
        raise ExtractError("旧版 .doc 格式不支持；请在 Word 里另存为 .docx 后再上传。")
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExtractError(
            "不支持的文件类型：" + (ext or "(无扩展名)") + "。支持 PDF、Word (.docx)、TXT、Markdown。"
        )
    return ext


def decode_file(filename: str, data_url_or_base64: str) -> tuple[str, bytes, str]:
    """校验并解码上传内容，返回 (filename, raw_bytes, extension)。"""
    ext = _extension(filename)
    raw = (data_url_or_base64 or "").strip()
    if not raw:
        raise ExtractError("没有收到文件内容。")
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        payload = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ExtractError("文件内容不是合法的 base64。") from exc
    if not payload:
        raise ExtractError("文件是空的。")
    if len(payload) > MAX_FILE_BYTES:
        raise ExtractError(f"文件过大（{len(payload) // 1024 // 1024} MB），上限 {MAX_FILE_BYTES // 1024 // 1024} MB。")
    if ext == ".docx":
        _check_zip_safe(payload)
    return Path(filename).name, payload, ext


def _check_zip_safe(payload: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            total = sum(info.file_size for info in zf.infolist())
            compressed = sum(max(1, info.compress_size) for info in zf.infolist())
    except zipfile.BadZipFile as exc:
        raise ExtractError("Word 文件已损坏或不是有效的 .docx。") from exc
    if total > MAX_FILE_BYTES * 8 or (compressed and total / compressed > ZIP_WORST_RATIO):
        raise ExtractError("Word 文件解压后异常过大，已拒绝解析。")


def _decode_text(payload: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            return payload.decode(encoding)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return payload.decode("utf-8", "replace")


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def _extract_pdf(payload: bytes) -> tuple[str, dict]:
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover - 打包环境必带
        raise ExtractError("PDF 解析组件不可用。") from exc

    try:
        document = pymupdf.open(stream=payload, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise ExtractError("PDF 文件已损坏或已加密，无法解析。") from exc

    parts: list[str] = []
    ocr_pages = 0
    skipped_ocr_pages = 0
    try:
        pages = document.page_count
        for index in range(pages):
            page = document.load_page(index)
            text = page.get_text("text") or ""
            if len(text.strip()) < PDF_OCR_MIN_CHARS:
                if ocr_pages < PDF_OCR_MAX_PAGES:
                    try:
                        pix = page.get_pixmap(dpi=PDF_RENDER_DPI, colorspace=pymupdf.csRGB)
                        from PIL import Image

                        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                        from app.ocr import ocr_image

                        recognized = ocr_image(image)
                        text = recognized.get("text") or ""
                        ocr_pages += 1
                    except Exception:  # noqa: BLE001 - OCR 失败不应杀掉整个 PDF
                        text = ""
                else:
                    skipped_ocr_pages += 1
            parts.append(text)
    finally:
        document.close()

    meta = {"pages": pages, "ocr_pages": ocr_pages}
    warnings: list[str] = []
    if ocr_pages:
        warnings.append(f"{ocr_pages} 页无文字层，已用本地 OCR 识别，结果需人工核对。")
    if skipped_ocr_pages:
        warnings.append(f"另有 {skipped_ocr_pages} 页无文字层但超过 OCR 上限（{PDF_OCR_MAX_PAGES} 页），未识别。")
    meta["warning"] = "；".join(warnings)
    return _clean("\n\n".join(part for part in parts if part.strip())), meta


def _extract_docx(payload: bytes) -> tuple[str, dict]:
    try:
        import docx  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover
        raise ExtractError("Word 解析组件不可用。") from exc

    try:
        document = docx.Document(io.BytesIO(payload))
    except Exception as exc:  # noqa: BLE001
        raise ExtractError("Word 文件已损坏或格式不正确，无法解析。") from exc

    parts: list[str] = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return _clean("\n".join(parts)), {"pages": 0, "ocr_pages": 0, "warning": ""}


def _extract_plain(payload: bytes) -> tuple[str, dict]:
    return _clean(_decode_text(payload)), {"pages": 0, "ocr_pages": 0, "warning": ""}


def extract_file(filename: str, data_url_or_base64: str) -> dict:
    """解析上传文件，返回 {text, filename, format, pages, chars, ocr_pages, warning, elapsed_ms}。"""
    started = time.perf_counter()
    name, payload, ext = decode_file(filename, data_url_or_base64)
    if ext == ".pdf":
        text, meta = _extract_pdf(payload)
    elif ext == ".docx":
        text, meta = _extract_docx(payload)
    else:
        text, meta = _extract_plain(payload)

    if not text:
        hint = "没有提取到文字内容。"
        if ext == ".pdf":
            hint = "PDF 没有可提取的文字（可能是纯扫描件且 OCR 未识别出内容，或文件受保护）。"
        raise ExtractError(hint)
    if len(text) > MAX_TEXT_CHARS:
        raise ExtractError(
            f"提取到 {len(text):,} 个字符，超过单次上限 {MAX_TEXT_CHARS:,}；请拆分文件后再上传。"
        )
    return {
        "text": text,
        "filename": name,
        "format": _FRIENDLY.get(ext, ext),
        "pages": int(meta.get("pages") or 0),
        "chars": len(text),
        "ocr_pages": int(meta.get("ocr_pages") or 0),
        "warning": str(meta.get("warning") or ""),
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
    }
