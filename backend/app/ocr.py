"""本地 OCR：RapidOCR（PP-OCRv4，随包分发、离线）为主，Windows OCR 兜底。

设计取舍：
- 任何 OCR 都不保证 100% 正确，因此这里只产出"可编辑的初稿"，前端要求用户核对后再脱敏。
- 深色主题截图（本应用本身是深色）必须反色后再识别。
- 放大到 1600px 宽、灰度化，能明显提升小字识别率。
- RapidOCR 的模型随 wheel 分发，运行时零下载；onnxruntime 推理不依赖系统组件。
"""

from __future__ import annotations

import base64
import binascii
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import threading
import uuid
from pathlib import Path

from PIL import Image, ImageOps

MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 40_000_000  # 防止解压炸弹
OCR_TIMEOUT_SECONDS = 45

# 嵌入的 PowerShell 识别脚本：用 Windows.Media.Ocr，离线运行，不需要安装任何东西。
_PS_SCRIPT = r"""
param([string]$Path, [string]$Out)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($WinRtTask, $ResultType) {
  $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
  $netTask = $asTask.Invoke($null, @($WinRtTask))
  $netTask.Wait(-1) | Out-Null
  $netTask.Result
}
[Windows.Storage.StorageFile, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw "no OCR engine available" }
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = @()
foreach ($line in $result.Lines) { $lines += $line.Text }
$payload = @{ lang = $engine.RecognizerLanguage.LanguageTag; text = $result.Text; lines = $lines } | ConvertTo-Json -Compress
[System.IO.File]::WriteAllText($Out, $payload, (New-Object System.Text.UTF8Encoding($false)))
"""

_SCRIPT_CACHE: Path | None = None


class OcrError(RuntimeError):
    """OCR 失败（引擎不可用、图片损坏等），由 API 层转成中文错误。"""


def _script_path() -> Path:
    global _SCRIPT_CACHE
    if _SCRIPT_CACHE and _SCRIPT_CACHE.exists():
        return _SCRIPT_CACHE
    path = Path(tempfile.gettempdir()) / "secretgator_ocr.ps1"
    path.write_text(_PS_SCRIPT, encoding="utf-8")
    _SCRIPT_CACHE = path
    return path


def _mean_luma(image: Image.Image) -> float:
    small = ImageOps.grayscale(image).resize((32, 32))
    pixels = list(small.getdata())
    return sum(pixels) / len(pixels)


def preprocess(image: Image.Image) -> Image.Image:
    """深色截图反色、放大到 1600px 宽、灰度 + 自动对比度。"""
    image = ImageOps.exif_transpose(image).convert("RGB")
    if _mean_luma(image) < 100:
        image = ImageOps.invert(image)
    if image.width < 1600:
        height = max(1, round(image.height * 1600 / image.width))
        image = image.resize((1600, height), Image.LANCZOS)
    elif image.width > 4000:
        height = max(1, round(image.height * 4000 / image.width))
        image = image.resize((4000, height), Image.LANCZOS)
    gray = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
    return gray.convert("RGB")


