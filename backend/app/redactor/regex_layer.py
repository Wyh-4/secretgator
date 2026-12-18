"""正则极速层：强格式隐私的毫秒级识别。

契约：docs/CONTRACT.md §3.1。所有候选必须通过 validators 校验才算命中，
宁可漏、不可误杀——版本号、时间戳、坐标、订单号都不该被脱敏。
"""

from __future__ import annotations

import re

from app.redactor.types import Candidate, EntityType
from app.redactor.validators import (
    is_valid_cn_mobile,
    is_valid_email,
    is_valid_id_card,
    is_valid_ipv4,
    is_valid_ipv6,
    is_valid_mac,
    is_valid_sendgrid_key,
    looks_like_jwt,
    luhn_valid,
    normalize_phone,
)

# 兜底防呆使用的"强格式"类型集合：这些内容出现在待分析文本里说明脱敏失败。
GUARD_TYPES: frozenset[EntityType] = frozenset(
    {
        EntityType.API_KEY,
        EntityType.PRIVATE_KEY,
        EntityType.JWT,
        EntityType.CONNECTION_STRING,
        EntityType.ID_CARD,
        EntityType.BANK_CARD,
        EntityType.EMAIL,
        EntityType.PHONE_NUMBER,
        EntityType.WECHAT,
        EntityType.QQ,
        EntityType.BIRTH_DATE,
        EntityType.CERTIFICATE,
        EntityType.STUDENT_ID,
    }
)


# ------------------------------------------------------------------ 模式表

_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY-----[\s\S]{0,20000}?-----END [A-Z0-9 ]{0,40}PRIVATE KEY-----"
)

_JWT_RE = re.compile(r"(?<![A-Za-z0-9_\-])(eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,})(?![A-Za-z0-9_\-])")

_API_KEY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![A-Za-z0-9])(sk-(?:ant-|proj-|svcacct-)?[A-Za-z0-9_\-]{20,})(?![A-Za-z0-9_\-])"),
    re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"),
    re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{30,})\b"),
    re.compile(r"\b(github_pat_[A-Za-z0-9_]{40,})\b"),
    re.compile(r"\b(glpat-[A-Za-z0-9_\-]{20,})\b"),
    re.compile(r"\b(xox[baprs]-[A-Za-z0-9\-]{10,})\b"),
    re.compile(r"\b(AIza[0-9A-Za-z_\-]{30,})\b"),
    re.compile(r"\b((?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,})\b"),
    re.compile(r"\b(hf_[A-Za-z0-9]{30,})\b"),
    re.compile(r"\b(npm_[A-Za-z0-9]{30,})\b"),
    re.compile(r"\b(pypi-[A-Za-z0-9_\-]{40,})\b"),
    re.compile(r"\b(dckr_pat_[A-Za-z0-9_\-]{20,})\b"),
)

# Broad candidate shape; validators.is_valid_sendgrid_key enforces the exact
# 22/43 segment lengths so near-miss strings are not redacted.
_SENDGRID_KEY_RE = re.compile(
    r"(?<![A-Za-z0-9_\-])(SG\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+)(?![A-Za-z0-9_\-])"
)

_API_KEY_ASSIGN_RE = re.compile(
    r"(?<![A-Za-z0-9.])(?:api[_-]?key|apikey|access[_-]?key|secret[_-]?key|aws[_-]?secret[_-]?access[_-]?key|secret[_-]?access[_-]?key|auth[_-]?token|client[_-]?secret|secret)"
    r"\b\s*[:=]\s*(?:[\"'])?([A-Za-z0-9_\-\./+=]{12,})(?:[\"'])?",
    re.IGNORECASE,
)

_BEARER_RE = re.compile(r"\bBearer\s+([A-Za-z0-9\-\._~\+/]{20,})")

_DB_URL_RE = re.compile(
    r"\b(?:(?:mysql|mariadb|postgres(?:ql)?|redis|rediss|mongodb(?:\+srv)?|amqp|amqps|mssql|sqlserver"
    r"|clickhouse|elasticsearch|kafka|cassandra|neo4j|influxdb|ftp|sftp|smb|ldap|ldaps)://"
    r"|jdbc:[a-z]+://)"
    r"[^\s\"'<>`]+"
)

_PASSWORD_ASSIGN_RE = re.compile(
    r"(?<![A-Za-z0-9.])(?:password|passwd|pwd|passphrase|secret_pass)\b\s*[:=]\s*[\"']?([^\s\"',;]{3,64})[\"']?",
    re.IGNORECASE,
)
_PASSWORD_FLAG_RE = re.compile(r"(?<![\w-])--(?:password|passwd|pass|pwd)[=\s]+([^\s\"',;]{3,64})", re.IGNORECASE)
_PASSWORD_CN_RE = re.compile(r"密码\s*[:：=]\s*([^\s，。；;、]{3,64})")

