"""校验器：只有通过校验的候选才会被脱敏。

目的：保住"误杀"这条线。IP 段数对不代表是 IP（1.2.3.4 可能是版本号），
18 位数字不代表是身份证（校验位必须成立）。校验器集中放这里，便于回归测试。
"""

from __future__ import annotations

import ipaddress
import re
from datetime import date

# ---------------------------------------------------------------- 网络类

_IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def is_valid_ipv4(value: str) -> bool:
    """严格 IPv4：四段、0-255、不允许前导零。"""
    if not _IPV4_RE.match(value):
        return False
    try:
        parts = value.split(".")
        if any(len(p) > 1 and p.startswith("0") for p in parts):
            return False
        return all(0 <= int(p) <= 255 for p in parts)
    except ValueError:
        return False


def is_valid_ipv6(value: str) -> bool:
    """宽松但可用的 IPv6：必须是合法地址，且满足 8 段或含 "::" 且 >=3 段。

    避免把 "12:30:45" 这类时间串当成 IPv6；链路本地/回环/私有地址（fe80::1、::1 等）
    在日志里很常见，放宽到 2 段。
    """
    if value.count(":") < 2:
        return False
    try:
        addr = ipaddress.IPv6Address(value)
    except ValueError:
        return False
    if "::" in addr.compressed:
        groups = len([g for g in addr.compressed.split(":") if g])
        if groups >= 3:
            return True
        return groups >= 2 and bool(addr.is_link_local or addr.is_loopback or addr.is_private)
    return len(addr.exploded.split(":")) == 8


_MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}$")


def is_valid_mac(value: str) -> bool:
    return bool(_MAC_RE.match(value))


# ---------------------------------------------------------------- 身份类

_ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
_ID_CHECK_CODES = "10X98765432"


def _plausible_birth(yyyy: int, mm: int, dd: int) -> bool:
    if not (1900 <= yyyy <= 2100):
        return False
    try:
        date(yyyy, mm, dd)
    except ValueError:
        return False
    return True


def is_valid_id_card(value: str) -> bool:
    """18 位居民身份证：出生日期合法 + 加权校验位成立；兼容 15 位老格式。"""
    raw = value.strip().upper()
    if re.fullmatch(r"[1-9]\d{5}\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}", raw):
        # 15 位：YYMMDD，年份按 19xx 推断
        mm, dd = int(raw[8:10]), int(raw[10:12])
        return _plausible_birth(1900 + int(raw[6:8]), mm, dd)
    if not re.fullmatch(r"[1-9]\d{5}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dX]", raw):
        return False
    if not _plausible_birth(int(raw[6:10]), int(raw[10:12]), int(raw[12:14])):
        return False
    total = sum(int(c) * w for c, w in zip(raw[:17], _ID_WEIGHTS))
    return _ID_CHECK_CODES[total % 11] == raw[17]


def luhn_valid(digits: str) -> bool:
    """银行卡 Luhn 校验。"""
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    total = 0
    for index, char in enumerate(reversed(digits)):
        n = int(char)
        if index % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


# ---------------------------------------------------------------- 通信类

_MOBILE_RE = re.compile(r"^1[3-9]\d{9}$")


def normalize_phone(value: str) -> str:
    return re.sub(r"[\s\-()]", "", value).lstrip("+").removeprefix("86")


def is_valid_cn_mobile(value: str) -> bool:
    return bool(_MOBILE_RE.match(normalize_phone(value)))


_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,24}$")


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL_RE.match(value)) and not value.endswith((".", "-"))


# ---------------------------------------------------------------- 密钥类

_API_KEY_PREFIXES = (
    "sk-",
    "sk_",
    "AKIA",
    "ASIA",
    "ghp_",
    "gho_",
    "ghu_",
    "ghs_",
    "ghr_",
    "github_pat_",
    "xoxb-",
    "xoxp-",
    "xoxa-",
    "xoxr-",
    "xoxs-",
    "AIza",
    "glpat-",
    "npm_",
    "pypi-",
    "SG.",
    "hf_",
    "dckr_pat_",
)


def looks_like_api_key(value: str) -> bool:
    return value.startswith(_API_KEY_PREFIXES)


# SendGrid API key: "SG." + 22 base64url chars + "." + 43 base64url chars.
_SENDGRID_KEY_RE = re.compile(r"^SG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43}$")


def is_valid_sendgrid_key(value: str) -> bool:
    """Exact SendGrid shape only; near-miss lengths are left alone."""
    return bool(_SENDGRID_KEY_RE.match(value))


def looks_like_jwt(value: str) -> bool:
    parts = value.split(".")
    return (
        len(parts) == 3
        and all(len(p) >= 6 for p in parts)
        and all(re.fullmatch(r"[A-Za-z0-9_\-]+", p) for p in parts)
        and value.startswith("eyJ")
    )
