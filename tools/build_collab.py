#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
由 data/collaborators.json 生成首页「合作网络」地图区块。

锚点：index.html 中
    <!-- COLLAB:START （由 tools/build_collab.py 生成，勿手工编辑） -->
    <!-- COLLAB:END -->

用法：
    python tools/build_collab.py            # 生成并写入
    python tools/build_collab.py --check    # 只比较，不写文件

坐标规则（必须与 tools/make_world_dots.py 一致）：
    等距圆柱，经度 -180~180 → x 0~1000，纬度 78~-55 → y 0~369
    百分比： left = (lon+180)/360*100 ； top = (78-lat)/133*100

合并与微调（重要）：
    1) 只有 **同一个 region**（国家/地区）且落点距离 < MERGE_UNITS 的人才合并成一个点
       —— 香港和大陆因此永远不会被并掉；
    2) 不同 region 但落点实在太近（< MIN_GAP）时，只把非本部的一方在**屏幕上**挪开几个像素
       （--dx/--dy，恒定屏幕像素，不随缩放放大），保证两个点都点得到；
    3) 弧线短于 ARC_MIN 就不画（几像素的短线没意义，也避免与微调后的点对不齐）。

名字：
    非中文姓名标 "name_latin": true —— 中英文模式都显示他的英文名，不做音译。
