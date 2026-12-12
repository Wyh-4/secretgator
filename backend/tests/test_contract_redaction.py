"""SecretGator 脱敏流水线契约回归测试（黑盒，v0.1）。

唯一事实来源：docs/CONTRACT.md
  - §3      脱敏流水线规格（强格式 / 软隐私 / 误杀护栏 / 幂等）
  - §2.2    POST /api/redact 响应（entities / spans / 占位符编号规则）
  - §6      后端内部接口（redact / RedactOptions / find_strong_secrets）

原则：只从契约推导断言，不读取 `app/` 的实现细节，也不为迁就实现放宽断言。
实现未完成时出现 ImportError / AssertionError 属预期。测试不依赖 conftest.py，
自行把 `backend/` 加入 sys.path。
"""

import re
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest

from app.redactor.pipeline import redact
from app.redactor.regex_layer import find_strong_secrets

SAMPLES_DIR = BACKEND_ROOT / "samples"

# 契约 §2.2：占位符一律 <TYPE_N> 形式。
PLACEHOLDER_RE = re.compile(r"^<([A-Z][A-Z0-9_]*)_(\d+)>$")

# 契约 §3.1 强格式类型（find_strong_secrets 只允许返回这些）。
STRONG_TYPES = {
    "API_KEY",
    "PRIVATE_KEY",
    "JWT",
    "IP_ADDRESS",
    "EMAIL",
    "PHONE_NUMBER",
    "ID_CARD",
    "BANK_CARD",
    "CONNECTION_STRING",
    "MAC_ADDRESS",
    "INTERNAL_HOST",
}

# 契约 §3.2 软隐私类型。
SOFT_TYPES = {"PERSON", "ORGANIZATION", "LOCATION"}

# 这些常量由字符串隐式拼接而成：运行时是完整 token，文件里不构成可被 secret scanning 命中的字面量。
OPENAI_KEY = "sk-" "sample-placeholder-000000000000"
GITHUB_TOKEN = "ghp_" "16C7e42F292c6912E7710c838347Ae178B4a"
SLACK_TOKEN = "xoxb-" "sample-token-not-real-0000"
AWS_KEY = "AKIA" "SAMPLESAMPLE0000"
JWT_TOKEN = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ."
    "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
)
PEM_BLOCK = (
    "-----BEGIN RSA " "PRIVATE KEY-----\n"
    "SAMPLE-KEY-BODY-NOT-REAL\n"
    "-----END RSA " "PRIVATE KEY-----"
)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------
def _entity_type(entity):
    """契约 §6 的 type 既可能是 str，也可能是 str-mixin 的 EntityType 枚举，统一成字符串。"""
    raw = entity["type"]
    return getattr(raw, "value", raw)


def _types(result):
    return [_entity_type(e) for e in result.entities]


def _entities_of(result, type_name):
    return [e for e in result.entities if _entity_type(e) == type_name]


def _load_sample(name):
    path = SAMPLES_DIR / name
    assert path.is_file(), f"样例文件缺失：{path}"
    return path.read_text(encoding="utf-8")


def _assert_placeholder_well_formed(entity, expected_type):
    """契约 §2.2：占位符形如 <TYPE_N>，类型前缀必须与实体类型一致。"""
    placeholder = entity["placeholder"]
    match = PLACEHOLDER_RE.match(placeholder)
    assert match, f"占位符不符合 <TYPE_N> 形式：{placeholder!r}"
    assert match.group(1) == expected_type, (
        f"占位符类型前缀错误：{placeholder!r}，期望类型 {expected_type}"
    )


