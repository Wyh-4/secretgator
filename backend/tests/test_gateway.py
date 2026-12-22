"""LLM 网关脱敏层测试（redact_messages / redact_content / redact_text）。

网关层只负责"把 message 文本喂给 redact() 并保留结构"，真正的脱敏正确性
由 test_properties.py 在 redact() seam 上验证。这里验证网关层的结构处理。
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.gateway import redact_content, redact_messages, redact_text  # noqa: E402
from app.main import create_gateway_app  # noqa: E402


def test_redact_text_strips_secrets() -> None:
    out = redact_text("联系电话 13812345678，IP 10.0.0.1")
    assert "13812345678" not in out
    assert "10.0.0.1" not in out
    assert "<PHONE_NUMBER_1>" in out
    assert "<IP_ADDRESS_1>" in out


def test_redact_text_keeps_empty_and_whitespace() -> None:
    assert redact_text("") == ""
    assert redact_text("   ") == "   "


def test_redact_messages_does_not_mutate_input() -> None:
    msgs = [{"role": "user", "content": "密码 password=Adm1n2024 请分析"}]
    out = redact_messages(msgs)
    assert out is not msgs
    assert "Adm1n2024" in msgs[0]["content"], "入参不应被修改"
    assert "Adm1n2024" not in out[0]["content"]


def test_redact_messages_string_content() -> None:
    out = redact_messages([{"role": "user", "content": "卡号 4111111111111111"}])
    assert "4111111111111111" not in out[0]["content"]
    assert "<BANK_CARD_1>" in out[0]["content"]


def test_redact_messages_multimodal_keeps_image_and_redacts_text() -> None:
    msgs = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "卡号 4111111111111111"},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}},
            ],
        }
    ]
    out = redact_messages(msgs)
    parts = out[0]["content"]
    assert "4111111111111111" not in parts[0]["text"]
    assert parts[1]["image_url"]["url"].startswith("data:image"), "图片部分应原样保留"


def test_redact_messages_preserves_other_fields() -> None:
    msgs = [
        {
            "role": "assistant",
            "content": "IP 10.0.0.1 状态正常",
            "name": "gator",
            "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "f", "arguments": "{}"}}],
        }
    ]
    out = redact_messages(msgs)
    assert out[0]["role"] == "assistant"
    assert out[0]["name"] == "gator"
    assert out[0]["tool_calls"][0]["id"] == "call_1"
    assert "10.0.0.1" not in out[0]["content"]


def test_redact_content_handles_non_string_non_list() -> None:
    # 防御：content 为 None / int 等原样返回
    assert redact_content(None) is None
    assert redact_content(123) == 123


# ---------------------------------------------------------------------------
# 端点集成：用 fake OpenAI 客户端验证"转发前已脱敏"
# ---------------------------------------------------------------------------

import openai  # noqa: E402
from types import SimpleNamespace  # noqa: E402


class _FakeCompletions:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            async def gen():
                yield SimpleNamespace(
                    model_dump=lambda: {"id": "cmpl-1", "object": "chat.completion.chunk",
                                        "choices": [{"index": 0, "delta": {"content": "ok"}, "finish_reason": None}]},
                )
            return gen()
        return SimpleNamespace(
            id="cmpl-1",
            object="chat.completion",
            model="gpt-4o-mini",
            choices=[SimpleNamespace(index=0, message=SimpleNamespace(role="assistant", content="ok"), finish_reason="stop")],
            model_dump=lambda: {"id": "cmpl-1", "object": "chat.completion", "model": "gpt-4o-mini",
                                "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"},
                                             "finish_reason": "stop"}]},
        )


class _FakeClient:
    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=_FakeCompletions())


@pytest.fixture()
def gateway_client():
    """免 token 的网关应用（独立于主应用，固定端口场景，这里直接测应用本体）。"""
    with TestClient(create_gateway_app()) as c:
        yield c


def test_gateway_endpoint_redacts_before_forward(gateway_client, isolated_config, monkeypatch) -> None:
    """网关端点：转发给下游的消息必须已脱敏（无原始卡号/手机号）。"""
    monkeypatch.setenv("SECRETGATOR_API_KEY", "test-key")
    fake = _FakeClient()
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kw: fake)

    resp = gateway_client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o-mini",
              "messages": [{"role": "user", "content": "卡号 4111111111111111，联系 13812345678"}]},
    )
    assert resp.status_code == 200, resp.text
    sent = fake.chat.completions.calls[0]
    content = sent["messages"][0]["content"]
    assert "4111111111111111" not in content, "银行卡号泄露出去了"
    assert "13812345678" not in content, "手机号泄露出去了"
    assert "<BANK_CARD_1>" in content
    assert "<PHONE_NUMBER_1>" in content


def test_gateway_endpoint_requires_api_key(gateway_client, isolated_config) -> None:
    """未配置 API Key 时返回 CONFIG_MISSING，且不转发。"""
    resp = gateway_client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 400
    assert resp.json()["code"] == "CONFIG_MISSING"


def test_gateway_app_requires_no_token(isolated_config) -> None:
    """网关中间件免 token：不带 X-DR-Token 也能访问（仅回环，独立应用）。

    用 isolated_config 隔离配置（避免读到真实 API Key 而真调 LLM），
    断言是 400 CONFIG_MISSING 而非 401，证明没有 token 门槛。
    """
    with TestClient(create_gateway_app()) as c:
        resp = c.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
        assert resp.status_code == 400
        assert resp.json()["code"] == "CONFIG_MISSING"


def test_gateway_rate_limit(monkeypatch, isolated_config) -> None:
    """限速：SECRETGATOR_RATE_LIMIT=2 时，第 3 个请求返回 429 且不转发。"""
    monkeypatch.setenv("SECRETGATOR_RATE_LIMIT", "2")
    monkeypatch.setenv("SECRETGATOR_API_KEY", "test-key")
    fake = _FakeClient()
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kw: fake)
    with TestClient(create_gateway_app()) as c:
        for _ in range(2):
            r = c.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
            assert r.status_code == 200
        r3 = c.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
        assert r3.status_code == 429
        assert len(fake.chat.completions.calls) == 2, "被限速的请求不应转发"


def test_gateway_ip_allowlist(monkeypatch, isolated_config) -> None:
    """IP 白名单：来源不在列表内返回 403，且不转发。"""
    monkeypatch.setenv("SECRETGATOR_ALLOW_IPS", "10.0.0.0/8")
    with TestClient(create_gateway_app()) as c:
        r = c.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
        assert r.status_code == 403
