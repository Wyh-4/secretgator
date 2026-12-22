"""LLM 网关：OpenAI 兼容请求的本地脱敏代理（中间件主链路）。

把发往大模型的 OpenAI 兼容请求先本地脱敏，再转发。这是
"AI 获取本机信息前脱敏" 的推荐形态 #1（docs/research/ai-middleware-landscape.md）：
agent 只需把 base_url 指向本机网关，请求在本地脱敏后才离开机器。

v1 只做"单向脱敏"（不含响应还原）：message 文本里的敏感值换成 <TYPE_N>，
响应里的占位符暂不还原（还原层是独立的大工程，见调研文档的难点说明）。

这是一个深模块：外部只学一个接口 redact_messages(messages) -> messages，
脱敏流水线的全部复杂度（正则/校验/重叠消解/占位符）都藏在 redact() 后面。
"""

from __future__ import annotations

import ipaddress
import json
import os
import secrets
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app import __version__, settings
from app.analyzer import classify_error
from app.redactor.pipeline import redact

# 网关中间件固定端口：外部客户端可写死 base_url=http://<host>:8766/v1
GATEWAY_PORT_DEFAULT = 8766

GATEWAY_SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def redact_text(text: str) -> str:
    """脱敏单段文本；空串/纯空白原样返回。"""
    if not text or not text.strip():
        return text
    return redact(text).redacted_text


def redact_content(content: Any) -> Any:
    """脱敏 message.content：str 直接脱敏；list（多模态）只脱敏 text 部分。

    image_url / input_audio 等非文本部分原样保留（v1 不处理图片内的文字，
    图片 OCR 脱敏是 computer-use 截图链路的独立课题）。
    """
    if isinstance(content, str):
        return redact_text(content)
    if isinstance(content, list):
        parts: list[Any] = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                p = dict(part)
                p["text"] = redact_text(p["text"])
                parts.append(p)
            else:
                parts.append(part)
        return parts
    return content


def redact_messages(messages: list[dict]) -> list[dict]:
    """脱敏一组 OpenAI message。返回新 list，不修改入参。

    v1 只处理 content 字段；tool_calls[].function.arguments 的 JSON 脱敏
    留到后续（JSON 值类型敏感，需要 JSON-aware 脱敏，不能当字符串替换）。
    """
    out: list[dict] = []
    for message in messages:
        if not isinstance(message, dict):
            out.append(message)  # type: ignore[arg-type]  # 防御：非 dict 原样保留
            continue
        m = dict(message)
        if "content" in m:
            m["content"] = redact_content(m["content"])
        out.append(m)
    return out


def redact_messages_with_audit(messages: list[dict]) -> tuple[list[dict], dict]:
    """脱敏 messages 并返回 (redacted_messages, audit_summary)。

    audit_summary = {"total": N, "by_type": {"BANK_CARD": 2, ...}}，
    只含类型与数量，绝不含原始敏感值——供公司合规审计使用。
    """
    audit: dict[str, int] = {}
    out: list[dict] = []
    for message in messages:
        if not isinstance(message, dict):
            out.append(message)  # type: ignore[arg-type]
            continue
        m = dict(message)
        if "content" in m:
            content = m["content"]
            if isinstance(content, str):
                m["content"] = _redact_text_collect(content, audit)
            elif isinstance(content, list):
                parts: list[Any] = []
                for part in content:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        p = dict(part)
                        p["text"] = _redact_text_collect(p["text"], audit)
                        parts.append(p)
                    else:
                        parts.append(part)
                m["content"] = parts
        out.append(m)
    return out, {"total": sum(audit.values()), "by_type": audit}


def _redact_text_collect(text: str, audit: dict[str, int]) -> str:
    """脱敏单段文本并累计审计（类型 → 出现次数）。"""
    if not text or not text.strip():
        return text
    result = redact(text)
    for entity in result.entities:
        audit[entity["type"]] = audit.get(entity["type"], 0) + entity["occurrences"]
    return result.redacted_text


def _log_audit(model: str, audit: dict) -> None:
    """审计日志：一行 JSON 到 stdout（systemd / Docker 收集），不含原始值。

    SECRETGATOR_AUDIT=0 可关闭（例如上游自带审计时避免重复记录）。
    """
    if (os.environ.get("SECRETGATOR_AUDIT") or "1") == "0":
        return
    entry = {
        "event": "gateway-redact",
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": model,
        "redacted_total": audit["total"],
        "redacted_by_type": audit["by_type"],
    }
    print(json.dumps(entry, ensure_ascii=False), flush=True)


# ------------------------------------------------------------------ 转发


def _make_client(creds):
    """构造下游 LLM 客户端（seam：测试里可替换）。"""
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=creds.api_key, base_url=creds.base_url, timeout=120.0, max_retries=0)


def _forward_params(payload: dict, creds) -> dict:
    """构造转发给真实 LLM 的参数：messages 脱敏（带审计），model 缺省用配置值。

    显式剔除 messages / stream / api_key（api_key 是头字段，绝不透传 body）。
    """
    messages, audit = redact_messages_with_audit(payload.get("messages", []))
    if audit["total"]:
        _log_audit(payload.get("model") or creds.model, audit)
    params = {k: v for k, v in payload.items() if k not in ("messages", "stream", "api_key")}
    params["messages"] = messages
    params["model"] = payload.get("model") or creds.model
    return params