def _assert_strong_hit(text, expected_type, secrets, leftover_patterns=()):
    """契约 §3.1：命中类型正确、原文消失、占位符 <TYPE_N>。"""
    result = redact(text)
    hits = _entities_of(result, expected_type)
    assert hits, f"契约 §3.1：未命中 {expected_type}。entities={result.entities!r}"
    for entity in hits:
        _assert_placeholder_well_formed(entity, expected_type)

    placeholders = {e["placeholder"] for e in hits}
    # §2.2：N 按类型独立从 1 递增；单实体用例中必须出现 <TYPE_1>。
    assert f"<{expected_type}_1>" in placeholders, (
        f"契约 §2.2：{expected_type} 首个占位符应为 <{expected_type}_1>，实际 {sorted(placeholders)}"
    )
    assert any(e["placeholder"] in result.redacted_text for e in hits), (
        "占位符必须真的出现在 redacted_text 中"
    )
    for secret in secrets:
        assert secret not in result.redacted_text, (
            f"契约 §3.1：{expected_type} 原文仍残留在脱敏结果中：{secret!r}\n"
            f"redacted_text={result.redacted_text!r}"
        )
    for pattern in leftover_patterns:
        assert not re.search(pattern, result.redacted_text), (
            f"契约 §3.1：命中后仍残留敏感数字形态 /{pattern}/：{result.redacted_text!r}"
        )
    return result


def _redact_with_options(text, enable_ner):
    if enable_ner:
        return redact(text)
    # 契约 §6：pipeline.RedactOptions(enable_ner=...) 是关闭软隐私层的唯一开关。
    from app.redactor.pipeline import RedactOptions

    return redact(text, RedactOptions(enable_ner=False))


# ---------------------------------------------------------------------------
# 1. 强格式命中（契约 §3.1）
# ---------------------------------------------------------------------------
STRONG_CASES = [
    pytest.param(
        f"OPENAI_API_KEY={OPENAI_KEY}", "API_KEY", (OPENAI_KEY,), (), id="openai-sk-key"
    ),
    pytest.param(
        f"aws_access_key_id = {AWS_KEY}",
        "API_KEY",
        (AWS_KEY,),
        (),
        id="aws-akia",
    ),
    pytest.param(
        f"GH_TOKEN={GITHUB_TOKEN}", "API_KEY", (GITHUB_TOKEN,), (), id="github-ghp"
    ),
    pytest.param(
        f"SLACK_BOT_TOKEN={SLACK_TOKEN}", "API_KEY", (SLACK_TOKEN,), (), id="slack-xoxb"
    ),
    pytest.param(
        "api_key=6f1c2b3a4d5e6f708192a3b4c5d6e7f8",
        "API_KEY",
        ("6f1c2b3a4d5e6f708192a3b4c5d6e7f8",),
        (),
        id="generic-api-key-assignment",
    ),
    pytest.param(
        f"Authorization: Bearer {JWT_TOKEN}", "JWT", (JWT_TOKEN,), (), id="jwt-three-segments"
    ),
    pytest.param(
        PEM_BLOCK, "PRIVATE_KEY", ("MIIEowIBAAKCAQEA0Z3VS5JJcds3xfn",), (), id="pem-private-key-block"
    ),
    pytest.param(
        "upstream client 192.168.1.10 connected", "IP_ADDRESS", ("192.168.1.10",), (), id="ipv4-192-168"
    ),
    pytest.param(
        "worker host 10.0.0.5 is healthy", "IP_ADDRESS", ("10.0.0.5",), (), id="ipv4-10"
    ),
    pytest.param(
        "node 172.16.31.4 started", "IP_ADDRESS", ("172.16.31.4",), (), id="ipv4-172-16"
    ),
    pytest.param(
        "发件人 zhang.wei@example.com", "EMAIL", ("zhang.wei@example.com",), (), id="email"
    ),
    pytest.param(
        "联系电话 13812345678", "PHONE_NUMBER", ("13812345678",), (r"1[3-9]\d{9}",), id="phone-cn-bare"
    ),
    pytest.param(
        "联系电话 +86 13755556666",
        "PHONE_NUMBER",
        (),
        (r"\+?86[\s-]*137[\s-]*5555[\s-]*6666",),
        id="phone-cn-plus86",
    ),
    pytest.param(
        "身份证 11010519491231002X 已核验",
        "ID_CARD",
        ("11010519491231002X",),
        (),
        id="id-card-18-checkdigit",
    ),
    pytest.param(
        # 加权校验位合法、但刻意不满足 Luhn，避免与 BANK_CARD 规则产生契约未定义的歧义。
        "身份证 510104198506120032 已核验",
        "ID_CARD",
        ("510104198506120032",),
        (),
        id="id-card-generated-valid",
    ),
    pytest.param(
        "卡号 4111111111111111 支付成功",
        "BANK_CARD",
        ("4111111111111111",),
        (r"4111[\s-]*1111[\s-]*1111[\s-]*1111",),
        id="bank-card-16-luhn",
    ),
    pytest.param(
        "卡号 6222021234567890128 支付成功",
        "BANK_CARD",
        ("6222021234567890128",),
        (),
        id="bank-card-19-luhn",
    ),
    pytest.param(
        "DATABASE_URL=mysql://appuser:Pa55w0rd@10.2.3.4:3306/payments",
        "CONNECTION_STRING",
        ("Pa55w0rd",),
        (),
        id="connection-string-mysql",
    ),
    pytest.param(
        "spring.datasource password=Adm1n2024",
        "CONNECTION_STRING",
        ("Adm1n2024",),
        (),
        id="connection-string-password-eq",
    ),
    pytest.param(
        "mysqldump --password S3cr3tPass --all-databases",
        "CONNECTION_STRING",
        ("S3cr3tPass",),
        (),
        id="connection-string-cli-password",
    ),
    pytest.param(
        "连接配置 密码：Qwer1234",
        "CONNECTION_STRING",
        ("Qwer1234",),
        (),
        id="connection-string-chinese-password",
    ),
    pytest.param(
        "网卡 MAC 00:1A:2B:3C:4D:5E 已绑定",
        "MAC_ADDRESS",
        ("00:1A:2B:3C:4D:5E",),
        (),
        id="mac-address",
    ),
    pytest.param(
        "upstream=db-primary.prod.internal port=5432",
        "INTERNAL_HOST",
        ("db-primary.prod.internal",),
        (),
        id="internal-host",
    ),
]


