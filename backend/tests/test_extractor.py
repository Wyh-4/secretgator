"""文件解析模块单元测试：TXT / MD / DOCX / PDF 提取与接口契约。"""

from __future__ import annotations

import base64
import io

import pytest

from app import extractor
from app.extractor import ExtractError, extract_file


def data_url(payload: bytes, mime: str = "application/octet-stream") -> str:
    return f"data:{mime};base64," + base64.b64encode(payload).decode()


def make_docx(paragraphs: list[str], table: list[list[str]]) -> bytes:
    import docx

    document = docx.Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    t = document.add_table(rows=len(table), cols=len(table[0]))
    for r, row in enumerate(table):
        for c, value in enumerate(row):
            t.cell(r, c).text = value
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def make_pdf(text: str) -> bytes:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    payload = document.tobytes()
    document.close()
    return payload


def test_txt_extract() -> None:
    result = extract_file("log.txt", data_url("联系人：张伟\nkey=sk-proj-test\n".encode("utf-8")))
    assert result["format"] == "纯文本 (TXT)"
    assert "联系人：张伟" in result["text"]
    assert result["chars"] == len(result["text"])


def test_md_extract_keeps_markdown() -> None:
    result = extract_file("notes.md", data_url(b"# Title\n\n- item\n"))
    assert "# Title" in result["text"]
    assert result["format"] == "Markdown"


def test_gbk_text_is_decoded() -> None:
    result = extract_file("legacy.txt", data_url("手机：13812345678".encode("gb18030")))
    assert "13812345678" in result["text"]


def test_old_doc_is_rejected_with_hint() -> None:
    with pytest.raises(ExtractError, match="docx"):
        extract_file("old.doc", data_url(b"whatever"))


def test_unknown_extension_is_rejected() -> None:
    with pytest.raises(ExtractError, match="不支持的文件类型"):
        extract_file("archive.zip", data_url(b"PK"))


def test_empty_file_is_rejected() -> None:
    with pytest.raises(ExtractError, match="空"):
        extract_file("empty.txt", data_url(b""))


def test_oversize_file_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(extractor, "MAX_FILE_BYTES", 10)
    with pytest.raises(ExtractError, match="过大"):
        extract_file("big.txt", data_url(b"0123456789ABCDEF"))


def test_docx_extracts_paragraphs_and_tables() -> None:
    payload = make_docx(["Resume of Zhang Wei", "Phone 13812345678"], [["Name", "Zhang Wei"], ["City", "Shanghai"]])
    result = extract_file("resume.docx", data_url(payload))
    assert result["format"] == "Word (docx)"
    assert "Resume of Zhang Wei" in result["text"]
    assert "Name | Zhang Wei" in result["text"]


def test_docx_corrupt_is_rejected() -> None:
    with pytest.raises(ExtractError, match="损坏"):
        extract_file("broken.docx", data_url(b"not a zip file"))


def test_pdf_extracts_text_layer() -> None:
    result = extract_file("report.pdf", data_url(make_pdf("SecretGator PDF layer test 13812345678")))
    assert result["format"] == "PDF"
    assert result["pages"] == 1
    assert "13812345678" in result["text"]
    assert result["ocr_pages"] == 0


def test_corrupt_pdf_is_rejected() -> None:
    with pytest.raises(ExtractError, match="PDF"):
        extract_file("broken.pdf", data_url(b"%PDF-1.4 broken"))


def test_extract_endpoint_contract(client) -> None:
    response = client.post("/api/extract", json={"filename": "a.txt", "data": data_url(b"hello secret")})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == "hello secret"
    assert body["filename"] == "a.txt"
    assert "elapsed_ms" in body


def test_extract_endpoint_rejects_missing_payload(client) -> None:
    response = client.post("/api/extract", json={"filename": "", "data": ""})
    assert response.status_code == 400


def test_extract_endpoint_rejects_unsupported(client) -> None:
    response = client.post("/api/extract", json={"filename": "x.exe", "data": data_url(b"MZ")})
    assert response.status_code == 400
    assert "不支持" in response.json()["detail"]