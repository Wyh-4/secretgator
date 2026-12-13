# -*- mode: python ; coding: utf-8 -*-
"""SecretGator 本地引擎的 PyInstaller 规格（契约 docs/CONTRACT.md §5）。

- onefile：单个 secretgator-backend.exe，由 electron-builder 放进 extraResources；
- console=False：用户全程看不到控制台窗口（stdout 仍通过 Electron 的管道工作，
  由 scripts/pyi_runtime_stdio.py 运行时钩子兜底恢复 sys.stdout/stderr）；
- datas：随包分发 app/redactor/data 下的词表（surnames / locations / english_*），
  运行时禁止下载任何模型或词表；
- hiddenimports：覆盖 uvicorn / fastapi / pydantic 动态导入的常用子模块。

构建：npm run build:backend（产物 backend/dist/secretgator-backend.exe）。
"""

import os

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

BASE = os.path.dirname(os.path.abspath(SPEC))
ROOT = os.path.dirname(BASE)
import sys as _sys
ICON = os.path.join(ROOT, "build", "icon.ico") if _sys.platform == "win32" else None
RUNTIME_HOOK = os.path.join(ROOT, "scripts", "pyi_runtime_stdio.py")


def _tree_datas(source_root, dest_prefix):
    """把目录树（跳过 __pycache__）转成 PyInstaller datas 列表。"""
    items = []
    if not os.path.isdir(source_root):
        return items
    for dirpath, dirnames, filenames in os.walk(source_root):
        dirnames[:] = [name for name in dirnames if name != "__pycache__"]
        rel = os.path.relpath(dirpath, source_root)
        dest = dest_prefix if rel == "." else os.path.join(dest_prefix, rel)
        for filename in filenames:
            items.append((os.path.join(dirpath, filename), dest))
    return items


# ---------------------------------------------------------------- 随包数据
DATA_DIR = os.path.join(BASE, "app", "redactor", "data")
datas = _tree_datas(DATA_DIR, os.path.join("app", "redactor", "data"))

# OCR 模型与词表随包分发（RapidOCR/PP-OCRv4），运行时不下载
try:
    datas += collect_data_files("rapidocr_onnxruntime")
except Exception:
    pass

# 其它可能随包分发的静态数据（词表目录已单独收集，这里跳过 data 避免重复）
_EXTRA_EXTENSIONS = (".json", ".yaml", ".yml", ".txt", ".csv", ".tsv", ".tpl")
for _dirpath, _dirnames, _filenames in os.walk(os.path.join(BASE, "app")):
    _dirnames[:] = [name for name in _dirnames if name not in ("__pycache__", "data")]
    _rel = os.path.relpath(_dirpath, os.path.join(BASE, "app"))
    _dest = "app" if _rel == "." else os.path.join("app", _rel)
    for _name in _filenames:
        if _name.endswith(_EXTRA_EXTENSIONS):
            datas.append((os.path.join(_dirpath, _name), _dest))

# 软隐私词表是运行必需的，缺了要显式失败，避免打出一个"能启动但一脱敏就崩"的包
_data_files = [name for name, _ in _tree_datas(DATA_DIR, "app/redactor/data")]
if not _data_files:
    raise SystemExit(f"打包失败：{DATA_DIR} 下没有任何词表文件。")

# ---------------------------------------------------------------- 隐式导入
hiddenimports = [
    # uvicorn：按字符串动态加载 loops/protocols/lifespan
    "uvicorn",
    "uvicorn.config",
    "uvicorn.main",
    "uvicorn.server",
    "uvicorn.supervisors",
    "uvicorn.workers",
    "uvicorn.logging",
    "uvicorn.importer",
    "uvicorn.middleware",
    "uvicorn.middleware.proxy_headers",
    "uvicorn.middleware.message_logger",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    # fastapi
    "fastapi",
    "fastapi.applications",
    "fastapi.routing",
    "fastapi.dependencies",
    "fastapi.dependencies.utils",
    "fastapi.encoders",
    "fastapi.exception_handlers",
    "fastapi.exceptions",
    "fastapi.middleware",
    "fastapi.middleware.cors",
    "fastapi.responses",
    "fastapi.staticfiles",
    "fastapi.params",
    "fastapi.utils",
    "fastapi.types",
    # starlette
    "starlette",
    "starlette.applications",
    "starlette.routing",
    "starlette.middleware",
    "starlette.middleware.cors",
    "starlette.responses",
    "starlette.staticfiles",
    "starlette.templating",
    "starlette.websockets",
    "starlette.datastructures",
    "starlette.concurrency",
    "starlette.background",
    "starlette.exceptions",
    # pydantic v2
    "pydantic",
    "pydantic_core",
    "pydantic.main",
    "pydantic.fields",
    "pydantic.networks",
    "pydantic.types",
    "pydantic._internal",
    "pydantic._internal._config",
    "pydantic._internal._validate_call",
    "pydantic.deprecated",
    "pydantic.deprecated.decorator",
    # 运行时/网络依赖
    "anyio",
    "anyio._backends",
    "anyio._backends._asyncio",
    "h11",
    "httpx",
    "httpcore",
    "openai",
    "email.mime.text",
    "email.parser",
    "email.utils",
    "json",
    "ssl",
    "secrets",
    "ctypes",
    "ctypes.wintypes",
    # OCR（RapidOCR + onnxruntime）
    "rapidocr_onnxruntime",
    *collect_submodules("rapidocr_onnxruntime"),
    "onnxruntime",
    "onnxruntime.capi",
    "onnxruntime.capi._pybind_state",
]

# OCR 依赖（rapidocr 模型 + onnxruntime DLL）必须完整打进单文件
_extra_datas, _extra_binaries, _extra_hidden = [], [], []
for _pkg in ("rapidocr_onnxruntime", "onnxruntime"):
    _d, _b, _h = collect_all(_pkg)
    _extra_datas += _d
    _extra_binaries += _b
    _extra_hidden += _h
datas += _extra_datas
binaries = _extra_binaries
hiddenimports += _extra_hidden

# 明确排除与运行无关的大件，控制体积。
# 注意：不要排除 asyncio.windows_events 等 Windows 事件循环依赖（uvicorn 需要）。
excludes = [
    "tkinter",
    "matplotlib",
    "pandas",
    "scipy",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
]

a = Analysis(
    [os.path.join(BASE, "app", "main.py")],
    pathex=[BASE],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[RUNTIME_HOOK] if os.path.exists(RUNTIME_HOOK) else [],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="secretgator-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    # Windows 用无控制台窗口；Linux/macOS 保持控制台模式（由 Electron 管道接管 stdio）
    console=(_sys.platform == "win32" and False) or (_sys.platform != "win32"),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON if os.path.exists(ICON) else None,
)
