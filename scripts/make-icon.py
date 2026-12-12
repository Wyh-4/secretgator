#!/usr/bin/env python
"""生成 SecretGator 应用图标。

设计：深色圆角底（#0b0d10 系）+ 青色 "DR" 字形 + 扫描线意象 + 细边框微光。
输出：build/icon.png（256px）与 build/icon.ico（16/32/48/64/128/256 多尺寸）。

依赖：Pillow（backend/.venv 内安装）。
用法：backend\\.venv\\Scripts\\python.exe scripts\\make-icon.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:  # pragma: no cover - 环境提示
    sys.stderr.write("缺少 Pillow，请先执行：backend\\.venv\\Scripts\\python.exe -m pip install pillow\n")
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"

# Windows 控制台默认 GBK，统一成 UTF-8 避免中文/符号输出报错
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):  # pragma: no cover
    pass

MASTER = 1024  # 超采样画布
ICON_SIZE = 256
ICO_SIZES = [16, 32, 48, 64, 128, 256]

BG_TOP = (22, 27, 34)
BG_BOTTOM = (9, 11, 14)
CYAN = (34, 211, 238)
CYAN_DIM = (14, 116, 144)
WHITE = (236, 254, 255)


def vertical_gradient(width: int, height: int) -> Image.Image:
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(height - 1, 1)
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color + (255,))
    return image


def rounded_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def load_font(pixel_size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\impact.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, pixel_size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=pixel_size)  # Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()


def draw_tracked_text(draw: ImageDraw.ImageDraw, text: str, font, center_xy, tracking: int, fill):
    """绘制带字距的文字，返回整体包围盒。"""
    widths = []
    for char in text:
        left, _, right, _ = draw.textbbox((0, 0), char, font=font)
        widths.append(right - left)
    total = sum(widths) + tracking * (len(text) - 1)
    x = center_xy[0] - total / 2
    top = min(draw.textbbox((0, 0), char, font=font)[1] for char in text)
    bottom = max(draw.textbbox((0, 0), char, font=font)[3] for char in text)
    y = center_xy[1] - (top + bottom) / 2
    for char, width in zip(text, widths):
        draw.text((x, y), char, font=font, fill=fill)
        x += width + tracking
    return (center_xy[0] - total / 2, center_xy[1] - (bottom - top) / 2, center_xy[0] + total / 2, center_xy[1] + (bottom - top) / 2)


def build_icon() -> tuple[Image.Image, Path, Path]:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    radius = int(MASTER * 0.2)
    canvas = vertical_gradient(MASTER, MASTER)

    # 背景：倾斜的暗色高光，避免纯平
    sheen = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon(
        [(0, int(MASTER * 0.72)), (MASTER, int(MASTER * 0.28)), (MASTER, MASTER), (0, MASTER)],
        fill=(30, 41, 54, 110),
    )
    canvas = Image.alpha_composite(canvas, sheen)

    # 青色氛围光（在字形后面）
    glow = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse(
        [int(MASTER * 0.16), int(MASTER * 0.10), int(MASTER * 0.84), int(MASTER * 0.90)],
        fill=CYAN + (40,),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(MASTER * 0.07))
    canvas = Image.alpha_composite(canvas, glow)

    # "DR" 字形：先画模糊光晕，再叠清晰字形
    font = load_font(int(MASTER * 0.46))
    text = "DR"
    tracking = int(MASTER * 0.02)
    center = (MASTER / 2, MASTER * 0.47)

    text_layer = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    draw_tracked_text(text_draw, text, font, center, tracking, WHITE + (255,))

    halo = text_layer.filter(ImageFilter.GaussianBlur(MASTER * 0.012))
    halo_alpha = halo.getchannel("A").point(lambda value: int(value * 0.9))
    halo_tinted = Image.new("RGBA", (MASTER, MASTER), CYAN + (0,))
    halo_tinted.putalpha(halo_alpha)
    halo_tinted = halo_tinted.filter(ImageFilter.GaussianBlur(MASTER * 0.03))
    canvas = Image.alpha_composite(canvas, halo_tinted)
    canvas = Image.alpha_composite(canvas, text_layer)

    # 扫描线：横向细线，覆盖整体，营造"扫描/本地处理"的意象
    scan = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    scan_draw = ImageDraw.Draw(scan)
    step = max(4, int(MASTER * 0.026))
    line_width = max(1, int(MASTER * 0.004))
    for index, y in enumerate(range(0, MASTER, step)):
        alpha = 26 if index % 2 == 0 else 14
        scan_draw.line([(0, y), (MASTER, y)], fill=(120, 220, 240, alpha), width=line_width)
    canvas = Image.alpha_composite(canvas, scan)

    # 扫描高亮线（一条青色亮线）
    sweep = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    ImageDraw.Draw(sweep).line(
        [(int(MASTER * 0.12), int(MASTER * 0.70)), (int(MASTER * 0.88), int(MASTER * 0.70))],
        fill=CYAN + (150,),
        width=max(2, int(MASTER * 0.006)),
    )
    sweep = sweep.filter(ImageFilter.GaussianBlur(MASTER * 0.004))
    canvas = Image.alpha_composite(canvas, sweep)

    # 圆角裁切 + 细边框
    mask = rounded_mask(MASTER, radius)
    canvas.putalpha(mask)
    border = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle(
        [int(MASTER * 0.012), int(MASTER * 0.012), MASTER - int(MASTER * 0.012), MASTER - int(MASTER * 0.012)],
        radius=radius - int(MASTER * 0.012),
        outline=(70, 200, 225, 130),
        width=max(2, int(MASTER * 0.008)),
    )
    border.putalpha(Image.composite(border.getchannel("A"), Image.new("L", (MASTER, MASTER), 0), mask))
    canvas = Image.alpha_composite(canvas, border)

    # 导出
    icon_256 = canvas.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
    png_path = BUILD_DIR / "icon.png"
    icon_256.save(png_path, format="PNG")

    ico_path = BUILD_DIR / "icon.ico"
    icon_256.save(ico_path, format="ICO", sizes=[(size, size) for size in ICO_SIZES])

    return icon_256, png_path, ico_path


def verify(png_path: Path, ico_path: Path) -> None:
    with Image.open(png_path) as image:
        if image.size != (ICON_SIZE, ICON_SIZE):
            raise SystemExit(f"icon.png 尺寸异常：{image.size}")
    with Image.open(ico_path) as image:
        sizes = sorted(image.info.get("sizes", []))
        if not sizes:
            raise SystemExit("icon.ico 未包含任何尺寸信息")
        if max(size[0] for size in sizes) < 256:
            raise SystemExit(f"icon.ico 缺少 256px 尺寸：{sizes}")
    if png_path.stat().st_size < 1024 or ico_path.stat().st_size < 2048:
        raise SystemExit("图标文件体积异常（疑似生成失败）")


def main() -> int:
    _, png_path, ico_path = build_icon()
    verify(png_path, ico_path)
    with Image.open(ico_path) as image:
        sizes = sorted(image.info.get("sizes", []))
    print(f"OK {png_path}  ({png_path.stat().st_size} bytes, {ICON_SIZE}x{ICON_SIZE})")
    print(f"OK {ico_path}  ({ico_path.stat().st_size} bytes, sizes={[s[0] for s in sizes]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