_ID_18_RE = re.compile(
    r"(?<![0-9])([1-9]\d{5}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx])(?![0-9])"
)
_ID_15_RE = re.compile(
    r"(?<![0-9])([1-9]\d{5}\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3})(?![0-9])"
)

_BANK_CARD_RUN_RE = re.compile(r"(?<![0-9])([0-9]+(?:[ -][0-9]+)*)(?![0-9])")

_PHONE_RE = re.compile(r"(?<![0-9])(?:\+?86[-\s]?)?(1[3-9]\d[-\s]?\d{4}[-\s]?\d{4})(?![0-9])")

_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+\-])([A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,24})(?![A-Za-z0-9\-])"
)

# 微信号/WeChat ID：必须有明确线索词，避免把普通英文单词当账号
_WECHAT_RE = re.compile(
    r"(?:微信|微信号|WeChat|Weixin|WX)\s*(?:ID|id|号)?\s*[:：=]?\s*([A-Za-z][A-Za-z0-9_\-]{5,19})"
)

# 简历/证件类线索正则：只在这些线索词后面命中，避免把普通日期、订单号误杀
_BIRTH_DATE_RE = re.compile(
    r"(?:出生日期|出生年月|出生时间|生日|出生于|出生)\s*[:：]?\s*"
    r"((?:\d{4})\s*[.\-/年]\s*\d{1,2}(?:\s*[.\-/月]\s*\d{1,2}\s*日?)?)"
)
_AGE_RE = re.compile(r"(?:年龄|年纪)\s*[:：]?\s*(\d{1,2})\s*岁?")
_CERTIFICATE_RE = re.compile(
    r"(?:证书编号|证书号|获奖编号|资格证号)\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9\-_/]{5,30})"
)
_STUDENT_ID_RE = re.compile(r"(?:学号|学籍号|工号|员工号)\s*[:：]?\s*([A-Za-z0-9]{4,20})")
_QQ_RE = re.compile(r"(?:QQ号|QQ号码|QQ|qq|扣扣)\s*[:：号]?\s*(\d{5,12})")

_IPV4_RE = re.compile(r"(?<![0-9.])((?:\d{1,3}\.){3}\d{1,3})(?![0-9])")

_IPV6_RE = re.compile(r"(?<![0-9A-Za-z:.])((?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4})(?![0-9A-Za-z:.])")

_MAC_RE = re.compile(r"(?<![0-9A-Za-z])((?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2})(?![0-9A-Za-z])")