def normalize_text(text: str) -> str:
    """清理 OCR 常见排版噪音：中文字间空格、数字间空格、多余空行。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?<=[\u4e00-\u9fa5，。；：！？、（）《》“”‘’])\s+(?=[\u4e00-\u9fa5，。；：！？、（）《》“”‘’])", "", text)
    text = re.sub(r"(?<=[\u4e00-\u9fa5，。；：！？、（）《》“”‘’])\s+(?=[0-9A-Za-z])", "", text)
    text = re.sub(r"(?<=[，。；：！？、（）《》“”‘’])\s+", "", text)
    text = re.sub(r"(?<=[0-9])\s+(?=[0-9])", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def decode_image(data_url_or_base64: str) -> Image.Image:
    raw = data_url_or_base64.strip()
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        payload = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise OcrError("图片数据不是合法的 base64。") from exc
    if len(payload) > MAX_IMAGE_BYTES:
        raise OcrError(f"图片过大（{len(payload) // 1024} KB），上限 {MAX_IMAGE_BYTES // 1024 // 1024} MB。")
    try:
        image = Image.open(io.BytesIO(payload))
        image.load()
    except Exception as exc:  # noqa: BLE001
        raise OcrError("无法解析图片，请换一张 PNG/JPEG。") from exc
    if image.width * image.height > MAX_PIXELS:
        raise OcrError("图片分辨率过大，请先缩小再识别。")
    return image




_RAPID_ENGINE = None
_RAPID_LOCK = threading.Lock()
_RAPID_ERROR: str | None = None


def _rapid_engine():
    """懒加载 RapidOCR（首次约 2s 初始化）。失败时返回 None，由 Windows OCR 兜底。"""
    global _RAPID_ENGINE, _RAPID_ERROR
    with _RAPID_LOCK:
        if _RAPID_ENGINE is not None:
            return _RAPID_ENGINE
        if _RAPID_ERROR is not None:
            return None
        try:
            from rapidocr_onnxruntime import RapidOCR

            _RAPID_ENGINE = RapidOCR()
            return _RAPID_ENGINE
        except Exception as exc:  # noqa: BLE001
            _RAPID_ERROR = f"{type(exc).__name__}: {exc}"
            return None


def _run_rapidocr(image: Image.Image) -> dict | None:
    engine = _rapid_engine()
    if engine is None:
        return None
    import numpy as np

    array = np.array(image.convert("RGB"))
    result, _ = engine(array, use_cls=False)
    lines: list[str] = []
    scores: list[float] = []
    for item in result or []:
        text = str(item[1]).strip()
        if text:
            lines.append(text)
            try:
                scores.append(float(item[2]))
            except (TypeError, ValueError):
                pass
    return {
        "text": "\n".join(lines),
        "lines": lines,
        "lang": "zh+en",
        "engine": "rapidocr",
        "scores": scores,
    }


def _run_windows_ocr(path: Path) -> dict:
    if sys.platform != "win32":
        raise OcrError("本地 OCR 目前只支持 Windows。")
    out = Path(tempfile.gettempdir()) / f"secretgator_ocr_{uuid.uuid4().hex}.json"
    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(_script_path()),
                "-Path",
                str(path),
                "-Out",
                str(out),
            ],
            capture_output=True,
            timeout=OCR_TIMEOUT_SECONDS,
        )
        if not out.exists():
            detail = (result.stderr or b"").decode("utf-8", "replace")[-500:]
            raise OcrError(f"系统 OCR 执行失败：{detail or '没有输出'}")
        payload = json.loads(out.read_text(encoding="utf-8"))
        return payload
    except subprocess.TimeoutExpired as exc:
        raise OcrError("OCR 超时，请换一张更小的图片。") from exc
    except json.JSONDecodeError as exc:
        raise OcrError("OCR 输出无法解析。") from exc
    finally:
        out.unlink(missing_ok=True)


def ocr_image(image: Image.Image) -> dict:
    """识别图片，返回 {text, raw_text, lines, lang, elapsed_ms, engine}。

    优先 RapidOCR（准确率明显更高）；不可用时回退到 Windows 自带 OCR。
    """
    started = time.perf_counter()
    processed = preprocess(image)

    rapid = _run_rapidocr(processed)
    if rapid is not None:
        raw_text = str(rapid.get("text") or "")
        return {
            "text": normalize_text(raw_text),
            "raw_text": raw_text,
            "lines": rapid.get("lines") or [],
            "lang": rapid.get("lang") or "",
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            "engine": rapid.get("engine") or "rapidocr",
        }

    tmp = Path(tempfile.gettempdir()) / f"secretgator_ocr_{uuid.uuid4().hex}.png"
    try:
        processed.save(tmp, format="PNG")
        payload = _run_windows_ocr(tmp)
    finally:
        tmp.unlink(missing_ok=True)

    raw_text = str(payload.get("text") or "")
    return {
        "text": normalize_text(raw_text),
        "raw_text": raw_text,
        "lines": payload.get("lines") or [],
        "lang": payload.get("lang") or "",
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "engine": "windows-ocr",
    }
