"""FastAPI 本地核心服务入口。

启动方式：
    python -m app.main --dev                      # 开发：固定 8765 + dev-local-token
    secretgator-backend.exe --config-dir <dir>   # 生产：随机端口 + 一次性 token

契约见 docs/CONTRACT.md §1 / §2。
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import sys
import threading
from collections.abc import AsyncIterator

import uvicorn
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from app import __version__, extractor, ocr as ocr_module, runtime, settings
from app.analyzer import classify_error, stream_analysis
from app.gateway import GATEWAY_PORT_DEFAULT, create_gateway_app
from app.redactor.pipeline import MAX_TEXT_LENGTH, RedactOptions, redact
from app.redactor.regex_layer import find_strong_secrets
from app.schemas import (
    AnalyzeRequest,
    ConfigTestRequest,
    ConfigTestResponse,
    ConfigUpdate,
    ExtractRequest,
    ExtractResponse,
    OcrRequest,
    OcrResponse,
    ConfigView,
    RedactRequest,
    RedactResponse,
)

CORS_ORIGIN_REGEX = r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|file://.*|app://secretgator|null)$"

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _json_error(status_code: int, detail: str, code: str | None = None) -> JSONResponse:
    body: dict = {"detail": detail}
    if code:
        body["code"] = code
    return JSONResponse(status_code=status_code, content=body)


def require_token(request: Request) -> None:
    """本地一次性 token 校验：防止本机其它程序随意调用并读取配置。"""
    header = request.headers.get("x-dr-token") or ""
    if not header:
        auth = request.headers.get("authorization") or ""
        if auth.lower().startswith("bearer "):
            header = auth[7:].strip()
    expected = request.app.state.token
    if not header or not secrets.compare_digest(header, expected):
        raise HTTPException(status_code=401, detail="缺少或无效的本地令牌")


def create_app(token: str, dev: bool = False) -> FastAPI:
    app = FastAPI(
        title="SecretGator 本地核心",
        version=__version__,
        docs_url="/docs" if dev else None,
        redoc_url=None,
        openapi_url="/openapi.json" if dev else None,
    )
    app.state.token = token
    app.state.dev = dev

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=CORS_ORIGIN_REGEX,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["*"],
        max_age=600,
    )

    @app.get("/api/health")
    def health() -> dict:
        # 免 token：Electron 启动时序需要先探活；不返回任何敏感信息。
        return {
            "status": "ok",
            "version": __version__,
            "mode": "local",
            "ner": "rule+dict",
            "encryption": "dpapi" if settings.dpapi_available() else "plaintext",
            "max_text_length": MAX_TEXT_LENGTH,
            "dev": dev,
        }

    protected = APIRouter(dependencies=[Depends(require_token)])

    @protected.post("/api/redact", response_model=RedactResponse)
    def api_redact(payload: RedactRequest) -> RedactResponse:
        text = payload.text or ""
        if not text.strip():
            raise HTTPException(status_code=400, detail="文本不能为空，请粘贴需要脱敏的日志或代码。")
        if len(text) > MAX_TEXT_LENGTH:
            raise HTTPException(
                status_code=413,
                detail=f"文本长度 {len(text)} 字符，超过单次处理上限 {MAX_TEXT_LENGTH} 字符，请分段处理。",
            )
        try:
            result = redact(text, RedactOptions(enable_ner=payload.options.enable_ner))
        except ValueError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        return RedactResponse(
            redacted_text=result.redacted_text,
            entities=result.entities,  # type: ignore[arg-type]
            spans=result.spans,  # type: ignore[arg-type]
            stats=result.stats,  # type: ignore[arg-type]
        )

    @protected.post("/api/analyze")
    async def api_analyze(payload: AnalyzeRequest):
        text = payload.redacted_text or ""
        if not text.strip():
            return _json_error(400, "脱敏文本不能为空，请先完成脱敏。", "BAD_REQUEST")
        if len(text) > MAX_TEXT_LENGTH:
            return _json_error(413, f"脱敏文本超过 {MAX_TEXT_LENGTH} 字符上限，请先精简。", "BAD_REQUEST")

        # 兜底防呆：服务端再扫一遍强格式敏感信息，命中即拒发（契约 §2.3）
        guard_hits = find_strong_secrets(text)
        if guard_hits:
            kinds = "、".join(sorted({hit["type"] for hit in guard_hits}))
            return _json_error(
                400,
                f"检测到疑似未脱敏的敏感信息（{kinds}），已阻止发送。请重新脱敏后再试。",
                "SENSITIVE_CONTENT",
            )

        creds = settings.load_credentials(payload.api_key)
        if not creds.api_key:
            return _json_error(400, "尚未配置 API Key，请先在设置中填写后再分析。", "CONFIG_MISSING")

        async def event_stream() -> AsyncIterator[str]:
            async for event in stream_analysis(creds, text, payload.instruction):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream", headers=SSE_HEADERS)

    @protected.post("/api/extract", response_model=ExtractResponse)
    def api_extract(payload: ExtractRequest):
        """解析上传文件（PDF / Word .docx / TXT / Markdown），本地提取文字。"""
        if not payload.filename or not payload.data:
            raise HTTPException(status_code=400, detail="请上传 PDF、Word (.docx)、TXT 或 Markdown 文件。")
        try:
            result = extractor.extract_file(payload.filename, payload.data)
        except extractor.ExtractError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return ExtractResponse(**result)

    @protected.post("/api/ocr", response_model=OcrResponse)
    def api_ocr(payload: OcrRequest):
        """本地 OCR（Windows 自带引擎，离线）。返回可编辑初稿，前端要求人工核对。"""
        if not payload.image or len(payload.image) < 32:
            raise HTTPException(status_code=400, detail="请粘贴一张图片（PNG / JPEG）。")
        try:
            image = ocr_module.decode_image(payload.image)
            result = ocr_module.ocr_image(image)
        except ocr_module.OcrError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return OcrResponse(**result)

    @protected.get("/api/config", response_model=ConfigView)
    def api_get_config() -> ConfigView:
        return ConfigView(**settings.config_view())

    @protected.put("/api/config", response_model=ConfigView)
    def api_save_config(payload: ConfigUpdate) -> ConfigView:
        try:
            view = settings.save_config(payload.model_dump(exclude_unset=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return ConfigView(**view)

    @protected.post("/api/config/test", response_model=ConfigTestResponse)
    def api_test_config(payload: ConfigTestRequest) -> ConfigTestResponse:
        creds = settings.load_credentials(payload.api_key)
        if payload.base_url:
            try:
                base_url = settings.normalize_base_url(payload.base_url)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            creds = settings.Credentials(
                base_url=base_url,
                model=(payload.model or creds.model),
                api_key=creds.api_key,
                key_source=creds.key_source,
            )
        elif payload.model:
            creds = settings.Credentials(
                base_url=creds.base_url,
                model=payload.model,
                api_key=creds.api_key,
                key_source=creds.key_source,
            )
        result = settings.test_connection(creds)
        return ConfigTestResponse(**result)

    app.include_router(protected)
    return app


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="secretgator-backend", description="SecretGator 本地核心服务")
    parser.add_argument("--host", default="127.0.0.1", help="仅用于调试，默认只监听 127.0.0.1")
    parser.add_argument("--port", type=int, default=0, help="0 表示由系统分配空闲端口")
    parser.add_argument("--dev", action="store_true", help="开发模式：固定 8765 端口与 dev-local-token")
    parser.add_argument("--config-dir", default=None, help="配置目录（由 Electron 传入 userData）")
    parser.add_argument(
        "--gateway-port",
        type=int,
        default=GATEWAY_PORT_DEFAULT,
        help="网关中间件固定端口（0 表示关闭，默认 8766）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.config_dir:
        settings.set_config_dir(args.config_dir)

    token = runtime.new_token(args.dev)
    preferred_port = runtime.DEV_PORT if args.dev else max(0, args.port)
    sock = runtime.bind_socket(args.host, preferred_port)
    port = sock.getsockname()[1]

    info = runtime.RuntimeInfo(
        host=args.host,
        port=port,
        token=token,
        pid=os.getpid(),
        version=__version__,
        dev=args.dev,
    )
    runtime.write_runtime_file(info, settings.config_dir())
    runtime.announce(info)

    app = create_app(token=token, dev=args.dev)
    config = uvicorn.Config(
        app,
        host=args.host,
        port=port,
        log_level="info",
        access_log=False,  # 不记录请求行，避免把用户文本写进日志
        log_config=None,
        timeout_keep_alive=75,
    )
    server = uvicorn.Server(config)

    # 网关中间件：固定端口 + 免 token（仅回环），在独立 daemon 线程里跑，
    # 避免与主服务抢事件循环/信号处理器。端口被占用则跳过，不影响主应用。
    if args.gateway_port and args.gateway_port > 0:
        gateway_sock = _bind_fixed_port(args.host, args.gateway_port)
        if gateway_sock is not None:
            _start_gateway_server(gateway_sock, args.host, args.gateway_port)
            print(f"[gateway] 中间件已启动：http://{args.host}:{args.gateway_port}/v1（免 token，仅回环）", flush=True)
        else:
            print(f"[gateway] 警告：端口 {args.gateway_port} 被占用，中间件未启动。", flush=True)

    server.run(sockets=[sock])
    return 0


def _bind_fixed_port(host: str, port: int) -> socket.socket | None:
    """绑定固定端口；被占用返回 None（不退回随机端口，保证客户端可写死地址）。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((host, port))
    except OSError:
        sock.close()
        return None
    sock.listen(128)
    return sock


def _start_gateway_server(sock: socket.socket, host: str, port: int) -> None:
    """在 daemon 线程里跑网关服务（固定端口，免 token）。"""
    app = create_gateway_app()
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="info",
        access_log=False,  # 不记录请求行，避免把用户文本写进日志
        log_config=None,
        timeout_keep_alive=75,
    )
    server = uvicorn.Server(config)

    def _run() -> None:
        try:
            server.run(sockets=[sock])
        except Exception as exc:  # noqa: BLE001
            print(f"[gateway] 中间件异常退出：{exc}", flush=True)

    thread = threading.Thread(target=_run, name="secretgator-gateway", daemon=True)
    thread.start()


if __name__ == "__main__":
    sys.exit(main())