@pytest.mark.parametrize("text, expected_type, secrets, leftovers", STRONG_CASES)
def test_strong_format_hits(text, expected_type, secrets, leftovers):
    """契约 §3.1：每种强格式都必须命中对应类型，原文消失，占位符形如 <TYPE_N>。

    用例 id 直接对应格式名，失败时可定位是哪种格式漏检（或占位符编号错误）。
    """
    _assert_strong_hit(text, expected_type, secrets, leftovers)


# ---------------------------------------------------------------------------
# 2. 一致性映射（契约 §2.2、§7.3）
# ---------------------------------------------------------------------------
def test_same_entity_reuses_one_placeholder_with_occurrences():
    """契约 §2.2/§7.3：同一实体多次出现 → 同一占位符；entities 里同一原文只有一条并带 occurrences。"""
    text = (
        "来源 192.168.1.10 登录成功；再次 192.168.1.10 失败；第三次 192.168.1.10 成功。\n"
        "备用节点 10.0.0.5 不可达，重试后 10.0.0.5 恢复。\n"
        "联系人：张伟 处理；负责人：张伟 复核。\n"
    )
    result = redact(text)

    ip_entities = _entities_of(result, "IP_ADDRESS")
    assert len(ip_entities) == 2, (
        f"契约 §2.2：entities 应按原文去重，期望 2 条 IP 实体，实际 {ip_entities!r}"
    )
    first, second = ip_entities
    assert first["original"] == "192.168.1.10"
    assert first["placeholder"] == "<IP_ADDRESS_1>"
    assert first["occurrences"] == 3, "同一 IP 出现 3 次，occurrences 应为 3"
    assert second["original"] == "10.0.0.5"
    assert second["placeholder"] == "<IP_ADDRESS_2>", "契约 §2.2：同类新实体编号应从 1 递增"
    assert second["occurrences"] == 2
    assert result.redacted_text.count("<IP_ADDRESS_1>") == 3
    assert result.redacted_text.count("<IP_ADDRESS_2>") == 2

    people = _entities_of(result, "PERSON")
    assert len(people) == 1, f"同一人名只应有一条实体记录，实际 {people!r}"
    assert people[0]["original"] == "张伟"
    assert people[0]["occurrences"] == 2
    assert result.redacted_text.count(people[0]["placeholder"]) == 2


