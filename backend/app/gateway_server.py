"""SecretGator 网关中间件 —— 自托管服务器入口（v0.5.0）。

小公司部署在自己的服务器/VPS 上：团队所有发往云模型的请求先经过它本地脱敏
再转发，敏感数据不离开公司网络。不依赖 Electron 桌面端，一条命令起服务：

    SECRETGATOR_API_KEY=sk-... SECRETGATOR_GATEWAY_KEY=团队密钥 python -m app.gateway_server

或指定配置目录（config.json 存 base_url / model / api_key）：
    python -m app.gateway_server --config-dir /etc/secretgator --port 8766

部署、接线与"出站白名单强制经过"见 docs/GATEWAY.md。
"""

from __future__ import annotations

import argparse
import os
import sys

import uvicorn

from app import settings
from app.gateway import GATEWAY_PORT_DEFAULT, create_gateway_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="secretgator-gateway",
        description="SecretGator 网关中间件：自托管 LLM 数据过滤层（本地脱敏 → 转发 → 审计）",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("SECRETGATOR_HOST", "0.0.0.0"),
        help="监听地址（服务器部署 0.0.0.0；本机测试 127.0.0.1）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("SECRETGATOR_PORT", str(GATEWAY_PORT_DEFAULT))),
        help=f"监听端口（默认 {GATEWAY_PORT_DEFAULT}，可用 SECRETGATOR_PORT 覆盖）",
    )
    parser.add_argument("--config-dir", default=None, help="配置目录（config.json 所在；默认按平台）")
    args = parser.parse_args(argv)

    if args.config_dir:
        settings.set_config_dir(args.config_dir)

    creds = settings.load_credentials()
    if not creds.api_key:
        print("[gateway] 警告：未配置上游 API Key（SECRETGATOR_API_KEY 或 config.json），所有请求将被拒绝。", flush=True)

    gateway_key = (os.environ.get("SECRETGATOR_GATEWAY_KEY") or "").strip()
    rate_limit = os.environ.get("SECRETGATOR_RATE_LIMIT") or "0"
    allow_ips = (os.environ.get("SECRETGATOR_ALLOW_IPS") or "").strip()
    audit_on = (os.environ.get("SECRETGATOR_AUDIT") or "1") != "0"

    app = create_gateway_app()
    config = uvicorn.Config(app, host=args.host, port=args.port, log_level="info", access_log=False, log_config=None)
    print(
        f"[gateway] SecretGator 网关已启动：http://{args.host}:{args.port}/v1"
        f" 上游={creds.base_url} 模型={creds.model}"
        f" 鉴权={'已启用(密钥)' if gateway_key else '未启用（信任内网）'}"
        f" 白名单={'开(' + allow_ips + ')' if allow_ips else '关'}"
        f" 限速={'每IP每分钟' + rate_limit if rate_limit != '0' else '关'}"
        f" 审计={'开' if audit_on else '关'}",
        flush=True,
    )
    uvicorn.Server(config).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
