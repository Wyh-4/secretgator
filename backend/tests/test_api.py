"""HTTP 接口测试（契约 §1 token / §2 接口 / §2.4 配置）。"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import create_app


def test_health_is_open(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["max_text_length"] == 200_000


def test_redact_requires_token() -> None:
    app = create_app(token="secret-token", dev=False)
    with TestClient(app) as raw:
        response = raw.post("/api/redact", json={"text": "10.0.0.1"})
    assert response.status_code == 401
    assert "令牌" in response.json()["detail"]


def test_redact_rejects_wrong_token() -> None:
    app = create_app(token="secret-token", dev=False)
    with TestClient(app) as raw:
        response = raw.post(
            "/api/redact",
            json={"text": "10.0.0.1"},
            headers={"X-DR-Token": "wrong"},
        )
    assert response.status_code == 401


def test_redact_happy_path(client: TestClient) -> None:
    text = "connect 10.1.2.3 as ops@example.com key sk-proj-sample-placeholder-000000"
    response = client.post("/api/redact", json={"text": text})
    assert response.status_code == 200
    body = response.json()
    assert "<IP_ADDRESS_1>" in body["redacted_text"]
    assert "10.1.2.3" not in body["redacted_text"]
    assert body["entities"]
    assert body["spans"]
    assert body["stats"]["total"] == len(body["spans"]) >= 3
    # spans 必须能在脱敏文本上精确切片
    for span in body["spans"]:
        assert body["redacted_text"][span["start"] : span["end"]] == span["placeholder"]


def test_redact_empty_text(client: TestClient) -> None:
    response = client.post("/api/redact", json={"text": "   "})
    assert response.status_code == 400


def test_redact_oversize(client: TestClient) -> None:
    response = client.post("/api/redact", json={"text": "a" * 200_001})
    assert response.status_code == 413
    assert "上限" in response.json()["detail"]


def test_analyze_blocks_unredacted_secrets(client: TestClient, isolated_config) -> None:
    response = client.post(
        "/api/analyze",
        json={"redacted_text": "the key is sk-proj-sample-placeholder-000000"},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "SENSITIVE_CONTENT"
    assert "已阻止发送" in body["detail"]


def test_analyze_requires_configured_key(client: TestClient, isolated_config) -> None:
    response = client.post("/api/analyze", json={"redacted_text": "<IP_ADDRESS_1> 连接失败"})
    assert response.status_code == 400
    assert response.json()["code"] == "CONFIG_MISSING"


def test_config_roundtrip_and_encryption(client: TestClient, isolated_config) -> None:
    initial = client.get("/api/config")
    assert initial.status_code == 200
    assert initial.json()["has_api_key"] is False

    saved = client.put(
        "/api/config",
        json={
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": "sk-test-key-1234567890",
        },
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["has_api_key"] is True
    assert body["base_url"] == "https://api.deepseek.com/v1"
    assert body["model"] == "deepseek-chat"
    assert "sk-test-key-1234567890" not in json.dumps(body)  # 绝不回传明文
    assert body["key_hint"].endswith("7890")

    config_file = isolated_config / "config.json"
    raw = config_file.read_text(encoding="utf-8")
    assert "sk-test-key-1234567890" not in raw or raw.count("dpapi:") == 1


def test_config_rejects_bad_base_url(client: TestClient, isolated_config) -> None:
    response = client.put("/api/config", json={"base_url": "ftp://example.com"})
    assert response.status_code == 400


def test_config_test_without_key(client: TestClient, isolated_config) -> None:
    response = client.post("/api/config/test", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert "API Key" in body["message"]


def test_analyze_streams_sse(client: TestClient, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
    client.put("/api/config", json={"api_key": "sk-test-key-1234567890"})

    async def fake_stream(creds, redacted_text, instruction=None):  # noqa: ANN001
        yield {"type": "start", "model": creds.model}
        yield {"type": "delta", "text": "根因：数据库连接超时。"}
        yield {"type": "done", "finish_reason": "stop", "usage": None}

    monkeypatch.setattr(main_module, "stream_analysis", fake_stream)

    response = client.post("/api/analyze", json={"redacted_text": "<IP_ADDRESS_1> 连接失败"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [
        json.loads(line[len("data: ") :])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [event["type"] for event in events] == ["start", "delta", "done"]
    assert events[1]["text"] == "根因：数据库连接超时。"
