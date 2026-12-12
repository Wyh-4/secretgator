"""运行期设施：端口申请、token、握手输出、runtime.json。

契约（docs/CONTRACT.md §1）：后端只监听 127.0.0.1，端口由系统分配，启动完成后
输出一行 `__SECRETGATOR_READY__ {json}` 供 Electron 解析；token 只经 stdout 交给
Electron，不落盘（runtime.json 只含端口/pid/版本，便于排查）。
"""

from __future__ import annotations

import json
import os
import secrets
import socket
from dataclasses import dataclass
from pathlib import Path

READY_PREFIX = "__SECRETGATOR_READY__"
DEV_TOKEN = "dev-local-token"
DEV_PORT = 8765


@dataclass(frozen=True)
class RuntimeInfo:
    host: str
    port: int
    token: str
    pid: int
    version: str
    dev: bool

    def handshake(self) -> dict:
        return {
            "port": self.port,
            "token": self.token,
            "pid": self.pid,
            "version": self.version,
            "dev": self.dev,
        }

    def line(self) -> str:
        return f"{READY_PREFIX} {json.dumps(self.handshake(), ensure_ascii=False)}"


def bind_socket(host: str = "127.0.0.1", preferred_port: int = 0) -> socket.socket:
    """先尝试指定端口，被占用则退回系统分配，避免端口冲突。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((host, preferred_port))
    except OSError:
        sock.bind((host, 0))
    sock.listen(128)
    return sock


def announce(info: RuntimeInfo) -> None:
    """向 stdout 输出握手行，Electron 逐行解析。"""
    print(info.line(), flush=True)


def write_runtime_file(info: RuntimeInfo, config_dir: str | os.PathLike[str]) -> None:
    """写 runtime.json（不含 token），供人工排查使用。"""
    path = Path(config_dir) / "runtime.json"
    payload = {
        "pid": info.pid,
        "port": info.port,
        "host": info.host,
        "version": info.version,
        "dev": info.dev,
        "started_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:  # pragma: no cover - 目录不可写时不影响主流程
        pass


def new_token(dev: bool) -> str:
    return DEV_TOKEN if dev else secrets.token_hex(32)