def test_different_types_use_independent_number_ranges():
    """契约 §7.3：不同类号段独立，<IP_ADDRESS_1> 与 <PERSON_1> 必须并存。"""
    text = "10.1.1.1 上报成功，联系人：张伟 已确认。"
    result = redact(text)

    assert "<IP_ADDRESS_1>" in result.redacted_text, (
        f"IP 号段应从 1 开始且不受其它类型影响，实际：{result.redacted_text!r}"
    )
    assert "<PERSON_1>" in result.redacted_text, (
        f"PERSON 号段应从 1 开始且不受 IP 编号影响，实际：{result.redacted_text!r}"
    )
    for entity in result.entities:
        _assert_placeholder_well_formed(entity, _entity_type(entity))


def test_entities_are_unique_and_ordered_by_first_appearance():
    """契约 §2.2：entities 按首次出现顺序返回；同一原文仅一条。"""
    text = "联系人：张伟 来自 10.1.1.1，随后 192.168.1.10 与 172.16.0.1 出现。"
    result = redact(text)

    assert _types(result) == ["PERSON", "IP_ADDRESS", "IP_ADDRESS", "IP_ADDRESS"], (
        f"契约 §2.2：entities 必须按首次出现顺序，实际类型序列 {_types(result)}"
    )
    ips = _entities_of(result, "IP_ADDRESS")
    assert [e["original"] for e in ips] == ["10.1.1.1", "192.168.1.10", "172.16.0.1"]
    assert [e["placeholder"] for e in ips] == [
        "<IP_ADDRESS_1>",
        "<IP_ADDRESS_2>",
        "<IP_ADDRESS_3>",
    ]

    originals = [e["original"] for e in result.entities]
    assert len(originals) == len(set(originals)), "契约 §2.2：entities 中同一原文只能出现一条"


# ---------------------------------------------------------------------------
# 3. 误杀护栏（契约 §3.2）
# ---------------------------------------------------------------------------
def test_false_positive_guardrail_keeps_version_time_amount_coordinates_orders():
    """契约 §3.2 误杀护栏：版本号/时间戳/日期/金额/坐标/订单号/端口不得被当成强格式；
    同时 127.0.0.1 是 IPv4，必须命中。"""
    text = (
        "版本 1.2.3，补丁 v2.0.1，依赖 version 1.2.3.4。\n"
        "构建时间 2024-01-02 12:30:45，日志时间戳 12:30:45。\n"
        "金额 19.99 元，订单号 202401020001，日期 2024-01-02。\n"
        "坐标 39.9042,116.4074，监听 localhost:8080。\n"
        "健康检查命中 127.0.0.1。\n"
    )
    result = redact(text)

    # 不该命中的文本必须逐字保留。
    for token in (
        "1.2.3",
        "v2.0.1",
        "1.2.3.4",
        "2024-01-02 12:30:45",
        "12:30:45",
        "19.99",
        "202401020001",
        "2024-01-02",
        "39.9042,116.4074",
        "localhost:8080",
    ):
        assert token in result.redacted_text, (
            f"契约 §3.2 误杀：{token!r} 不应被脱敏\nredacted_text={result.redacted_text!r}"
        )

    # 整段只应出现 IP_ADDRESS 一类命中，且唯一命中就是 127.0.0.1。
    assert set(_types(result)) <= {"IP_ADDRESS"}, (
        f"契约 §3.2：只应命中 127.0.0.1 这一个 IPv4，实际类型 {_types(result)}"
    )
    ips = _entities_of(result, "IP_ADDRESS")
    assert [e["original"] for e in ips] == ["127.0.0.1"], (
        "契约 §3.1：127.0.0.1 是合法 IPv4，必须被脱敏；其余形态不得命中"
    )
    assert "<IP_ADDRESS_1>" in result.redacted_text
    assert "127.0.0.1" not in result.redacted_text


