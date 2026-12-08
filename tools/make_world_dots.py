#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成「点阵世界地图」**矢量**底图：images/map/world-dots.svg

为什么是矢量：这张图放在可缩放的地图上，位图放大必然模糊。
做法：每一行里连续的陆地点画成一条**水平虚线**，圆点由 `stroke-linecap: round`
生成 —— 七千多个点被压成几百条线段，文件只有几十 KB，任何缩放级别都清晰。

投影与裁切（必须与 tools/build_collab.py 完全一致）：
    等距圆柱（equirectangular）
    经度 -180 ~ 180  → x: 0 ~ 1000
    纬度  78 ~ -55   → y: 0 ~ 369
    即 x = (lon + 180) / 360 * 1000
       y = (78 - lat) / 133 * 369

数据源（公共领域）：Natural Earth 1:110m 陆地矢量
    https://github.com/nvkelso/natural-earth-vector （public domain）
下载只到临时目录，不进仓库。

用法：
    python tools/make_world_dots.py
    python tools/make_world_dots.py --input D:\\tmp\\ne_110m_land.geojson   # 离线/网络不稳时
    python tools/make_world_dots.py --step 1.2 --ratio 0.28                  # 调密度 / 点大小
"""

import json
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images" / "map" / "world-dots.svg"

# ——— 与 build_collab.py 共享的投影参数 ———
MAP_W = 1000
MAP_H = 369
LAT_TOP = 78.0
LAT_BOTTOM = -55.0

# ——— 底图外观 ———
STEP = 1.5                 # 采样网格（度）：越小越细，点也越多
DOT_RATIO = 0.30           # 点半径 / 网格宽度
COLOR = "#EFE6DE"          # 暖调浅棕（= 原来 228,213,199 @ 58% 压在纯白上的效果）

SOURCES = [
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_land.geojson",
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson",
]


def project(lon, lat):
    """经纬度 → 地图坐标（0..1000, 0..369）。"""
    x = (lon + 180.0) / 360.0 * MAP_W
    y = (LAT_TOP - lat) / (LAT_TOP - LAT_BOTTOM) * MAP_H
    return x, y


def fetch_geojson(tmpdir, keep):
    for url in SOURCES:
        try:
            print("下载: " + url)
            with urllib.request.urlopen(url, timeout=90) as resp:
                raw = resp.read()
            data = json.loads(raw.decode("utf-8"))
            print("   ok, %.0f KB" % (len(raw) / 1024.0))
            if keep:
                (tmpdir / "land.geojson").write_bytes(raw)
            return data
        except Exception as exc:  # noqa: BLE001
            print("   失败: %s" % exc)
    raise SystemExit("所有数据源都下载失败，请检查网络后重试")


def rings_from(data):
    """取出所有多边形的外环（忽略内环孔洞，110m 下影响可忽略）。"""
    rings = []
    for feat in data.get("features", []):
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        if gtype == "Polygon":
            if coords:
                rings.append(coords[0])
        elif gtype == "MultiPolygon":
            for poly in coords:
                if poly:
                    rings.append(poly[0])
    return rings


def build_mask(rings, px_per_deg=2.0):
    """把陆地多边形栅格化成位图，用于逐格判断是陆是海。"""
    mw = int(360 * px_per_deg)
    mh = int((LAT_TOP - LAT_BOTTOM) * px_per_deg)
    img = Image.new("L", (mw, mh), 0)
    draw = ImageDraw.Draw(img)

    def to_px(lon, lat):
        return ((lon + 180.0) * px_per_deg, (LAT_TOP - lat) * px_per_deg)

    for ring in rings:
        pts = [to_px(lon, lat) for lon, lat, *_ in ring]
        if len(pts) < 3:
            continue
        # 跨 180° 经线的多边形：向左、向右各平移整幅，保证接缝连续
        for dx in (-mw, 0, mw):
            draw.polygon([(x + dx, y) for x, y in pts], fill=255)
    return img, px_per_deg


def is_land(mask, px_per_deg, lon, lat):
    mw, mh = mask.size
    mx = int((lon + 180.0) * px_per_deg) % mw
    my = int((LAT_TOP - lat) * px_per_deg)
    return 0 <= my < mh and mask.getpixel((mx, my)) > 0


def build_svg(mask, px_per_deg, step):
    """逐行把连续的陆地点合并成一条虚线，点由 round linecap 生成。"""
    cell = (MAP_W / 360.0) * step          # 一格在地图上的宽度（单位）
    dot = cell * DOT_RATIO * 2             # 点直径
    dash = 0.01                            # 一个极小 dash，视觉上由圆头帽变成圆点
    gap = cell - dash

    rows, runs, dots = [], 0, 0
    lat = LAT_BOTTOM + step / 2.0
    while lat < LAT_TOP:
        y = project(0, lat)[1]
        span_start, span_end = None, None
        lon = -180.0 + step / 2.0
        while lon < 180.0:
            land = is_land(mask, px_per_deg, lon, lat)
            if land:
                x = project(lon, lat)[0]
                if span_start is None:
                    span_start = x
                span_end = x
                dots += 1
            elif span_start is not None:
                rows.append((y, span_start, span_end))
                span_start = span_end = None
            lon += step
        if span_start is not None:
            rows.append((y, span_start, span_end))
        lat += step

    d = "".join(
        "M%.2f %.2f h%.2f" % (x0, y, (x1 - x0) + dash)
        for y, x0, x1 in rows
    )
    runs = len(rows)

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-label="Dotted world map">'
        '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" '
        'stroke-linecap="round" stroke-dasharray="%.2f %.4f"/>'
        "</svg>"
    ) % (MAP_W, MAP_H, MAP_W, MAP_H, d.strip(), COLOR, dot, dash, gap)
    return svg, runs, dots, dot, cell


def main():
    step = STEP
    keep = "--keep-temp" in sys.argv
    if "--step" in sys.argv:
        step = float(sys.argv[sys.argv.index("--step") + 1])
    if "--ratio" in sys.argv:
        globals()["DOT_RATIO"] = float(sys.argv[sys.argv.index("--ratio") + 1])

    if "--input" in sys.argv:
        src = Path(sys.argv[sys.argv.index("--input") + 1])
        print("读取本地: %s" % src)
        data = json.loads(src.read_text(encoding="utf-8"))
    else:
        tmpdir = Path(tempfile.mkdtemp(prefix="worlddots_"))
        data = fetch_geojson(tmpdir, keep)

    rings = rings_from(data)
    print("多边形: %d 个" % len(rings))

    mask, px_per_deg = build_mask(rings)
    svg, runs, dots, dot, cell = build_svg(mask, px_per_deg, step)
    print("采样网格: %.2f°  点: %d  线段: %d  点直径: %.2f" % (step, dots, runs, dot))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print("写出: %s  %.1f KB" % (OUT.relative_to(ROOT), OUT.stat().st_size / 1024.0))


if __name__ == "__main__":
    main()
