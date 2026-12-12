"""PyInstaller 运行时钩子：在 windowed（console=False）构建中恢复 sys.stdout / sys.stderr。

背景：契约要求单文件后端以无控制台方式运行（用户全程看不到黑框），但握手协议依赖
stdout 的一行 `__SECRETGATOR_READY__ {json}`。Electron 用 stdio 管道拉起进程时
句柄 1/2 是有效的，但 noconsole 构建下 Python 可能把 sys.stdout/stderr 置为 None，
导致 `print(..., flush=True)` 抛 AttributeError 而启动失败。

这里在应用代码执行前按需从 fd 重新打开；若确实没有可用管道（用户直接双击 exe），
则退化为 devnull，保证进程不会因写日志而崩溃。
"""

import os
import sys


def _reopen(fd):
    try:
        return os.fdopen(fd, "w", encoding="utf-8", buffering=1, errors="replace", closefd=False)
    except OSError:
        return None


if sys.stdout is None:
    stream = _reopen(1)
    sys.stdout = stream if stream is not None else open(os.devnull, "w", encoding="utf-8")

if sys.stderr is None:
    stream = _reopen(2)
    sys.stderr = stream if stream is not None else open(os.devnull, "w", encoding="utf-8")

for _name in ("stdin",):
    if getattr(sys, _name, None) is None:
        try:
            setattr(sys, _name, open(os.devnull, "r", encoding="utf-8"))
        except OSError:
            pass
