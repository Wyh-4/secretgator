r"""从任意图片生成 Windows 多尺寸图标：build/icon.ico + build/icon.png。

用法：
    backend\.venv\Scripts\python.exe scripts\make-icon-from-image.py <源图路径>

说明：源图最好 ≥ 256x256 的正方形；非正方形会居中裁切为正方形再缩放。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def load_square(path: Path) -> Image.Image:
    img = Image.open(path)
    if img.mode not in ("RGBA", "RGB"):
        img = img.convert("RGBA")
    if img.width != img.height:
        side = min(img.width, img.height)
        left = (img.width - side) // 2
        top = (img.height - side) // 2
        img = img.crop((left, top, left + side, top + side))
    # 源图小于 256 时用高质量放大，高于时缩小
    return img.resize((256, 256), Image.LANCZOS)


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: make-icon-from-image.py <源图路径>")
        return 2
    source = Path(sys.argv[1])
    if not source.exists():
        print(f"源图不存在: {source}")
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    base = load_square(source)
    base.save(BUILD / "icon.png")
    base.save(BUILD / "icon.ico", format="ICO", sizes=SIZES)
    print(f"生成完成: {BUILD / 'icon.ico'} / {BUILD / 'icon.png'}（源: {source}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
