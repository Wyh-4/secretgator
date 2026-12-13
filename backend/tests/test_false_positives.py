"""AGE 误报回归：版本号、时间、数量词不能被当成年龄脱敏；真正的年龄必须脱敏。"""

from __future__ import annotations

import pytest

from app.redactor.pipeline import redact

# 不应被脱敏为 AGE 的数字：版本号、时间、数量。
NOT_AGE = [
    "版本 18",
    "version 18",
    "时间 18:30",
    "18 个节点",
]

# 应被脱敏为 AGE 的表达。
IS_AGE = [
    "年龄：18",
    "18 岁",
]


@pytest.mark.parametrize("text", NOT_AGE)
def test_numbers_that_look_like_ages_are_not_redacted(text: str) -> None:
    assert redact(text).redacted_text == text


@pytest.mark.parametrize("text", IS_AGE)
def test_real_ages_are_redacted(text: str) -> None:
    result = redact(text)
    assert "<AGE_" in result.redacted_text, result.redacted_text
    assert "18" not in result.redacted_text
