"""本地配置与 API Key 存储。

契约（docs/CONTRACT.md §2.4）：
- 配置目录优先 --config-dir（Electron 传 app.getPath('userData')），否则 %APPDATA%\\SecretGator；
- Windows 用 DPAPI 加密密钥（ctypes 调 CryptProtectData，无额外依赖）；
- 密钥优先级：请求级临时 key > 配置文件 > 环境变量；
- 明文密钥绝不进入日志、绝不通过 GET /api/config 返回。
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

ENV_API_KEY = "SECRETGATOR_API_KEY"
ENV_BASE_URL = "SECRETGATOR_BASE_URL"
ENV_MODEL = "SECRETGATOR_MODEL"
ENV_CONFIG_DIR = "SECRETGATOR_CONFIG_DIR"

_config_dir_override: Path | None = None


def set_config_dir(path: str | os.PathLike[str] | None) -> None:
    """由 main.py 在启动时注入 --config-dir。"""
    global _config_dir_override
    _config_dir_override = Path(path).expanduser() if path else None


def config_dir() -> Path:
    override = _config_dir_override
    if override is None and os.environ.get(ENV_CONFIG_DIR):
        override = Path(os.environ[ENV_CONFIG_DIR]).expanduser()
    if override is not None:
        directory = override
    elif os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        directory = Path(base) / "SecretGator"
    elif sys.platform == "darwin":
        directory = Path.home() / "Library" / "Application Support" / "SecretGator"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        directory = Path(base) / "SecretGator"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def config_file() -> Path:
    return config_dir() / "config.json"


# ------------------------------------------------------------------ DPAPI

_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_uint32),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def dpapi_available() -> bool:
    return os.name == "nt" and hasattr(ctypes, "windll")


def _dpapi(data: bytes, protect: bool) -> bytes | None:
    if not dpapi_available():
        return None
    crypto = ctypes.windll.crypt32
    kernel = ctypes.windll.kernel32
    buffer = ctypes.create_string_buffer(data, len(data))
    blob_in = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DataBlob()
    try:
        if protect:
            ok = crypto.CryptProtectData(
                ctypes.byref(blob_in), None, None, None, None,
                _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
            )
        else:
            ok = crypto.CryptUnprotectData(
                ctypes.byref(blob_in), None, None, None, None,
                _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
            )
        if not ok:
            return None
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel.LocalFree(blob_out.pbData)
    except Exception:
        return None


def encrypt_secret(value: str) -> tuple[str, bool]:
    """返回 (存盘值, 是否加密)。加密以 dpapi: 前缀标记。"""
    blob = _dpapi(value.encode("utf-8"), protect=True)
    if blob is None:
        return value, False
    return "dpapi:" + base64.b64encode(blob).decode("ascii"), True


def decrypt_secret(stored: str) -> str:
    if stored.startswith("dpapi:"):
        raw = base64.b64decode(stored[len("dpapi:") :])
        plain = _dpapi(raw, protect=False)
        return plain.decode("utf-8") if plain is not None else ""
    return stored


# ------------------------------------------------------------------ 读写


def _read_config() -> dict:
    path = config_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_config(data: dict) -> None:
    path = config_file()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover - Windows 上通常无效
        pass


@dataclass(frozen=True)
class Credentials:
    base_url: str
    model: str
    api_key: str
    key_source: str  # request | file | env | none


def normalize_base_url(value: str) -> str:
    value = (value or "").strip().rstrip("/")
    if not value:
        return DEFAULT_BASE_URL
    if not re.match(r"^https?://[^\s]+$", value):
        raise ValueError("接口地址必须以 http:// 或 https:// 开头")
    return value


def load_credentials(key_override: str | None = None) -> Credentials:
    data = _read_config()
    base_url = data.get("base_url") or os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL
    model = data.get("model") or os.environ.get(ENV_MODEL) or DEFAULT_MODEL
    base_url = normalize_base_url(str(base_url))

    if key_override:
        return Credentials(base_url=base_url, model=str(model), api_key=key_override.strip(), key_source="request")

    stored = data.get("api_key_enc") or data.get("api_key") or ""
    if stored:
        key = decrypt_secret(str(stored)).strip()
        if key:
            return Credentials(base_url=base_url, model=str(model), api_key=key, key_source="file")

    env_key = (os.environ.get(ENV_API_KEY) or "").strip()
    if env_key:
        return Credentials(base_url=base_url, model=str(model), api_key=env_key, key_source="env")

    return Credentials(base_url=base_url, model=str(model), api_key="", key_source="none")


def key_hint(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "…" + key[-2:]
    return f"{key[:3]}…{key[-4:]}"


def config_view() -> dict:
    data = _read_config()
    creds = load_credentials()
    if creds.key_source == "file":
        encrypted = bool(data.get("api_key_enc"))
    else:
        encrypted = dpapi_available()
    return {
        "base_url": creds.base_url,
        "model": creds.model,
        "has_api_key": bool(creds.api_key),
        "key_hint": key_hint(creds.api_key),
        "key_source": creds.key_source,
        "encrypted": encrypted,
        "dpapi_available": dpapi_available(),
        "config_dir": str(config_dir()),
    }


def save_config(payload: dict) -> dict:
    """保存配置。api_key 缺省表示不变；传空字符串表示清除。"""
    data = _read_config()

    if payload.get("base_url") is not None:
        data["base_url"] = normalize_base_url(str(payload["base_url"]))
    if payload.get("model") is not None:
        model = str(payload["model"]).strip()
        if not model:
            raise ValueError("模型名称不能为空")
        data["model"] = model

    if payload.get("clear_api_key"):
        data.pop("api_key_enc", None)
        data.pop("api_key", None)
    elif payload.get("api_key") is not None:
        raw = str(payload["api_key"]).strip()
        if raw:
            stored, encrypted = encrypt_secret(raw)
            data.pop("api_key", None)
            if encrypted:
                data["api_key_enc"] = stored
            else:
                data["api_key"] = stored
            data["encrypted"] = encrypted
        else:
            data.pop("api_key_enc", None)
            data.pop("api_key", None)

    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write_config(data)
    return config_view()


# ------------------------------------------------------------------ 连通性测试

_ERROR_MESSAGES: tuple[tuple[str, str], ...] = (
    ("insufficient_quota", "账户额度不足，请检查所选服务商余额。"),
    ("invalid_api_key", "API Key 无效或已过期，请在设置中检查。"),
    ("authentication", "API Key 无效或已过期，请在设置中检查。"),
    ("rate limit", "请求过于频繁（429），请稍后重试或检查配额。"),
    ("not found", "模型或接口路径不存在，请检查模型名称与接口地址。"),
    ("timed out", "连接超时，请检查网络或接口地址是否可达。"),
    ("timeout", "连接超时，请检查网络或接口地址是否可达。"),
    ("connection", "无法连接到接口地址，请检查网络与 Base URL。"),
    ("name or service not known", "无法解析接口域名，请检查网络连接。"),
    ("getaddrinfo", "无法解析接口域名，请检查网络连接。"),
)


def humanize_error(exc: BaseException) -> str:
    text = f"{type(exc).__name__}: {exc}".lower()
    for needle, message in _ERROR_MESSAGES:
        if needle in text:
            return message
    return "请求失败，请检查接口地址、模型名称与 API Key。"


def test_connection(creds: Credentials) -> dict:
    if not creds.api_key:
        return {"ok": False, "message": "尚未配置 API Key，请先在设置中填写。", "latency_ms": 0}
    started = time.perf_counter()
    try:
        from openai import OpenAI

        client = OpenAI(api_key=creds.api_key, base_url=creds.base_url, timeout=15.0, max_retries=0)
        client.chat.completions.create(
            model=creds.model,
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=1,
            temperature=0,
        )
        latency = int((time.perf_counter() - started) * 1000)
        return {"ok": True, "message": f"连接成功（{latency}ms）", "latency_ms": latency}
    except Exception as exc:  # noqa: BLE001 - 所有异常都要转成可读中文
        latency = int((time.perf_counter() - started) * 1000)
        return {"ok": False, "message": humanize_error(exc), "latency_ms": latency}