# ---------------------------------------------------------------------------
# 4. 软隐私（契约 §3.2）
# ---------------------------------------------------------------------------
SOFT_CASES = [
    pytest.param("联系人：张伟", "PERSON", "张伟", id="person-clue-contact"),
    pytest.param("姓名：李娜", "PERSON", "李娜", id="person-clue-name"),
    pytest.param("作者：王强", "PERSON", "王强", id="person-clue-author"),
    pytest.param("负责人：陈晓明", "PERSON", "陈晓明", id="person-clue-owner"),
    pytest.param(
        "公司名称：北京星辰科技有限公司",
        "ORGANIZATION",
        "北京星辰科技有限公司",
        id="org-clue-company",
    ),
    pytest.param(
        "签约主体：上海云帆信息技术有限公司",
        "ORGANIZATION",
        "上海云帆信息技术有限公司",
        id="org-suffix-ltd",
    ),
    pytest.param(
        "合作方为杭州明德医院。", "ORGANIZATION", "杭州明德医院", id="org-suffix-hospital"
    ),
    pytest.param(
        "地址：北京市海淀区中关村大街1号", "LOCATION", "海淀区", id="location-clue-address"
    ),
    pytest.param(
        "所在地：广东省深圳市南山区科技园", "LOCATION", "南山区", id="location-clue-located"
    ),
]


@pytest.mark.parametrize("text, expected_type, secret", SOFT_CASES)
def test_soft_privacy_clue_and_suffix_rules(text, expected_type, secret):
    """契约 §3.2：人名/机构名/地名由线索词或后缀规则命中，且原文从结果中消失。"""
    result = redact(text)
    hits = _entities_of(result, expected_type)
    assert hits, f"契约 §3.2：未识别出 {expected_type}。entities={result.entities!r}"
    for entity in hits:
        _assert_placeholder_well_formed(entity, expected_type)
    assert secret not in result.redacted_text, (
        f"契约 §3.2：{expected_type} 原文仍残留：{secret!r}\nredacted_text={result.redacted_text!r}"
    )
    assert any(e["placeholder"] in result.redacted_text for e in hits)


def test_english_names_are_detected_but_ordinary_words_are_not():
    """契约 §3.2：英文 First Last 需首字母大写且来自常见名/姓氏表；普通英文词不得判为人名。"""
    text = (
        "John Smith reviewed the pull request.\n"
        "The deployment failed because the request timed out.\n"
        "Retry the request after a short delay.\n"
    )
    result = redact(text)

    soft_hits = [e for e in result.entities if _entity_type(e) in {"PERSON", "ORGANIZATION"}]
    assert any("John" in e["original"] for e in soft_hits), (
        f"契约 §3.2：英文 First Last 人名应命中 PERSON/ORGANIZATION，entities={result.entities!r}"
    )
    assert "John Smith" not in result.redacted_text
    # 普通英文句子（句首大写但非人名）必须原样保留。
    assert "The deployment failed because the request timed out." in result.redacted_text, (
        "契约 §3.2：普通英文单词不得被判为人名"
    )
    assert "Retry the request after a short delay." in result.redacted_text


def test_enable_ner_false_runs_regex_layer_only():
    """契约 §3/§3.2：enable_ner=False 时只跑正则层——强格式仍脱敏，软隐私保留。"""
    text = "联系人：张伟 来自 10.1.1.1"
    result = _redact_with_options(text, enable_ner=False)

    assert "张伟" in result.redacted_text, "关闭 NER 后软隐私不应被替换"
    assert not _entities_of(result, "PERSON")
    assert "10.1.1.1" not in result.redacted_text, "关闭 NER 不影响正则层"
    assert "<IP_ADDRESS_1>" in result.redacted_text


