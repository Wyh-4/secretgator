"""脱敏流水线单元测试（实现方视角，覆盖契约 §3 的硬性要求）。"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from app.redactor.pipeline import MAX_TEXT_LENGTH, RedactOptions, redact

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"

SAMPLE_LOG = """2026-01-02 12:30:45,123 ERROR [worker-3] Failed to connect to 10.20.30.40:5432
Traceback (most recent call last):
  File "/app/db.py", line 42, in connect
    raise OperationalError("could not connect to server: timeout")
psycopg2.OperationalError: connection to server at "db.prod.internal" (10.20.30.40) failed
DB_URL=postgresql://app_user:S3cretP%40ss@10.20.30.40:5432/orders
OPENAI_API_KEY=sk-proj-sample-placeholder-000000
SMTP user: ops@example.com, phone 13912345678
联系人：李雷，身份证 11010519491231002X，公司名称：杭州云栖科技有限公司
地址：浙江省杭州市西湖区文三路 100 号
version 1.2.3.4 build 202401020001 elapsed 12:30:45 price 19.99 coord 39.9042,116.4074
"""


def test_strong_formats_are_redacted() -> None:
    result = redact(SAMPLE_LOG)
    text = result.redacted_text
    for secret in (
        "10.20.30.40",
        "db.prod.internal",
        "postgresql://app_user:S3cretP%40ss@10.20.30.40:5432/orders",
        "sk-proj-sample-placeholder-000000",
        "ops@example.com",
        "13912345678",
        "11010519491231002X",
    ):
        assert secret not in text, f"{secret} 未被脱敏"
    for placeholder in ("<IP_ADDRESS_1>", "<INTERNAL_HOST_1>", "<API_KEY_1>", "<EMAIL_1>", "<PHONE_NUMBER_1>", "<ID_CARD_1>"):
        assert placeholder in text, f"缺少占位符 {placeholder}"


def test_false_positives_are_kept() -> None:
    result = redact(SAMPLE_LOG, RedactOptions(enable_ner=True))
    text = result.redacted_text
    for benign in ("1.2.3.4", "202401020001", "12:30:45", "19.99", "39.9042,116.4074", "2026-01-02"):
        assert benign in text, f"误杀：{benign} 被脱敏"
    assert "version 1.2.3.4" in text


def test_consistency_and_independent_numbering() -> None:
    text = "10.0.0.1 出现两次：10.0.0.1，另一台 10.0.0.2，联系人：王芳，王芳又来了"
    result = redact(text)
    by_original = {entity["original"]: entity for entity in result.entities}
    assert by_original["10.0.0.1"]["placeholder"] == "<IP_ADDRESS_1>"
    assert by_original["10.0.0.1"]["occurrences"] == 2
    assert by_original["10.0.0.2"]["placeholder"] == "<IP_ADDRESS_2>"
    assert by_original["王芳"]["placeholder"] == "<PERSON_1>"  # 独立号段，不受 IP 影响
    assert result.redacted_text.count("<IP_ADDRESS_1>") == 2


def test_same_original_reuses_placeholder_case_insensitive() -> None:
    result = redact("mail Ops@Example.com 和 ops@example.com 是同一人")
    emails = [e for e in result.entities if e["type"] == "EMAIL"]
    assert len(emails) == 1
    assert emails[0]["occurrences"] == 2


def test_bank_card_not_lost_adjacent_to_stray_digits() -> None:
    """卡号前后被空格分隔的杂散数字，不应让整段 Luhn 校验失败而漏脱敏。

    回归：property-based fuzz（test_properties.py::test_no_leak_bank_card）发现的
    真实漏报——贪婪正则会吞掉 "卡号 0" 或 "1 卡号" 里的相邻数字。
    """
    for text in ("卡号 4111111111111111 0", "1 4111111111111111"):
        result = redact(text)
        assert "4111111111111111" not in result.redacted_text, f"{text!r} 卡号残留"
        assert "<BANK_CARD_1>" in result.redacted_text


def test_spans_rebuild_redacted_text() -> None:
    result = redact(SAMPLE_LOG)
    rebuilt: list[str] = []
    cursor = 0
    for span in result.spans:
        rebuilt.append(result.redacted_text[cursor : span["start"]])
        rebuilt.append(span["placeholder"])
        cursor = span["end"]
    rebuilt.append(result.redacted_text[cursor:])
    assert "".join(rebuilt) == result.redacted_text
    # spans 升序、互不重叠
    starts = [s["start"] for s in result.spans]
    assert starts == sorted(starts)
    for prev, nxt in zip(result.spans, result.spans[1:]):
        assert prev["end"] <= nxt["start"]


def test_spans_use_utf16_offsets_for_emoji() -> None:
    """契约 §2.2：spans 是 UTF-16 码元下标，emoji 不应导致高亮错位。"""
    text = "😀😀 服务器 10.1.2.3 故障 😀 时间 12:30:45"
    result = redact(text)
    assert result.spans, "未命中 IP"
    encoded = result.redacted_text.encode("utf-16-le")
    for span in result.spans:
        sliced = encoded[span["start"] * 2 : span["end"] * 2].decode("utf-16-le")
        assert sliced == span["placeholder"]


def test_idempotent() -> None:
    first = redact(SAMPLE_LOG)
    second = redact(first.redacted_text)
    assert second.redacted_text == first.redacted_text
    assert second.entities == []


def test_ner_can_be_disabled() -> None:
    text = "联系人：张伟，地址：北京市海淀区中关村大街1号"
    with_ner = redact(text)
    assert "<PERSON_1>" in with_ner.redacted_text
    without_ner = redact(text, RedactOptions(enable_ner=False))
    assert "张伟" in without_ner.redacted_text


def test_oversize_raises() -> None:
    with pytest.raises(ValueError):
        redact("a" * (MAX_TEXT_LENGTH + 1))


def test_empty_text() -> None:
    result = redact("")
    assert result.redacted_text == ""
    assert result.entities == []
    assert result.stats["total"] == 0


def test_performance_budget() -> None:
    text = SAMPLE_LOG * 40  # 约 1 万字符
    started = time.perf_counter()
    redact(text)
    elapsed_ms = (time.perf_counter() - started) * 1000
    assert elapsed_ms < 1500, f"脱敏耗时 {elapsed_ms:.0f}ms 超过 1500ms 预算"


def test_soft_privacy_shapes() -> None:
    text = "由张伟负责，联系 13800001111，John Smith 也参与，公司是北京星辰科技有限公司。"
    result = redact(text)
    kinds = {e["type"] for e in result.entities}
    assert "PERSON" in kinds
    assert "ORGANIZATION" in kinds
    assert "PHONE_NUMBER" in kinds


def test_resume_style_soft_privacy() -> None:
    """简历场景：姓名紧跟岗位、职位字尾粘人名、英文全大写姓氏、微信号。"""
    text = (
        "李思远\n求职意向：运维工程师\n"
        "运维工程师王雨寒求职意向：SRE\n"
        "WANG Yuhan  电话 13900002222\n"
        "微信：lisi_yuan2024  邮箱 lisi.yuan@example.com\n"
    )
    result = redact(text)
    kinds = {e["type"] for e in result.entities}
    assert "PERSON" in kinds
    assert "WECHAT" in kinds
    assert "EMAIL" in kinds  # 邮箱紧贴中文时也必须命中
    assert "lisi_yuan2024" not in result.redacted_text
    assert "王雨寒" not in result.redacted_text
    assert "WANG Yuhan" not in result.redacted_text


def test_resume_sample_regression() -> None:
    """真实简历结构的合成样例：强格式 + 软隐私一次跑通，且不误杀版本号/时间/坐标。"""
    sample = (SAMPLES_DIR / "resume_synthetic.txt").read_text(encoding="utf-8")
    result = redact(sample)
    kinds = {e["type"] for e in result.entities}
    for expected in (
        "PERSON",
        "ORGANIZATION",
        "LOCATION",
        "EMAIL",
        "PHONE_NUMBER",
        "WECHAT",
        "IP_ADDRESS",
        "CONNECTION_STRING",
        "JWT",
        # 简历/证件类（本轮新增）
        "BIRTH_DATE",
        "AGE",
        "MAJOR",
        "CERTIFICATE",
        "STUDENT_ID",
        "QQ",
    ):
        assert expected in kinds, f"简历样例漏检 {expected}"
    for secret in (
        "13900001234",
        "lisi.yuan@example.com",
        "lisi_yuan2024",
        "10.20.30.40",
        "ops.prod.internal",
        "Pa55w0rd",
        "西安交通工程学院",
        "通信与人工智能学院",
        "大数据管理与应用",
        "2005.06.14",
        "2025SXGL0534",
        "XBS-25-3149",
        "20240101",
        "123456789",
    ):
        assert secret not in result.redacted_text, f"{secret} 残留"
    for benign in ("v1.2.3", "2024-01-02 12:30:45", "39.9042,116.4074"):
        assert benign in result.redacted_text, f"误杀 {benign}"


def test_resume_cue_forms() -> None:
    """简历常见字段：出生/年龄/学号/证书编号/QQ/院系/专业 都要命中，且同一值编号一致。"""
    text = (
        "姓名：李雷\n"
        "出生日期：2000.1.2  年龄：25\n"
        "学号：2023123456  证书编号：XBS-25-3149\n"
        "QQ：12345678  院系：通信与人工智能学院  专业：通信工程\n"
        "学号：2023123456\n"
    )
    result = redact(text)
    kinds = {e["type"] for e in result.entities}
    for expected in ("PERSON", "BIRTH_DATE", "AGE", "STUDENT_ID", "CERTIFICATE", "QQ", "ORGANIZATION", "MAJOR"):
        assert expected in kinds, f"漏检 {expected}"
    for secret in ("2000.1.2", "2023123456", "XBS-25-3149", "12345678", "通信与人工智能学院", "通信工程"):
        assert secret not in result.redacted_text, f"{secret} 残留"
    # 同一学号出现两次必须复用同一个占位符
    assert result.redacted_text.count("<STUDENT_ID_1>") == 2
    assert "<STUDENT_ID_2>" not in result.redacted_text


def test_bare_sendgrid_api_key_is_redacted() -> None:
    """SendGrid keys (SG.<22>.<43>) leaked when they appeared bare in a log.

    They were only caught inside an api_key=... assignment or a Bearer
    header; a bare key in an error line survived redaction and the
    find_strong_secrets guard. Synthesized at runtime, low entropy.
    """
    from app.redactor.regex_layer import find_strong_secrets

    key = "SG." + "A" * 22 + "." + "B" * 43
    result = redact(f"mail delivery failed, key {key} rejected by upstream")
    assert key not in result.redacted_text
    assert "<API_KEY_1>" in result.redacted_text
    assert [hit["type"] for hit in find_strong_secrets(f"key {key}")] == ["API_KEY"]


def test_sendgrid_near_misses_are_kept() -> None:
    """Wrong segment lengths must not be redacted (no false positives)."""
    for benign in (
        "SG." + "A" * 21 + "." + "B" * 43,
        "SG." + "A" * 22 + "." + "B" * 42,
        "SG." + "A" * 22 + "." + "B" * 44,
        "SG.short.example",
    ):
        result = redact(f"reference {benign} in the log")
        assert benign in result.redacted_text, f"误杀：{benign}"
