"""BYOK 流式分析（OpenAI 兼容协议）。

契约（docs/CONTRACT.md §2.3）：只接受脱敏文本；流式事件为 start/delta/done/error；
所有异常都转成可读中文，绝不把原始堆栈或密钥抛给前端。
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from app.settings import Credentials

SYSTEM_PROMPT = """你是一名资深的后端工程师与故障排查专家，擅长从日志、traceback、配置片段中定位问题。

用户提供的文本已经在本地做过脱敏处理：形如 <IP_ADDRESS_1>、<API_KEY_1>、<PERSON_1>、<CONNECTION_STRING_1>
的占位符代表被替换掉的敏感值；同一占位符在全文指代同一个原始值。请不要猜测或还原这些占位符的具体内容。

请按以下结构用中文回答（Markdown）：
1. **问题定位**：最可能的根因，说明依据。
2. **修复步骤**：可执行的命令或代码修改，按顺序列出。
3. **排查建议**：还需要查看哪些日志/指标来确认。
如果信息不足，明确指出缺少什么，不要编造。"""


def _error_event(code: str, message: str) -> dict:
    return {"type": "error", "code": code, "message": message}


def classify_error(exc: BaseException) -> tuple[str, str]:
    """把 SDK/网络异常映射成 (错误码, 中文文案)。"""
    import openai

    detail = f"{exc}".lower()
    if isinstance(exc, openai.AuthenticationError):
        return "AUTH_FAILED", "API Key 无效或已过期，请在设置中检查。"
    if isinstance(exc, openai.PermissionDeniedError):
        return "AUTH_FAILED", "当前 API Key 没有访问该模型的权限。"
    if isinstance(exc, openai.APITimeoutError):
        return "TIMEOUT", "请求超时，模型服务响应过慢，请稍后重试。"
    if isinstance(exc, (openai.APIConnectionError, httpx.ConnectError, httpx.NetworkError, OSError)):
        return "NETWORK_OFFLINE", "无法连接到模型接口，请检查网络连接与 Base URL。"
    if isinstance(exc, openai.RateLimitError):
        if "insufficient_quota" in detail or "quota" in detail or "balance" in detail:
            return "INSUFFICIENT_QUOTA", "账户额度不足，请检查所选服务商的余额。"
        return "RATE_LIMITED", "请求过于频繁（429），请稍后重试。"
    if isinstance(exc, openai.NotFoundError):
        return "MODEL_NOT_FOUND", "模型名称或接口路径不存在，请检查模型名称与 Base URL。"
    if isinstance(exc, openai.BadRequestError):
        return "BAD_REQUEST", "请求被模型服务拒绝，请检查模型名称与参数。"
    if isinstance(exc, openai.InternalServerError):
        return "SERVER_ERROR", "模型服务端异常，请稍后重试。"
    if "timeout" in detail or "timed out" in detail:
        return "TIMEOUT", "请求超时，请稍后重试。"
    if "connection" in detail or "getaddrinfo" in detail or "name or service" in detail:
        return "NETWORK_OFFLINE", "无法连接到模型接口，请检查网络连接与 Base URL。"
    return "SERVER_ERROR", "分析请求失败，请检查接口地址、模型名称与 API Key。"


def _build_messages(redacted_text: str, instruction: str | None) -> list[dict]:
    user_parts = [SYSTEM_PROMPT, ""]
    if instruction and instruction.strip():
        user_parts.append(f"用户的额外要求：{instruction.strip()}")
        user_parts.append("")
    user_parts.append("以下是需要分析的脱敏文本：")
    user_parts.append("```")
    user_parts.append(redacted_text)
    user_parts.append("```")
    return [{"role": "user", "content": "\n".join(user_parts)}]


async def stream_analysis(
    creds: Credentials,
    redacted_text: str,
    instruction: str | None = None,
) -> AsyncIterator[dict]:
    from openai import AsyncOpenAI

    try:
        client = AsyncOpenAI(
            api_key=creds.api_key,
            base_url=creds.base_url,
            # 注意：openai>=2 的底层 HTTP 客户端（httpx2）不接受 httpx.Timeout 实例，
            # 这里用数字秒数，兼容 1.x / 2.x / 3.x 各版本。
            timeout=120.0,
            max_retries=0,
        )
    except Exception as exc:  # noqa: BLE001
        code, message = classify_error(exc)
        yield _error_event(code, message)
        return

    yield {"type": "start", "model": creds.model}

    finish_reason: str | None = None
    usage: dict | None = None
    try:
        stream = await client.chat.completions.create(
            model=creds.model,
            messages=_build_messages(redacted_text, instruction),
            stream=True,
            temperature=0.3,
            max_tokens=2048,
        )
        async for chunk in stream:
            chunk_usage = getattr(chunk, "usage", None)
            if chunk_usage is not None:
                usage = {
                    "prompt_tokens": getattr(chunk_usage, "prompt_tokens", None),
                    "completion_tokens": getattr(chunk_usage, "completion_tokens", None),
                    "total_tokens": getattr(chunk_usage, "total_tokens", None),
                }
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            choice = choices[0]
            delta = getattr(choice, "delta", None)
            text = getattr(delta, "content", None) if delta is not None else None
            if text:
                yield {"type": "delta", "text": text}
            if getattr(choice, "finish_reason", None):
                finish_reason = choice.finish_reason
    except Exception as exc:  # noqa: BLE001
        code, message = classify_error(exc)
        yield _error_event(code, message)
        return

    yield {"type": "done", "finish_reason": finish_reason or "stop", "usage": usage}
