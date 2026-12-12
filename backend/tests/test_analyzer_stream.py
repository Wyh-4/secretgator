"""BYOK 流式分析的真实 HTTP 联调（本地 mock OpenAI 兼容服务，不访问外网）。

覆盖契约 §2.3：只接受脱敏文本、SSE 事件顺序、鉴权失败转中文错误码。
"""

from __future__ import annotations

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.analyzer import stream_analysis
from app.settings import Credentials

MODEL = "mock-model"
GOOD_KEY = "sk-good-key-1234567890"

_CHUNKS = ["根因：", "数据库连接池", "已耗尽，", "请调大 max_connections。"]


class _MockOpenAIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):  # noqa: D401 - 静音
        return

    def do_POST(self) -> None:  # noqa: N802 - http.server 约定
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        auth = self.headers.get("authorization") or ""
        if not auth.startswith(f"Bearer {GOOD_KEY}"):
            body = json.dumps(
                {"error": {"message": "Incorrect API key provided", "type": "invalid_request_error"}}
            ).encode()
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        assert payload.get("stream") is True, "契约要求流式返回"
        assert "messages" in payload

        lines: list[str] = []
        for text in _CHUNKS:
            chunk = {
                "id": "chatcmpl-mock",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": MODEL,
                "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
            }
            lines.append(f"data: {json.dumps(chunk, ensure_ascii=False)}")
            lines.append("")
        final = {
            "id": "chatcmpl-mock",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": MODEL,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        lines.append(f"data: {json.dumps(final, ensure_ascii=False)}")
        lines.append("")
        lines.append("data: [DONE]")
        lines.append("")
        body = "\n".join(lines).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def mock_openai():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockOpenAIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()


def _collect(creds: Credentials, text: str) -> list[dict]:
    async def run() -> list[dict]:
        events: list[dict] = []
        async for event in stream_analysis(creds, text):
            events.append(event)
        return events

    return asyncio.run(run())


def test_stream_analysis_streams_deltas(mock_openai: str) -> None:
    creds = Credentials(base_url=mock_openai, model=MODEL, api_key=GOOD_KEY, key_source="request")
    events = _collect(creds, "<IP_ADDRESS_1> 连接失败，报错 too many connections")
    types = [event["type"] for event in events]
    assert types[0] == "start"
    assert types[-1] == "done"
    assert set(types[1:-1]) == {"delta"}
    assert "".join(event["text"] for event in events if event["type"] == "delta") == "".join(_CHUNKS)
    assert events[0]["model"] == MODEL


def test_stream_analysis_maps_auth_error_to_chinese(mock_openai: str) -> None:
    creds = Credentials(base_url=mock_openai, model=MODEL, api_key="sk-wrong-key", key_source="request")
    events = _collect(creds, "<IP_ADDRESS_1> 连接失败")
    assert events[-1]["type"] == "error"
    assert events[-1]["code"] == "AUTH_FAILED"
    assert "API Key" in events[-1]["message"]


def test_stream_analysis_offline_backend_is_readable() -> None:
    creds = Credentials(base_url="http://127.0.0.1:9/v1", model=MODEL, api_key=GOOD_KEY, key_source="request")
    events = _collect(creds, "<IP_ADDRESS_1>")
    assert events[-1]["type"] == "error"
    assert events[-1]["code"] in ("NETWORK_OFFLINE", "TIMEOUT")
    assert events[-1]["message"]