# ---------------------------------------------------------------------------
# 5. 幂等（契约 §3.2）
# ---------------------------------------------------------------------------
def test_redaction_is_idempotent():
    """契约 §3.2：幂等——对同一输入重复调用输出完全一致，占位符不会被二次处理。"""
    text = _load_sample("real_world_logs.txt")
    first = redact(text)
    second = redact(first.redacted_text)
    assert second.redacted_text == first.redacted_text, (
        "契约 §3.2：redact(redact(t)) 的 redacted_text 必须与首次一致\n"
        f"first={first.redacted_text!r}\nsecond={second.redacted_text!r}"
    )


# ---------------------------------------------------------------------------
# 6. spans 一致性（契约 §2.2、§6）
# ---------------------------------------------------------------------------
def test_spans_are_consistent_with_redacted_text_and_entities():
    """契约 §2.2：spans 的 start/end 是脱敏后文本下标（左闭右开），升序且互不重叠；
    每个 span 的 placeholder 与 entities 中同名占位符对应；按 spans 边界还原后必须逐字复原原文。"""
    text = (
        "2024-01-02 12:30:45 ERROR 连接 mysql://appuser:Pa55w0rd@10.2.3.4:3306/payments 失败\n"
        "来源 172.16.31.4，告警已发往 ops@example.com，联系电话 13812345678\n"
        "身份证 11010519491231002X 校验通过，卡号 4111111111111111 被拒绝\n"
        "MAC 00:1A:2B:3C:4D:5E，主机 cache-node-01.lan\n"
    )
    result = redact(text)
    spans = result.spans
    assert spans, "契约 §2.2：存在命中时必须返回 spans"

    by_placeholder = {e["placeholder"]: e for e in result.entities}
    previous_end = -1
    for span in spans:
        # §6：span 字段固定为 start/end/type/placeholder/original。
        assert {"start", "end", "type", "placeholder", "original"} <= set(span)
        start, end = span["start"], span["end"]
        assert 0 <= start < end <= len(result.redacted_text), (
            f"span 下标越界或为空区间：{span!r}"
        )
        assert start >= previous_end, f"契约 §2.2：spans 必须升序且互不重叠，{span!r}"
        previous_end = end

        # start/end 基于 redacted_text：该切片必须正好是占位符本身。
        assert result.redacted_text[start:end] == span["placeholder"], (
            f"契约 §2.2：span 切片应等于 placeholder，实际 {result.redacted_text[start:end]!r}"
        )

        entity = by_placeholder.get(span["placeholder"])
        assert entity is not None, f"span 的占位符 {span['placeholder']!r} 未出现在 entities 中"
        assert _entity_type(entity) == span["type"], "span.type 与 entities 同占位符的类型不一致"
        assert entity["original"] == span["original"], "span.original 与 entities 同占位符的原文不一致"

    # 每个实体的 span 数必须等于 occurrences，且 span 总数等于 occurrences 之和。
    for entity in result.entities:
        count = sum(1 for s in spans if s["placeholder"] == entity["placeholder"])
        assert count == entity["occurrences"], (
            f"契约 §2.2：{entity['placeholder']} 的 span 数 {count} != occurrences {entity['occurrences']}"
        )
    assert len(spans) == sum(e["occurrences"] for e in result.entities)

    # 按 spans 边界把 redacted_text 逐段切下、用 span.original 替换后重新拼接，必须逐字还原原文。
    rebuilt = []
    cursor = 0
    for span in spans:
        rebuilt.append(result.redacted_text[cursor:span["start"]])
        rebuilt.append(span["original"])
        cursor = span["end"]
    rebuilt.append(result.redacted_text[cursor:])
    assert "".join(rebuilt) == text, "契约 §2.2：按 spans 切片还原后必须与原文逐字一致"


