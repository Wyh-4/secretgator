"""OCR 模块单元测试：预处理、文本归一化、接口契约（不依赖真实推理）。"""

from __future__ import annotations

import os

import pytest
from PIL import Image

import app.main as main_module
from app.ocr import OcrError, decode_image, normalize_text, preprocess


def _png_base64(image: Image.Image) -> str:
    import base64
    import io

    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def test_normalize_text_removes_cjk_spaces_and_joins_digits() -> None:
    assert normalize_text("联 系 人 ： 张 伟 手 机 ： 1 3812345678") == "联系人：张伟手机：13812345678"


def test_preprocess_inverts_dark_background() -> None:
    dark = Image.new("RGB", (400, 200), (12, 14, 18))
    processed = preprocess(dark)
    pixels = list(processed.convert("L").getdata())
    assert sum(pixels) / len(pixels) > 150, "深色图应被反色成浅底"


def test_decode_image_rejects_bad_base64() -> None:
    with pytest.raises(OcrError):
        decode_image("data:image/png;base64,@@@not-base64@@@")


def test_decode_image_rejects_oversize_payload() -> None:
    big = "A" * (13 * 1024 * 1024)
    with pytest.raises(OcrError):
        decode_image(big)


def test_ocr_endpoint_contract(client) -> None:
    image = Image.new("RGB", (200, 80), "white")
    payload = {"image": _png_base64(image)}
    response = client.post("/api/ocr", json=payload)
    assert response.status_code in (200, 400), response.text
    if response.status_code == 200:
        body = response.json()
        assert "text" in body and "engine" in body


def test_ocr_endpoint_rejects_empty_image(client) -> None:
    response = client.post("/api/ocr", json={"image": ""})
    assert response.status_code == 400


@pytest.mark.skipif(
    os.name != "nt" or os.environ.get("CI", "").lower() in {"1", "true"},
    reason="真实 OCR 只在本地 Windows 上验证（CI 无中文 OCR 模型/较慢）",
)
def test_ocr_endpoint_real_recognition(client) -> None:
    image = Image.new("RGB", (640, 120), "white")
    from PIL import ImageDraw, ImageFont

    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 36)
    draw.text((20, 30), "手机：13812345678", fill="black", font=font)
    response = client.post("/api/ocr", json={"image": _png_base64(image)})
    assert response.status_code == 200, response.text
    text = response.json()["text"]
    assert "13812345678" in text.replace(" ", "")