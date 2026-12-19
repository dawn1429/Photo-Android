# -*- coding: utf-8 -*-
"""Photo 品牌图标生成器（v0.10.5）。
设计：深蓝渐变圆角底 + 带冷光的镜头内盘 + 粗而干净的银白光圈环与六道精确叶片切线（Lucide aperture 几何）。
旧版手写坐标错误导致线条混乱；本脚本统一生成 SVG、PWA PNG、Android 各密度 PNG 与自适应矢量。
"""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ICON_DIR = ROOT / "icons"
RES_DIR = ROOT / "android" / "app" / "src" / "main" / "res"
PREVIEW_DIR = ROOT / "screenshots" / "logo"

# Lucide aperture v1.94.0（ISC）的 24×24 原始路径，缩放到 512 画布放大 18 倍，中心 (256,256)，外圆半径 180。
LUCIDE_LINES = [
    ((14.31, 8.0), (20.05, 17.94)),
    ((9.69, 8.0), (21.17, 8.0)),
    ((7.38, 12.0), (13.12, 2.06)),
    ((9.69, 16.0), (3.95, 6.06)),
    ((14.31, 16.0), (2.83, 16.0)),
    ((16.62, 12.0), (10.88, 21.94)),
]
SILVER = (233, 244, 252, 255)
BG_STOPS = [(0.0, (34, 70, 101)), (0.5, (13, 31, 50)), (1.0, (5, 11, 19))]
LENS_STOPS = [(0.0, (44, 82, 112)), (0.45, (23, 52, 78)), (1.0, (11, 26, 43))]
SILVER_STOPS = [(0.0, (255, 255, 255)), (0.45, (226, 239, 249)), (1.0, (166, 193, 214))]


def gradient_rgb(s: int, stops, t=None, glow=False):
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) / max(1, s - 1)
    if t is None:
        t = np.clip(xx * .55 + yy * .45, 0, 1)
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    for c in range(3):
        vals = np.interp(t, [p[0] for p in stops], [p[1][c] for p in stops])
        if glow:
            g = np.exp(-(((xx - .24) ** 2 + (yy - .13) ** 2) / .15)) * .23
            vals = vals + g * 255 * (1 - t * .45)
        arr[..., c] = np.clip(vals, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def circle_mask(s: int, cx: float, cy: float, r: float):
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def draw_aperture_overlay(s: int, cx: float, cy: float, r: float, stroke: float, color=SILVER):
    """在透明图层上绘制外圆环 + 六条叶片切线，所有线端收在圆盘外沿内。"""
    f = r / 10.0  # Lucide 坐标相对中心 12 的半径比例：外圆 r=10 → 缩放 f
    lines = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    for (x1, y1), (x2, y2) in LUCIDE_LINES:
        p = (cx + (x1 - 12) * f, cy + (y1 - 12) * f)
        q = (cx + (x2 - 12) * f, cy + (y2 - 12) * f)
        w = max(1, int(round(stroke)))
        d.line([p, q], fill=color, width=w)
        for px, py in (p, q):
            d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], fill=color)
    # 切线先裁到外圆中心线 r，再画完整圆环盖住端点：外轮廓保持完美圆形，不出现圆头凸点。
    lines.putalpha(Image.composite(lines.getchannel("A"), Image.new("L", (s, s), 0), circle_mask(s, cx, cy, r)))
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    layer.alpha_composite(lines)
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=max(1, int(round(stroke))))
    return layer


