"""Property-based tests (Hypothesis) for the redaction pipeline.

Unlike test_contract_redaction.py (hand-picked black-box examples), this suite
asserts *properties* that must hold for every input Hypothesis generates. This
is the "correctness is verifiable, not merely tested" layer of SecretGator.

Seams under test (docs/CONTRACT.md §6):
  - app.redactor.pipeline.redact(text, options=None) -> RedactResult
  - app.redactor.regex_layer.find_strong_secrets(text) -> list[dict]

The most security-relevant property here is `test_analyze_gate_soundness`:
after `redact()`, the output must contain no strong secret that the
`/api/analyze` guard (`find_strong_secrets`) would flag. It closes the loop
between the two gates; if it ever fails, that is a real data-leak bug.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from hypothesis import given, settings, strategies as st  # noqa: E402

from app.redactor.pipeline import RedactOptions, redact  # noqa: E402
from app.redactor.regex_layer import find_strong_secrets  # noqa: E402
from app.redactor.validators import is_valid_id_card, luhn_valid  # noqa: E402

# No per-example deadline: the first call warms the NER lru caches, which would
# otherwise trip hypothesis's 200ms default and make the suite flaky.
settings.register_profile("secretgator", deadline=None, max_examples=100)
# burn-in 的 500 例 profile 注册在 conftest.py，可用 `pytest --hypothesis-profile=burnin` 选择。
settings.load_profile("secretgator")

PLACEHOLDER_RE = re.compile(r"^<([A-Z][A-Z0-9_]*)_(\d+)>$")

_ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
_ID_CHECK_CODES = "10X98765432"

_PRINTABLE_BMP = st.characters(min_codepoint=0x20, max_codepoint=0xFFFF, blacklist_categories=("Cs",))
_ANY_CHAR = st.characters(blacklist_categories=("Cs",))

# BMP-only text: Python code-point offsets == UTF-16 code-unit offsets.
bmp_text = st.text(alphabet=_PRINTABLE_BMP, max_size=600)
# Full-unicode text (includes astral/emoji) for the no-crash and UTF-16 checks.
any_text = st.text(alphabet=_ANY_CHAR, max_size=600)


# ---------------------------------------------------------------------------
# secret generators (each produces a *valid* secret, self-checked in the test)
# ---------------------------------------------------------------------------

def _id_check_digit(first17: str) -> str:
    total = sum(int(c) * w for c, w in zip(first17, _ID_WEIGHTS))
    return _ID_CHECK_CODES[total % 11]


def _luhn_check_digit(first15: str) -> str:
    for c in range(10):
        if luhn_valid(first15 + str(c)):
            return str(c)
    raise AssertionError("no Luhn check digit found")  # pragma: no cover


@st.composite
def valid_id_card(draw):
    region = draw(st.integers(100_000, 999_999))
    birth = draw(st.dates(min_value=date(1900, 1, 1), max_value=date(2024, 12, 31)))
    seq = draw(st.integers(0, 999))
    first17 = f"{region}{birth:%Y%m%d}{seq:03d}"
    return first17 + _id_check_digit(first17)


@st.composite
def valid_bank_card(draw):
    first15 = str(draw(st.integers(10**14, 10**15 - 1)))
    return first15 + _luhn_check_digit(first15)


@st.composite
def valid_ipv4(draw):
    return ".".join(str(draw(st.integers(0, 255))) for _ in range(4))


@st.composite
def valid_phone(draw):
    return "1" + str(draw(st.integers(3, 9))) + f"{draw(st.integers(0, 999_999_999)):09d}"


@st.composite
def valid_email(draw):
    local = draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789._%+-", min_size=1, max_size=12))
    domain = draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-", min_size=2, max_size=12))
    tld = draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=2, max_size=6))
    return f"{local}@{domain}.{tld}"


@st.composite
def valid_api_key(draw):
    return "sk-" + draw(
        st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-", min_size=20, max_size=40)
    )


@st.composite
def valid_jwt(draw):
    seg = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_-", min_size=8, max_size=20)
    return "eyJ" + draw(seg) + "." + draw(seg) + "." + draw(seg)


@st.composite
def valid_mac(draw):
    sep = draw(st.sampled_from([":", "-"]))
    return sep.join(f"{draw(st.integers(0, 255)):02X}" for _ in range(6))


@st.composite
def valid_connection_string(draw):
    password = draw(
        st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", min_size=6, max_size=12)
    )
    return f"mysql://appuser:{password}@10.2.3.4:3306/payments"


@st.composite
def text_with_secret(draw, secret_strategy):
    """Embed a secret between spaces so digit-boundary lookarounds always match."""
    secret = draw(secret_strategy)
    prefix = draw(st.text(alphabet=_PRINTABLE_BMP, max_size=40))
    suffix = draw(st.text(alphabet=_PRINTABLE_BMP, max_size=40))
    return f"{prefix} {secret} {suffix}", secret


@st.composite
def text_with_secret_twice(draw, secret_strategy):
    secret = draw(secret_strategy)
    a = draw(st.text(alphabet=_PRINTABLE_BMP, max_size=20))
    b = draw(st.text(alphabet=_PRINTABLE_BMP, max_size=20))
    c = draw(st.text(alphabet=_PRINTABLE_BMP, max_size=20))
    return f"{a} {secret} {b} {secret} {c}", secret


@st.composite
def text_with_ipv4(draw):
    """IP 有版本号上下文护栏（"v 1.2.3.4" 是版本，不脱敏），
    所以用固定无歧义上下文，只随机化 IP 本身。"""
    ip = draw(valid_ipv4())
    return f"upstream host {ip} connected", ip


def _assert_no_leak(text: str, secret: str) -> None:
    assert secret in text, "strategy bug: generated secret not present in input"
    result = redact(text)
    assert secret not in result.redacted_text, f"secret leaked: {secret!r}"
    assert find_strong_secrets(result.redacted_text) == [], (
        f"redaction output still guard-able: {find_strong_secrets(result.redacted_text)!r}"
    )
    return result


# ---------------------------------------------------------------------------
# A. no-crash / determinism / idempotence / gate soundness (arbitrary text)
# ---------------------------------------------------------------------------

@given(any_text)
def test_no_crash_on_arbitrary_input(text):
    redact(text)  # must not raise on any input within the length limit


@given(any_text)
def test_deterministic(text):
    a = redact(text)
    b = redact(text)
    assert a.redacted_text == b.redacted_text
    assert a.entities == b.entities
    assert a.spans == b.spans


@given(any_text)
def test_idempotent(text):
    once = redact(text)
    twice = redact(once.redacted_text)
    assert twice.redacted_text == once.redacted_text


@given(any_text)
def test_analyze_gate_soundness(text):
    """redact() output must pass the /api/analyze guard: no strong secret left."""
    result = redact(text)
    leftover = find_strong_secrets(result.redacted_text)
    assert leftover == [], f"redaction left guard-able strong secrets: {leftover}"


# ---------------------------------------------------------------------------
# B. placeholder / span / stats integrity (BMP + full-unicode)
# ---------------------------------------------------------------------------

@given(bmp_text)
def test_placeholders_well_formed(text):
    result = redact(text)
    for e in result.entities:
        m = PLACEHOLDER_RE.match(e["placeholder"])
        assert m, f"placeholder not <TYPE_N>: {e['placeholder']!r}"
        assert m.group(1) == e["type"], f"placeholder type mismatch: {e!r}"


@given(bmp_text)
def test_spans_sorted_non_overlapping_in_bounds(text):
    result = redact(text)
    prev_end = 0
    for s in result.spans:
        assert 0 <= s["start"] < s["end"] <= len(result.redacted_text), f"span out of bounds: {s!r}"
        assert s["start"] >= prev_end, f"spans not sorted / overlapping: {s!r}"
        prev_end = s["end"]


@given(bmp_text)
def test_spans_slice_is_placeholder(text):
    result = redact(text)
    for s in result.spans:
        assert result.redacted_text[s["start"] : s["end"]] == s["placeholder"], f"bad span slice: {s!r}"


@given(any_text)
def test_spans_utf16_slice_is_placeholder(text):
    """Spans are UTF-16 code-unit offsets; slicing the UTF-16LE bytes must land on the placeholder."""
    result = redact(text)
    encoded = result.redacted_text.encode("utf-16-le")
    for s in result.spans:
        sliced = encoded[s["start"] * 2 : s["end"] * 2].decode("utf-16-le")
        assert sliced == s["placeholder"], f"UTF-16 span mismatch: {s!r}"


@given(bmp_text)
def test_spans_rebuild_original(text):
    result = redact(text)
    rebuilt: list[str] = []
    cursor = 0
    for s in result.spans:
        rebuilt.append(result.redacted_text[cursor : s["start"]])
        rebuilt.append(s["original"])
        cursor = s["end"]
    rebuilt.append(result.redacted_text[cursor:])
    assert "".join(rebuilt) == text


@given(bmp_text)
def test_stats_consistent(text):
    result = redact(text)
    assert result.stats["total"] == len(result.spans)
    assert result.stats["unique_entities"] == len(result.entities)
    assert sum(e["occurrences"] for e in result.entities) == len(result.spans)


@given(bmp_text)
def test_entities_unique_and_spans_consistent(text):
    result = redact(text)
    originals = [e["original"] for e in result.entities]
    assert len(originals) == len(set(originals)), "entities must be deduplicated by original"
    known = {e["original"] for e in result.entities}
    for s in result.spans:
        assert s["original"] in known, f"span references unknown original: {s!r}"


@given(text_with_secret_twice(valid_email()))
def test_same_value_same_placeholder(bundle):
    text, secret = bundle
    result = redact(text)
    emails = [e for e in result.entities if e["type"] == "EMAIL"]
    matching = [e for e in emails if e["original"].lower() == secret.lower()]
    assert len(matching) == 1, "same value must map to exactly one entity"
    assert matching[0]["occurrences"] == 2, "both occurrences must be counted"
    assert result.redacted_text.count(matching[0]["placeholder"]) == 2


# ---------------------------------------------------------------------------
# C. strong-secret no-leak (fuzz: generate *valid* secrets and try to leak them)
# ---------------------------------------------------------------------------

@given(text_with_secret(valid_id_card()))
def test_no_leak_id_card(bundle):
    text, secret = bundle
    assert is_valid_id_card(secret), "strategy produced an invalid ID card"
    _assert_no_leak(text, secret)


@given(text_with_secret(valid_bank_card()))
def test_no_leak_bank_card(bundle):
    text, secret = bundle
    assert luhn_valid(secret) and 16 <= len(secret) <= 19, "strategy produced an invalid bank card"
    _assert_no_leak(text, secret)


@given(text_with_ipv4())
def test_no_leak_ipv4(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_phone()))
def test_no_leak_phone(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_email()))
def test_no_leak_email(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_api_key()))
def test_no_leak_api_key(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_jwt()))
def test_no_leak_jwt(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_mac()))
def test_no_leak_mac(bundle):
    _assert_no_leak(*bundle)


@given(text_with_secret(valid_connection_string()))
def test_no_leak_connection_string(bundle):
    _assert_no_leak(*bundle)


# ---------------------------------------------------------------------------
# D. NER-off path still redacts strong formats
# ---------------------------------------------------------------------------

@given(text_with_secret(valid_phone()))
def test_ner_disabled_still_redacts_strong(bundle):
    text, secret = bundle
    result = redact(text, RedactOptions(enable_ner=False))
    assert secret not in result.redacted_text
