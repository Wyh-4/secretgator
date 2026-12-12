"""占位符映射层：重叠消解 + 一致性编号 + 精确高亮下标。

契约（docs/CONTRACT.md §2.2 / §3）：
- 同一原文（大小写/格式归一后）在全文复用同一个 <TYPE_N>；
- 不同实体类型使用独立号段；
- spans 下标基于"脱敏后文本"，前端直接切片即可高亮。
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from app.redactor.types import TYPE_PRIORITY, Candidate, EntityType, placeholder_for
from app.redactor.validators import normalize_phone


@dataclass(frozen=True)
class MappingEntry:
    entity_type: EntityType
    original: str
    placeholder: str
    occurrences: int = 1


@dataclass
class ApplyResult:
    redacted_text: str
    entities: list[dict]
    spans: list[dict]
    stats: dict
    mapping: list[MappingEntry] = field(default_factory=list)


def normalization_key(candidate: Candidate) -> tuple[EntityType, str]:
    """一致性判断用的归一化键：号码去分隔符、大小写统一，但不改变展示原文。"""
    value = candidate.text
    kind = candidate.entity_type
    if kind in (EntityType.EMAIL, EntityType.API_KEY, EntityType.JWT, EntityType.INTERNAL_HOST):
        normalized = value.strip().lower()
    elif kind is EntityType.PHONE_NUMBER:
        normalized = normalize_phone(value)
    elif kind is EntityType.ID_CARD:
        normalized = value.strip().upper()
    elif kind in (EntityType.IP_ADDRESS, EntityType.MAC_ADDRESS):
        normalized = value.strip().lower()
    else:
        normalized = value
    return kind, normalized


def _sort_key(candidate: Candidate) -> tuple[int, int, int]:
    # 优先级高者优先；同优先级长串优先（避免被短串切碎）
    return (
        -TYPE_PRIORITY.get(candidate.entity_type, 0),
        -(candidate.end - candidate.start),
        candidate.start,
    )


def resolve_overlaps(candidates: list[Candidate]) -> list[Candidate]:
    """按优先级贪心选出互不重叠的候选，返回按位置升序的结果。"""
    unique: dict[tuple[int, int, EntityType], Candidate] = {}
    for candidate in candidates:
        if candidate.end <= candidate.start or not candidate.text:
            continue
        unique[(candidate.start, candidate.end, candidate.entity_type)] = candidate

    accepted: list[Candidate] = []
    starts: list[int] = []
    for candidate in sorted(unique.values(), key=_sort_key):
        index = bisect.bisect_left(starts, candidate.start)
        overlaps = False
        if index > 0 and accepted[index - 1].end > candidate.start:
            overlaps = True
        if not overlaps and index < len(accepted) and accepted[index].start < candidate.end:
            overlaps = True
        if overlaps:
            continue
        accepted.insert(index, candidate)
        starts.insert(index, candidate.start)
    return accepted


def _utf16_offsets(text: str, code_points: set[int]) -> dict[int, int]:
    """把 Python 码点下标换算成 UTF-16 码元下标。

    前端（JS）字符串按 UTF-16 码元切片，emoji 等增补平面字符占 2 个码元；
    不做换算会导致含 emoji 的日志高亮整体偏移。
    """
    offsets: dict[int, int] = {}
    cp = 0
    units = 0
    for char in text:
        if cp in code_points:
            offsets[cp] = units
        cp += 1
        units += 2 if ord(char) > 0xFFFF else 1
    if cp in code_points:
        offsets[cp] = units
    return offsets


def apply(text: str, candidates: list[Candidate]) -> ApplyResult:
    accepted = resolve_overlaps(candidates)

    counters: dict[EntityType, int] = {}
    assigned: dict[tuple[EntityType, str], str] = {}
    order: list[tuple[EntityType, str]] = []
    first_original: dict[tuple[EntityType, str], str] = {}
    occurrence_counts: dict[tuple[EntityType, str], int] = {}
    final: list[tuple[Candidate, str]] = []

    for candidate in accepted:
        key = normalization_key(candidate)
        placeholder = assigned.get(key)
        if placeholder is None:
            counters[candidate.entity_type] = counters.get(candidate.entity_type, 0) + 1
            placeholder = placeholder_for(candidate.entity_type, counters[candidate.entity_type])
            assigned[key] = placeholder
            first_original[key] = candidate.text
            order.append(key)
        occurrence_counts[key] = occurrence_counts.get(key, 0) + 1
        final.append((candidate, placeholder))

    parts: list[str] = []
    spans: list[dict] = []
    cursor = 0
    out_len = 0
    for candidate, placeholder in final:
        chunk = text[cursor : candidate.start]
        parts.append(chunk)
        out_len += len(chunk)
        start_out = out_len
        parts.append(placeholder)
        out_len += len(placeholder)
        spans.append(
            {
                "start": start_out,
                "end": out_len,
                "type": candidate.entity_type.value,
                "placeholder": placeholder,
                "original": candidate.text,
            }
        )
        cursor = candidate.end
    parts.append(text[cursor:])
    redacted_text = "".join(parts)

    # spans 对外使用 UTF-16 码元下标（与浏览器 JS 字符串一致）
    boundaries: set[int] = set()
    for span in spans:
        boundaries.add(span["start"])
        boundaries.add(span["end"])
    offsets = _utf16_offsets(redacted_text, boundaries)
    for span in spans:
        span["start"] = offsets[span["start"]]
        span["end"] = offsets[span["end"]]

    entities = [
        {
            "type": key[0].value,
            "original": first_original[key],
            "placeholder": assigned[key],
            "occurrences": occurrence_counts[key],
        }
        for key in order
    ]
    by_type: dict[str, int] = {}
    for key in order:
        by_type[key[0].value] = by_type.get(key[0].value, 0) + occurrence_counts[key]

    return ApplyResult(
        redacted_text=redacted_text,
        entities=entities,
        spans=spans,
        stats={
            "total": len(final),
            "by_type": by_type,
            "text_length": len(text),
            "unique_entities": len(order),
        },
    )