_INTERNAL_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9@.\-])((?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+"
    r"(?:internal|local|corp|lan|intra|intranet))(?![A-Za-z0-9\-])",
    re.IGNORECASE,
)

# 版本号上下文：紧邻的前缀出现这些词时，形似 IP 的四段数字按版本号放过。
_VERSION_CONTEXT_RE = re.compile(
    r"(?i)(?:version|ver\.?|build|release|revision|rev\.?|版本|发布|v)\s*[:=]?\s*$"
)

_EMAIL_LIKE_RE = re.compile(r"^[^@\s]+@[^@\s]+$")


def _find_bank_cards(text: str) -> list[Candidate]:
    """在 digit-run 内找最长且 Luhn 合法的银行卡窗口。

    贪婪正则会把 "1000000000000008 0" 或 "1 1000000000000008" 这类
    "卡号 + 相邻杂散数字（用空格/连字符分隔）" 当成一个更大的数字串，
    整段 Luhn 校验失败后合法卡号就漏脱敏。这里把 run 按分隔符切成数字组，
    在组边界上滑窗找 16-19 位且 Luhn 合法的窗口，绝不在连续数字串内部
    切子串，避免把更长编号误判成银行卡。
    """
    hits: list[Candidate] = []
    for match in _BANK_CARD_RUN_RE.finditer(text):
        run_start = match.start(1)
        raw = match.group(1)
        groups = [(m.start(), m.end()) for m in re.finditer(r"[0-9]+", raw)]
        n = len(groups)
        for length in range(n, 0, -1):
            found = False
            for i in range(n - length + 1):
                j = i + length - 1
                digits = "".join(raw[groups[k][0] : groups[k][1]] for k in range(i, j + 1))
                if 16 <= len(digits) <= 19 and luhn_valid(digits) and not is_valid_id_card(digits):
                    start = run_start + groups[i][0]
                    end = run_start + groups[j][1]
                    hits.append(
                        Candidate(
                            start=start,
                            end=end,
                            entity_type=EntityType.BANK_CARD,
                            text=text[start:end],
                        )
                    )
                    found = True
                    break
            if found:
                break
    return hits


# ------------------------------------------------------------------ 主入口


def find_all(text: str) -> list[Candidate]:
    """返回全部强格式候选（未做重叠消解）。"""
    hits: list[Candidate] = []

    def add(match: re.Match[str], entity_type: EntityType, group: int = 0) -> None:
        try:
            start, end = match.span(group)
        except IndexError:  # pragma: no cover - 防御
            return
        if start < 0 or end <= start:
            return
        hits.append(Candidate(start=start, end=end, entity_type=entity_type, text=text[start:end]))

    # 私钥整块最优先，先摘掉，避免块内出现其它误判（重叠消解也会兜底）
    for match in _PRIVATE_KEY_RE.finditer(text):
        add(match, EntityType.PRIVATE_KEY)

    for match in _JWT_RE.finditer(text):
        if looks_like_jwt(match.group(1)):
            add(match, EntityType.JWT, 1)

    for pattern in _API_KEY_PATTERNS:
        for match in pattern.finditer(text):
            add(match, EntityType.API_KEY, 1)

    for match in _SENDGRID_KEY_RE.finditer(text):
        if is_valid_sendgrid_key(match.group(1)):
            add(match, EntityType.API_KEY, 1)

    for match in _API_KEY_ASSIGN_RE.finditer(text):
        value = match.group(1)
        if looks_like_jwt(value):
            add(match, EntityType.JWT, 1)
        else:
            add(match, EntityType.API_KEY, 1)

    for match in _BEARER_RE.finditer(text):
        # Bearer 后面可能是 JWT，按 JWT 归类（类型信息对分析更有价值）
        value = match.group(1)
        if looks_like_jwt(value):
            add(match, EntityType.JWT, 1)
        else:
            add(match, EntityType.API_KEY, 1)

    for match in _DB_URL_RE.finditer(text):
        url = match.group(0)
        # 带凭据的连接串一定脱敏；无凭据的数据库地址同样属于基础设施信息，一并脱敏
        if "@" in url or re.match(r"(?i)(?:jdbc:)?(?:mysql|mariadb|postgres|redis|mongodb|amqp|mssql|sqlserver|clickhouse|elasticsearch|kafka|cassandra|neo4j|influxdb)", url):
            add(match, EntityType.CONNECTION_STRING)

    for pattern in (_PASSWORD_ASSIGN_RE, _PASSWORD_FLAG_RE, _PASSWORD_CN_RE):
        for match in pattern.finditer(text):
            add(match, EntityType.CONNECTION_STRING, 1)

    for match in _ID_18_RE.finditer(text):
        if is_valid_id_card(match.group(1)):
            add(match, EntityType.ID_CARD, 1)

    for match in _ID_15_RE.finditer(text):
        if is_valid_id_card(match.group(1)):
            add(match, EntityType.ID_CARD, 1)

    hits.extend(_find_bank_cards(text))

    for match in _PHONE_RE.finditer(text):
        if is_valid_cn_mobile(normalize_phone(match.group(1))):
            add(match, EntityType.PHONE_NUMBER, 1)

    for match in _EMAIL_RE.finditer(text):
        if is_valid_email(match.group(1)):
            add(match, EntityType.EMAIL, 1)

    for match in _WECHAT_RE.finditer(text):
        value = match.group(1)
        # 排除明显不是账号的英文词（例如 "WeChat: good" 这种描述）
        if value.lower() in {"wechat", "weixin", "public", "number"}:
            continue
        add(match, EntityType.WECHAT, 1)

    for match in _BIRTH_DATE_RE.finditer(text):
        add(match, EntityType.BIRTH_DATE, 1)

    for match in _AGE_RE.finditer(text):
        add(match, EntityType.AGE, 1)

    for match in _CERTIFICATE_RE.finditer(text):
        add(match, EntityType.CERTIFICATE, 1)

    for match in _STUDENT_ID_RE.finditer(text):
        add(match, EntityType.STUDENT_ID, 1)

    for match in _QQ_RE.finditer(text):
        add(match, EntityType.QQ, 1)

    for match in _IPV4_RE.finditer(text):
        value = match.group(1)
        if not is_valid_ipv4(value):
            continue
        prefix = text[max(0, match.start() - 16) : match.start()]
        if _VERSION_CONTEXT_RE.search(prefix):
            continue
        add(match, EntityType.IP_ADDRESS, 1)

    for match in _IPV6_RE.finditer(text):
        value = match.group(1)
        if is_valid_ipv6(value):
            add(match, EntityType.IP_ADDRESS, 1)

    for match in _MAC_RE.finditer(text):
        value = match.group(1)
        if is_valid_mac(value):
            add(match, EntityType.MAC_ADDRESS, 1)

    for match in _INTERNAL_HOST_RE.finditer(text):
        value = match.group(1)
        if _EMAIL_LIKE_RE.match(text[max(0, match.start() - 1) : match.end()]):
            continue
        add(match, EntityType.INTERNAL_HOST, 1)

    return hits


def find_strong_secrets(text: str) -> list[dict]:
    """/api/analyze 的兜底防呆：返回强格式命中列表（不修改文本）。"""
    result: list[dict] = []
    for candidate in find_all(text):
        if candidate.entity_type in GUARD_TYPES:
            result.append(
                {
                    "type": candidate.entity_type.value,
                    "original": candidate.text,
                    "start": candidate.start,
                    "end": candidate.end,
                }
            )
    return result
