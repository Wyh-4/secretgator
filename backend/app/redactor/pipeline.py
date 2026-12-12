"""脱敏流水线编排：正则极速层 → 软隐私层 → 占位符映射层。

顺序不可颠倒（契约 §3）：正则在最前面跑，密文明文在进入软隐私层之前就被摘除。
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from app.redactor.ner_layer import find_all as find_soft_entities
from app.redactor.placeholder import apply as apply_placeholders
from app.redactor.regex_layer import find_all as find_strong_entities

MAX_TEXT_LENGTH = 200_000

# 已经是占位符的片段不能再被命中一次（保证 redact 幂等）
_PLACEHOLDER_ONLY_RE = re.compile(r"^<[A-Z][A-Z_]*_\d+>$")


@dataclass(frozen=True)
class RedactOptions:
    enable_ner: bool = True


@dataclass
class RedactResult:
    redacted_text: str
    entities: list[dict] = field(default_factory=list)
    spans: list[dict] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


def redact(text: str, options: RedactOptions | None = None) -> RedactResult:
    """对单段文本执行本地脱敏。超长输入抛 ValueError（API 层转 413）。"""
    if text is None:
        text = ""
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"文本长度 {len(text)} 字符，超过单次处理上限 {MAX_TEXT_LENGTH} 字符，请分段处理。")

    started = time.perf_counter()
    candidates = find_strong_entities(text)
    if options is None or options.enable_ner:
        candidates.extend(find_soft_entities(text))
    candidates = [c for c in candidates if not _PLACEHOLDER_ONLY_RE.match(c.text)]
    applied = apply_placeholders(text, candidates)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

    stats = dict(applied.stats)
    stats["elapsed_ms"] = elapsed_ms
    return RedactResult(
        redacted_text=applied.redacted_text,
        entities=applied.entities,
        spans=applied.spans,
        stats=stats,
    )