"""
import html
import json
import math
import re
import sys
from pathlib import Path

import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "collaborators.json"
TARGET = ROOT / "index.html"

MAP_W, MAP_H = 1000, 369
LAT_TOP, LAT_BOTTOM = 78.0, -55.0

MERGE_UNITS = 12.0   # 同一 region 内，距离小于此值（≈4.3°）才合并
MIN_GAP = 11.0       # 不同 region 但过近时，屏幕上至少拉开这么多像素
ARC_MIN = 14.0       # 弧线短于此长度就不画（几像素的短线没意义，也避免与微调后的点对不齐）
IND = " " * 12       # 生成的顶层元素缩进（位于 .collab-map-wrap 内）


def write_lf(path, text):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def i18n(en, zh):
    return f'<span class="i18n"><span data-lang="en">{en}</span><span data-lang="zh">{zh}</span></span>'


def esc(s):
    return html.escape(str(s), quote=True)


def project(lat, lon):
    """经纬度 → 地图单位（0..1000, 0..369）。"""
    x = (lon + 180.0) / 360.0 * MAP_W
    y = (LAT_TOP - lat) / (LAT_TOP - LAT_BOTTOM) * MAP_H
    return x, y


def validate(people):
    errors = []
    seen = set()
    labs = 0
    for n, p in enumerate(people, start=1):
        pid = p.get("id") or f"第{n}人"
        if not p.get("id"):
            errors.append(f"{pid}: 缺 id")
        elif p["id"] in seen:
            errors.append(f"{pid}: id 重复")
        seen.add(p.get("id"))
        if p.get("lab"):
            labs += 1
        if not p.get("region"):
            errors.append(f"{pid}: 缺 region（国家/地区代码，如 CN / UK / HK）")
        need = ["name_en", "org_en", "org_zh", "city_en", "city_zh", "title_en", "title_zh"]
        if not p.get("name_latin"):
            need.append("name_zh")
        for key in need:
            if not p.get(key):
                errors.append(f"{pid}: 缺字段 {key}")
        lat, lon = p.get("lat"), p.get("lon")
        if not isinstance(lat, (int, float)) or not -90 <= lat <= 90:
            errors.append(f"{pid}: lat 非法（{lat}）")
        elif not LAT_BOTTOM <= lat <= LAT_TOP:
            errors.append(f"{pid}: lat {lat} 在裁切范围外（{LAT_BOTTOM}~{LAT_TOP}），点了也看不到")
        if not isinstance(lon, (int, float)) or not -180 <= lon <= 180:
            errors.append(f"{pid}: lon 非法（{lon}）")
        tags = p.get("tags") or []
        if p.get("lab") and tags:
            errors.append(f"{pid}: 本部点不需要 tags")
        for t in tags:
            if not t.get("en") or not t.get("zh"):
                errors.append(f"{pid}: 标签缺英文或中文（{t}）")
    if labs != 1:
        errors.append(f"必须且只能有 1 个 lab:true 的条目（现在 {labs} 个）")
    return errors


def cluster_points(points, thresh):
    """同一 region 且距离小于 thresh 的落点合并成一组（并查集，可连锁合并）。

    合并后的点：含本部时取本部坐标，否则取成员坐标的中点。
    """
    n = len(points)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in range(n):
        for j in range(i + 1, n):
            if points[i].get("region") != points[j].get("region"):
                continue          # 不同国家/地区永不合并
            if math.hypot(points[i]["x"] - points[j]["x"],
                          points[i]["y"] - points[j]["y"]) < thresh:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    clusters = []
    for idxs in groups.values():
        members = [points[i] for i in idxs]
        lab = next((m for m in members if m.get("lab")), None)
        if lab:
            x, y, cid = lab["x"], lab["y"], lab["id"]
        else:
            x = sum(m["x"] for m in members) / len(members)
            y = sum(m["y"] for m in members) / len(members)
            cid = members[0]["id"]
        clusters.append({"id": cid, "members": members, "x": x, "y": y,
                         "lab": bool(lab), "order": min(idxs), "ox": 0.0, "oy": 0.0})
    clusters.sort(key=lambda c: c["order"])
    return clusters


def separate(clusters, min_gap):
    """不同 region 但落点过近时，把非本部的一方挪开几个像素（1 单位 = 1 像素 @1x）。"""
    for _ in range(3):
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                a, b = clusters[i], clusters[j]
                if cluster_region(a) == cluster_region(b):
                    continue          # 同 region 且没合并，说明距离已够，不需要挪
                dx = (a["x"] + a["ox"]) - (b["x"] + b["ox"])
                dy = (a["y"] + a["oy"]) - (b["y"] + b["oy"])
                dist = math.hypot(dx, dy)
                if dist >= min_gap:
                    continue
                if dist < 0.001:
                    dx, dy, dist = 1.0, 1.0, math.sqrt(2.0)
                ux, uy = dx / dist, dy / dist
                need = min_gap - dist
                for c, sign in ((a, 1.0), (b, -1.0)):
                    if c["lab"]:
                        continue      # 本部位置不动
                    c["ox"] += ux * need * sign
                    c["oy"] += uy * need * sign


def cluster_region(cl):
    return cl["members"][0].get("region", "")


def arc_path(x1, y1, x2, y2):
    """从本部到合作者的二次贝塞尔弧（控制点沿法线抬起）。"""
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    bend = 0.16 * length
    if ny > 0:      # 让弧往上拱，别压到大陆上
        nx, ny = -nx, -ny
    cx, cy = mx + nx * bend, my + ny * bend
    return "M%.1f,%.1f Q%.1f,%.1f %.1f,%.1f" % (x1, y1, cx, cy, x2, y2)


def name_html(p):
    """外国合作者：中英文模式都用英文名（不音译）。"""
    if p.get("name_latin"):
        return f'<strong>{esc(p["name_en"])}</strong>'
    return f'<strong>{i18n(esc(p["name_en"]), esc(p["name_zh"]))}</strong>'


def person_html(p, ind):
    """一位合作者的信息块（合并点里会有多块，用 .cc-person 包起来）。"""
    tags = p.get("tags") or []
    out = [
        f'{ind}<div class="cc-person">',
        f'{ind}    <div class="cc-name">',
        f'{ind}        {name_html(p)}',
        f'{ind}        <em>{i18n(esc(p["title_en"]), esc(p["title_zh"]))}</em>',
        f'{ind}    </div>',
        f'{ind}    <div class="cc-org">{i18n(esc(p["org_en"]), esc(p["org_zh"]))}</div>',
    ]
    if tags:
        out.append(f'{ind}    <div class="cc-tags">')
        for t in tags:
            out.append(f'{ind}        <span>{i18n(esc(t["en"]), esc(t["zh"]))}</span>')
        out.append(f'{ind}    </div>')
    out.append(f'{ind}</div>')
    return "\n".join(out)


def aria_label(cl):
    en = " | ".join(f'{m["name_en"]}, {m["org_en"]}, {m["city_en"]}' for m in cl["members"])
    zh = "；".join(f'{m.get("name_zh") or m["name_en"]}，{m["org_zh"]}' for m in cl["members"])
    return esc(f'{en} / {zh}')


def build(clusters):
    lab = next(c for c in clusters if c["lab"])
    others = [c for c in clusters if not c["lab"]]

    lines = ['<!-- COLLAB:START （由 tools/build_collab.py 生成，勿手工编辑） -->']
    lines.append(f'{IND}<div class="collab-map" id="collabMap">')
    lines.append(f'{IND}    <div class="collab-viewport" id="collabViewport">')
    # 底图与弧线层是「改尺寸」而不是 CSS 缩放：缩放会让浏览器按 1 倍栅格化后拉伸，矢量图也会糊。
    lines.append(f'{IND}        <div class="collab-land" aria-hidden="true"></div>')

    # 弧线（太短的不画）
    arcs = []
    for cl in others:
        tx, ty = cl["x"] + cl["ox"], cl["y"] + cl["oy"]
        if math.hypot(tx - lab["x"], ty - lab["y"]) < ARC_MIN:
            continue
        arcs.append((cl, arc_path(lab["x"], lab["y"], tx, ty)))

    lines.append(f'{IND}        <svg class="collab-arcs" viewBox="0 0 {MAP_W} {MAP_H}" preserveAspectRatio="none" aria-hidden="true" focusable="false">')
    for cl, d in arcs:
        lines.append(f'{IND}            <path class="collab-arc" data-i="{esc(cl["id"])}" pathLength="1" d="{d}" />')
    lines.append(f'{IND}        </svg>')

    # 点：一个点 = 一个地理落点；百分之几只是初始值，JS 会换算成像素
    for cl in clusters:
        popup = [m for m in cl["members"] if not m.get("lab")]
        style = "left:%.2f%%;top:%.2f%%" % (cl["x"] / MAP_W * 100, cl["y"] / MAP_H * 100)
        if abs(cl["ox"]) > 0.05 or abs(cl["oy"]) > 0.05:
            style += ";--dx:%.1fpx;--dy:%.1fpx" % (cl["ox"], cl["oy"])

        if cl["lab"]:
            # 本部只做一个标记：不是按钮、不弹窗、不响应鼠标；用黄色五角星与橙色圆点区分
            lines.append(f'{IND}        <div class="collab-dot is-lab is-static" data-i="{esc(cl["id"])}" style="{style}" role="img" aria-label="{aria_label(cl)}">')
            lines.append(f'{IND}            <span class="collab-dotlabel">BIRD Lab</span>')
            lines.append(f'{IND}        </div>')
            continue

        lines.append(f'{IND}        <button class="collab-dot" type="button" data-i="{esc(cl["id"])}" style="{style}" aria-label="{aria_label(cl)}">')
        if len(popup) > 1:
            lines.append(f'{IND}            <span class="collab-count" aria-hidden="true">{len(popup)}</span>')
        lines.append(f'{IND}        </button>')

    lines.append(f'{IND}    </div>')

    # 悬浮卡片容器 + 缩放控件 + 提示
    lines.append(f'{IND}    <div class="collab-tip" id="collabTip" role="tooltip" aria-hidden="true"></div>')
    lines.append(f'{IND}    <div class="collab-tools">')
    lines.append(f'{IND}        <button class="collab-zoom" type="button" data-zoom="in" aria-label="Zoom in / 放大">+</button>')
    lines.append(f'{IND}        <button class="collab-zoom" type="button" data-zoom="out" aria-label="Zoom out / 缩小">−</button>')
    lines.append(f'{IND}        <button class="collab-zoom" type="button" data-zoom="reset" aria-label="Reset view / 复位">⟲</button>')
    lines.append(f'{IND}    </div>')
    lines.append(f'{IND}    <div class="collab-hint">{i18n("Drag to pan · Scroll to zoom", "拖拽平移 · 滚轮缩放")}</div>')

    # 卡片数据源（隐藏，按点位 id 索引）；本部不弹卡
    lines.append(f'{IND}    <div class="collab-data" hidden>')
    for cl in clusters:
        popup = [m for m in cl["members"] if not m.get("lab")]
        if not popup:
            continue
        lines.append(f'{IND}        <div class="collab-card" data-i="{esc(cl["id"])}">')
        for m in popup:
            lines.append(person_html(m, IND + "            "))
        lines.append(f'{IND}        </div>')
    lines.append(f'{IND}    </div>')
    lines.append(f'{IND}</div>')

    # 移动端常驻列表：按人平铺（手机上本来就不该靠 hover）
    lines.append(f'{IND}<ul class="collab-list">')
    for cl in clusters:
        for m in cl["members"]:
            if m.get("lab"):
                continue
            lines.append(f'{IND}    <li class="collab-list-item">')
            lines.append(person_html(m, IND + "        "))
            lines.append(f'{IND}    </li>')
    lines.append(f'{IND}</ul>')
    lines.append(f'{IND}<!-- COLLAB:END -->')
    return "\n".join(lines)


def main():
    check = "--check" in sys.argv
    people = json.loads(DATA.read_text(encoding="utf-8"))["people"]

    errors = validate(people)
    if errors:
        print("数据有问题：")
        for e in errors:
            print("  ✗", e)
        return 1

    points = []
    for p in people:
        x, y = project(p["lat"], p["lon"])
        points.append(dict(p, x=x, y=y))

    clusters = cluster_points(points, MERGE_UNITS)
    separate(clusters, MIN_GAP)
    block = build(clusters)

    text = TARGET.read_text(encoding="utf-8")
    pattern = re.compile(r"([ \t]*)<!-- COLLAB:START.*?<!-- COLLAB:END -->", re.S)
    if not pattern.search(text):
        print("找不到 index.html 里的 COLLAB:START/END 锚点")
        return 1
    new_text = pattern.sub(lambda m: block, text, count=1)

    merged = [c for c in clusters if len(c["members"]) > 1]
    if new_text == text:
        print("  index.html   未变")
        return 0
    if check:
        print("  index.html   将会更新")
        return 0
    write_lf(TARGET, new_text)
    moved = [c for c in clusters if abs(c["ox"]) > 0.05 or abs(c["oy"]) > 0.05]
    print(f"  index.html   已更新（{len(points)} 人 → {len(clusters)} 个点，"
          f"{len(merged)} 处合并，{len(moved)} 处微调）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