async def proxy_chat_completion(creds, payload: dict) -> dict:
    """非流式：脱敏 → 转发 → 返回完整 OpenAI 响应 dict。"""
    client = _make_client(creds)
    response = await client.chat.completions.create(**_forward_params(payload, creds))
    return response.model_dump()


async def stream_proxy(creds, payload: dict) -> AsyncIterator[dict]:
    """流式：脱敏 → 转发 → 逐 chunk 返回 OpenAI chunk dict。"""
    client = _make_client(creds)
    stream = await client.chat.completions.create(**_forward_params(payload, creds), stream=True)
    async for chunk in stream:
        yield chunk.model_dump()


# ------------------------------------------------------------------ 网关应用


def _parse_int_env(name: str, default: int) -> int:
    try:
        return int((os.environ.get(name) or "").strip() or str(default))
    except ValueError:
        return default


def _parse_cidrs(raw: str) -> list:
    nets = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            nets.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            continue
    return nets


def _client_ip(request: Request):
    """取真实客户端 IP：优先 X-Forwarded-For（nginx 反代时置为真实来源）。"""
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    host = forwarded or (request.client.host if request.client else "")
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def create_gateway_app() -> FastAPI:
    """网关中间件应用：固定端口 + 可选网关密钥/白名单/限速，供外部 AI 客户端接入。

    与主应用（随机端口 + 一次性 token，供 Electron 渲染进程）分离：
    网关只暴露 /v1/chat/completions，任何 OpenAI 兼容客户端把 base_url
    指向 http://<host>:<port>/v1 即可，请求在离机前被本地脱敏。

    全部设置都是环境变量（见 backend/.env.example）：
      SECRETGATOR_GATEWAY_KEY   网关鉴权密钥（未配置 = 信任内网，适合仅回环）
      SECRETGATOR_ALLOW_IPS     IP 白名单（逗号分隔 CIDR，空 = 不限制）
      SECRETGATOR_RATE_LIMIT    每 IP 每分钟请求数（0 = 不限）
      SECRETGATOR_AUDIT         1 开审计 / 0 关
    """
    app = FastAPI(title="SecretGator 网关", version=__version__)

    gateway_key = (os.environ.get("SECRETGATOR_GATEWAY_KEY") or "").strip()
    rate_limit = _parse_int_env("SECRETGATOR_RATE_LIMIT", 0)
    allowed_nets = _parse_cidrs(os.environ.get("SECRETGATOR_ALLOW_IPS") or "")
    hits: dict[str, list[float]] = {}

    def require_access(request: Request) -> None:
        # 1. 网关密钥（可选）
        if gateway_key:
            provided = request.headers.get("x-gateway-key") or ""
            auth = request.headers.get("authorization") or ""
            if not provided and auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
            if not provided or not secrets.compare_digest(provided, gateway_key):
                raise HTTPException(status_code=401, detail="缺少或无效的网关密钥")
        # 2. IP 白名单（可选）
        if allowed_nets:
            client_ip = _client_ip(request)
            if client_ip is None or not any(client_ip in net for net in allowed_nets):
                raise HTTPException(status_code=403, detail="来源 IP 不在允许列表")
        # 3. 限速（可选，按 IP 每分钟滑动窗口）
        if rate_limit > 0:
            ip = str(_client_ip(request) or "unknown")
            now = time.monotonic()
            q = [t for t in hits.get(ip, []) if now - t < 60]
            if len(q) >= rate_limit:
                hits[ip] = q
                raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
            q.append(now)
            hits[ip] = q

    @app.post("/v1/chat/completions")
    async def gateway_chat_completions(request: Request):
        require_access(request)
        try:
            payload = await request.json()
        except json.JSONDecodeError:
            return _gateway_error(400, "请求体不是合法 JSON", "BAD_REQUEST")
        creds = settings.load_credentials()
        if not creds.api_key:
            return _gateway_error(400, "尚未配置 API Key，请先在 SecretGator 设置中填写。", "CONFIG_MISSING")

        stream = bool(payload.get("stream", False))
        if stream:
            async def event_stream() -> AsyncIterator[str]:
                try:
                    async for chunk in stream_proxy(creds, payload):
                        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                except Exception as exc:  # noqa: BLE001
                    code, message = classify_error(exc)
                    yield f"data: {json.dumps({'error': {'code': code, 'message': message}}, ensure_ascii=False)}\n\n"

            return StreamingResponse(event_stream(), media_type="text/event-stream", headers=GATEWAY_SSE_HEADERS)

        try:
            result = await proxy_chat_completion(creds, payload)
        except Exception as exc:  # noqa: BLE001
            code, message = classify_error(exc)
            return _gateway_error(502, message, code)
        return JSONResponse(content=result)

    return app


def _gateway_error(status_code: int, detail: str, code: str | None = None) -> JSONResponse:
    body: dict = {"detail": detail}
    if code:
        body["code"] = code
    return JSONResponse(status_code=status_code, content=body)
