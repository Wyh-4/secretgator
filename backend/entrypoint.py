"""PyInstaller 打包入口（单文件后端 exe 的 __main__）。"""

from __future__ import annotations

import sys

from app.main import main

if __name__ == "__main__":
    sys.exit(main())