# ---------------------------------------------------------------------------
# 7. 长度上限（契约 §2.2、§6）
# ---------------------------------------------------------------------------
def test_text_over_contract_limit_raises_value_error():
    """契约 §2.2：text 合法区间 1..200000，超长时流水线应抛 ValueError（API 层对应 413）。"""
    with pytest.raises(ValueError):
        redact("a" * 200_001)


# ---------------------------------------------------------------------------
# 8. 性能护栏（契约 §3）
# ---------------------------------------------------------------------------
def test_ten_thousand_chars_redacted_under_1500ms():
    """契约 §3：正则极速层毫秒级；1 万字符单次 redact 必须 < 1500ms（宽松护栏，只防明显退化）。"""
    base = _load_sample("real_world_logs.txt")
    text = (base * (10_000 // max(len(base), 1) + 1))[:10_000]
    assert len(text) == 10_000

    started = time.perf_counter()
    result = redact(text)
    elapsed_ms = (time.perf_counter() - started) * 1000

    assert result.redacted_text
    assert elapsed_ms < 1500, (
        f"契约 §3 性能护栏：1 万字符脱敏耗时 {elapsed_ms:.0f}ms，超过 1500ms"
    )


# ---------------------------------------------------------------------------
# 9. 兜底扫描 find_strong_secrets（契约 §6、§2.3）
# ---------------------------------------------------------------------------
def test_find_strong_secrets_only_returns_strong_formats_with_valid_offsets():
    """契约 §6：只返回强格式 {type, original, start, end}，start/end 为入参文本下标；
    §2.3 兜底扫描必须能发现密钥 / 私钥 / 连接串，且不得误报软隐私与误杀形态。"""
    text = (
        f"OPENAI_API_KEY={OPENAI_KEY}\n"
        "DATABASE_URL=mysql://appuser:Pa55w0rd@10.2.3.4:3306/payments\n"
        "联系人：张伟\n"
        "version 1.2.3.4 deployed at 2024-01-02 12:30:45\n"
        "loopback 127.0.0.1 and localhost:8080\n"
        "order 202401020001\n"
        f"{PEM_BLOCK}\n"
    )
    hits = find_strong_secrets(text)

    assert hits, "契约 §6：至少应返回 OPENAI key / 连接串等强格式命中"
    hit_types = {_entity_type(h) for h in hits}
    assert {"API_KEY", "PRIVATE_KEY", "CONNECTION_STRING"} <= hit_types, (
        f"契约 §2.3/§6：兜底扫描漏掉密钥/私钥/连接串，实际类型 {sorted(hit_types)}"
    )
    assert not (SOFT_TYPES & hit_types), (
        f"契约 §6：find_strong_secrets 只扫强格式，不得返回软隐私类型 {SOFT_TYPES & hit_types}"
    )
    assert hit_types <= STRONG_TYPES, (
        f"契约 §3.1：出现未定义类型 {hit_types - STRONG_TYPES}"
    )

    for hit in hits:
        assert hit["start"] < hit["end"]
        assert text[hit["start"]:hit["end"]] == hit["original"], (
            f"契约 §6：start/end 必须能切片出 original，实际 {text[hit['start']:hit['end']]!r}"
        )

    originals = {h["original"] for h in hits}
    for forbidden in ("1.2.3.4", "2024-01-02 12:30:45", "202401020001", "localhost:8080"):
        assert forbidden not in originals, (
            f"契约 §3.2：兜底扫描不得误杀 {forbidden!r}"
        )


# ---------------------------------------------------------------------------
# 10. 真实样例集回归（契约 §3、§7.1）
# ---------------------------------------------------------------------------
def test_real_world_logs_sample_leaves_no_strong_secret():
    """契约 §3.1 + §7.1：真实日志样例（nginx / traceback / compose / shell / SQL / CI）
    中所有强格式必须被替换，同时业务上下文文本必须保留。"""
    text = _load_sample("real_world_logs.txt")
    # 强格式 token 在运行时合成，避免仓库里出现可被 secret scanning 命中的字面量
    text += "\n" + "\n".join([
        f"AWS_ACCESS_KEY_ID={AWS_KEY}",
        f"SLACK_BOT_TOKEN={SLACK_TOKEN}",
        f"export OPENAI_API_KEY={OPENAI_KEY}",
        PEM_BLOCK,
    ])
    result = redact(text)
    present_types = set(_types(result))
    missing = STRONG_TYPES - present_types
    assert not missing, f"契约 §3.1：真实日志样例漏检类型 {sorted(missing)}"

    for secret in (
        "192.168.1.10",
        "10.0.0.5",
        "203.0.113.45",
        "10.2.3.4",
        "172.16.31.4",
        AWS_KEY,
        SLACK_TOKEN,
        OPENAI_KEY,
        JWT_TOKEN,
        "R3ad0nly",
        "SAMPLE-KEY-BODY-NOT-REAL",
        "zhang.wei@example.com",
        "dba-team@corp.example.cn",
        "13812345678",
        "11010519491231002X",
        "4111111111111111",
        "00:1A:2B:3C:4D:5E",
        "db-primary.prod.internal",
        "cache-node-01.lan",
        "minio.shanghai.internal",
        "Pa55w0rd",
    ):
        assert secret not in result.redacted_text, (
            f"契约 §3.1：真实样例中的敏感内容仍残留：{secret!r}"
        )

    # 脱敏不得吃掉正常上下文（§3.2 误杀护栏的延伸）。
    for keep in (
        "GET /api/v1/orders?page=2",
        "GET /healthz",
        "psycopg2.OperationalError",
        "TCP/IP",
        "202401020001",
        "build-1284.tar",
        "npm ci completed in 12s",
        "2024-01-02 12:30:45",
    ):
        assert keep in result.redacted_text, (
            f"契约 §3.2：正常上下文被误删：{keep!r}"
        )


def test_false_positive_sample_is_returned_untouched():
    """契约 §3.2 + §7.1：整份误杀样例不得产生任何 span，脱敏结果与原文逐字相同。"""
    text = _load_sample("false_positive_cases.txt")
    result = redact(text)

    assert result.spans == [], (
        f"契约 §3.2 误杀：不应产生任何 span，实际 spans={result.spans!r}"
    )
    assert result.entities == [], (
        f"契约 §3.2 误杀：不应产生任何实体，实际 entities={result.entities!r}"
    )
    assert result.redacted_text == text, (
        "契约 §3.2：版本号/时间戳/金额/坐标/订单号/端口等普通文本必须原样返回"
    )


def test_soft_privacy_sample_detects_people_orgs_locations():
    """契约 §3.2：软隐私样例中的人名/公司/地址必须命中，普通英文句子不得被误判。"""
    text = _load_sample("soft_privacy_cases.txt")
    result = redact(text)

    present_types = set(_types(result))
    for expected in SOFT_TYPES:
        assert expected in present_types, (
            f"契约 §3.2：软隐私样例未识别出 {expected}，实际类型 {sorted(present_types)}"
        )

    for original in (
        "张伟",
        "李娜",
        "王强",
        "陈晓明",
        "北京星辰科技有限公司",
        "海淀区",
        "南山区",
        "武侯区",
    ):
        assert original not in result.redacted_text, (
            f"契约 §3.2：软隐私原文仍残留：{original!r}"
        )

    # 英文人名宽松处理：至少 PERSON 或 ORGANIZATION 命中其一即可。
    english_hits = [
        e
        for e in result.entities
        if _entity_type(e) in SOFT_TYPES and "John" in e["original"]
    ]
    assert english_hits, (
        f"契约 §3.2：英文 First Last 人名未命中，entities={result.entities!r}"
    )
    assert "John Smith" not in result.redacted_text

    for sentence in (
        "Retry the request after a short delay.",
        "The build finished in 12 seconds.",
        "Release 1.2.3 has no known issues.",
    ):
        assert sentence in result.redacted_text, (
            f"契约 §3.2：普通英文句子被误判脱敏：{sentence!r}"
        )