def render_icon(size: int, shape: str = "rounded", disc_ratio: float = .355):
    scale = 4 if size <= 256 else 2
    s = size * scale
    bg = gradient_rgb(s, BG_STOPS, glow=True)
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    if shape == "rounded":
        md.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * .226), fill=255)
    elif shape == "circle":
        md.ellipse([0, 0, s - 1, s - 1], fill=255)
    else:
        md.rectangle([0, 0, s, s], fill=255)
    canvas.paste(bg, (0, 0), mask)
    cx = cy = s / 2.0
    r = s * disc_ratio
    stroke = s * .043
    outer = r + stroke / 2
    # 发光镜头内盘：深蓝径向渐变，左上略亮。
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    t = np.clip(((xx - (cx - outer)) * .52 + (yy - (cy - outer)) * .48) / (2 * outer), 0, 1)
    lens = gradient_rgb(s, LENS_STOPS, t=t)
    lens.putalpha(circle_mask(s, cx, cy, outer))
    # 外沿一圈极淡冷光边，提升深浅背景边界。
    rim = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(rim).ellipse([cx - outer, cy - outer, cx + outer, cy + outer], outline=(225, 242, 255, 70), width=max(2, int(s * .006)))
    canvas.alpha_composite(rim)
    canvas.alpha_composite(lens)
    canvas.alpha_composite(draw_aperture_overlay(s, cx, cy, r, stroke))
    canvas.putalpha(Image.composite(canvas.getchannel("A"), Image.new("L", (s, s), 0), mask))
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def make_svg():
    size = 512
    cx = cy = 256.0
    r = 180.0
    stroke = 22.0
    outer = r + stroke / 2
    f = r / 10.0
    lines = []
    for (x1, y1), (x2, y2) in LUCIDE_LINES:
        p = (cx + (x1 - 12) * f, cy + (y1 - 12) * f)
        q = (cx + (x2 - 12) * f, cy + (y2 - 12) * f)
        lines.append(f'      <path d="M{p[0]:.2f},{p[1]:.2f} L{q[0]:.2f},{q[1]:.2f}"/>')
    line_paths = "\n".join(lines)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" role="img" aria-label="Photo 光圈标志">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#1e3e5a"/>
      <stop offset="0.52" stop-color="#0b1a2b"/>
      <stop offset="1" stop-color="#040a11"/>
    </linearGradient>
    <radialGradient id="glow" cx="24%" cy="13%" r="72%">
      <stop offset="0" stop-color="#5b8cb0" stop-opacity="0.36"/>
      <stop offset="1" stop-color="#5b8cb0" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="lens" cx="30%" cy="24%" r="88%">
      <stop offset="0" stop-color="#345c7d"/>
      <stop offset="0.46" stop-color="#19364f"/>
      <stop offset="1" stop-color="#0b1a2b"/>
    </radialGradient>
    <linearGradient id="silver" gradientUnits="userSpaceOnUse" x1="64" y1="64" x2="448" y2="448">
      <stop offset="0" stop-color="#ffffff"/>
      <stop offset="0.45" stop-color="#e2eff9"/>
      <stop offset="1" stop-color="#a6c1d6"/>
    </linearGradient>
    <clipPath id="ringClip"><circle cx="256" cy="256" r="{r:.1f}"/></clipPath>
  </defs>
  <rect width="512" height="512" rx="116" fill="url(#bg)"/>
  <rect width="512" height="512" rx="116" fill="url(#glow)"/>
  <circle cx="256" cy="256" r="{outer:.1f}" fill="none" stroke="#e1f2ff" stroke-opacity="0.16" stroke-width="5"/>
  <circle cx="256" cy="256" r="{outer:.1f}" fill="url(#lens)"/>
  <g clip-path="url(#ringClip)" fill="none" stroke="url(#silver)" stroke-width="{stroke:.1f}" stroke-linecap="round" stroke-linejoin="round">
{line_paths}
  </g>
  <circle cx="256" cy="256" r="{r:.1f}" fill="none" stroke="url(#silver)" stroke-width="{stroke:.1f}"/>
</svg>
'''
    (ICON_DIR / "icon.svg").write_text(svg, encoding="utf-8")


def make_android_vectors():
    bg = '''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:aapt="http://schemas.android.com/aapt"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:pathData="M0,0h108v108h-108z">
        <aapt:attr name="android:fillColor">
            <gradient android:type="linear" android:startX="8" android:startY="4" android:endX="102" android:endY="106">
                <item android:offset="0" android:color="#FF1E3E5A"/>
                <item android:offset="0.52" android:color="#FF0B1A2B"/>
                <item android:offset="1" android:color="#FF040A11"/>
            </gradient>
        </aapt:attr>
    </path>
    <path android:pathData="M0,0h108v108h-108z">
        <aapt:attr name="android:fillColor">
            <gradient android:type="radial" android:centerX="24" android:centerY="13" android:gradientRadius="66">
                <item android:offset="0" android:color="#405B8CB0"/>
                <item android:offset="1" android:color="#005B8CB0"/>
            </gradient>
        </aapt:attr>
    </path>
</vector>
'''
    (RES_DIR / "drawable" / "ic_launcher_background.xml").write_text(bg, encoding="utf-8")

    # 108dp 自适应前景：中心 54，外圆半径 28.5，描边 3.2，圆头端点略收 1.5dp；整体不越过 66dp 安全区。
    cx = cy = 54.0
    r = 28.5
    stroke = 3.2
    outer = r + stroke / 2
    f = r / 10.0
    paths = []
    for (x1, y1), (x2, y2) in LUCIDE_LINES:
        p = (cx + (x1 - 12) * f, cy + (y1 - 12) * f)
        qx, qy = cx + (x2 - 12) * f, cy + (y2 - 12) * f
        # 将终点沿半径向内收 stroke/2，圆头刚好抵达原外圆中心线，被外环覆盖衔接。
        k = (r - stroke / 2) / r
        q = (cx + (qx - cx) * k, cy + (qy - cy) * k)
        paths.append(f'    <path android:strokeColor="#FFE9F4FC" android:strokeWidth="{stroke}" android:strokeLineCap="round" android:fillColor="#00000000" android:pathData="M{p[0]:.2f},{p[1]:.2f} L{q[0]:.2f},{q[1]:.2f}"/>')
    lines = "\n".join(paths)
    fg = f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:aapt="http://schemas.android.com/aapt"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <!-- Photo 银蓝光圈：冷光镜头内盘 + 精确六叶光圈线，粗线圆头，适配圆形/圆角方形桌面遮罩。 -->
    <path android:pathData="M54,{cy - outer:.2f} a{outer:.2f},{outer:.2f} 0 1,0 0,{2 * outer:.2f} a{outer:.2f},{outer:.2f} 0 1,0 0,{-2 * outer:.2f} Z">
        <aapt:attr name="android:fillColor">
            <gradient android:type="radial" android:centerX="44" android:centerY="42" android:gradientRadius="52">
                <item android:offset="0" android:color="#FF345C7D"/>
                <item android:offset="0.48" android:color="#FF19364F"/>
                <item android:offset="1" android:color="#FF0B1A2B"/>
            </gradient>
        </aapt:attr>
    </path>
    <path android:strokeColor="#33E1F2FF" android:strokeWidth="1.1" android:fillColor="#00000000"
        android:pathData="M54,{cy - outer:.2f} a{outer:.2f},{outer:.2f} 0 1,0 0,{2 * outer:.2f} a{outer:.2f},{outer:.2f} 0 1,0 0,{-2 * outer:.2f} Z"/>
{lines}
    <path android:strokeColor="#FFE9F4FC" android:strokeWidth="{stroke}" android:fillColor="#00000000"
        android:pathData="M54,{cy - r:.2f} a{r:.2f},{r:.2f} 0 1,0 0,{2 * r:.2f} a{r:.2f},{r:.2f} 0 1,0 0,{-2 * r:.2f} Z"/>
</vector>
'''
    (RES_DIR / "drawable" / "ic_launcher_foreground.xml").write_text(fg, encoding="utf-8")
    adaptive = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
'''
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        p = RES_DIR / "mipmap-anydpi-v26" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(adaptive, encoding="utf-8")


def main():
    ICON_DIR.mkdir(exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    make_svg()
    make_android_vectors()
    render_icon(192, "rounded", .355).save(ICON_DIR / "icon-192.png", optimize=True)
    render_icon(512, "rounded", .355).save(ICON_DIR / "icon-512.png", optimize=True)
    render_icon(512, "square", .325).save(ICON_DIR / "icon-maskable-512.png", optimize=True)
    densities = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
    for name, px in densities.items():
        folder = RES_DIR / f"mipmap-{name}"
        folder.mkdir(parents=True, exist_ok=True)
        render_icon(px, "rounded", .355).save(folder / "ic_launcher.png", optimize=True)
        render_icon(px, "circle", .345).save(folder / "ic_launcher_round.png", optimize=True)
    board = Image.new("RGB", (1120, 640), (15, 22, 30))
    big = render_icon(512, "rounded", .355)
    board.paste(big, (64, 64), big)
    x = 632
    for px in (128, 96, 64, 48, 32):
        im = render_icon(px, "rounded", .355)
        board.paste(im, (x, 90), im)
        x += px + 22
    circ = render_icon(160, "circle", .355)
    board.paste(circ, (656, 292), circ)
    sq = render_icon(160, "rounded", .355)
    board.paste(sq, (860, 292), sq)
    board.save(PREVIEW_DIR / "logo-preview.png", optimize=True)
    print("logo generated: clean aperture svg + pwa 192/512/maskable + android densities + adaptive vectors + preview")


if __name__ == "__main__":
    main()
