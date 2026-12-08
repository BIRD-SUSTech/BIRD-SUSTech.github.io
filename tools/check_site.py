#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
全站自检：一次性发现常见的低级问题，替代人工逐页检查。

检查项：
  1. 内部链接：href="xxx.html" 指向的文件是否存在
  2. 图片：img src 指向的文件是否存在（跳过 http(s) 外链）
  3. 双语成对：每个页面 data-lang="en" 与 data-lang="zh" 数量是否相等
  4. 标签配对：<a> 与 </a>、<div> 与 </div> 数量是否平衡（粗略启发式）
  5. 生成区块锚点：members 页与 people.html 的卡片区、publications 列表锚点是否成对
  6. 论文筛选覆盖：每篇论文声明的研究方向 / 关键词是否都在三个下拉里；关键词里出现的
     方向级标签（如 humanoid-robotics）是否也写进了 research —— 漏写会导致该方向筛不到这篇

用法：
    python tools/check_site.py          # 输出问题清单
    python tools/check_site.py --all    # 连正常信息一起输出
"""
import re
import sys
from pathlib import Path

import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "tools", "data", "inbox", "member materials"}

HREF = re.compile(r'href="([^"#?]+?\.html)(?:[#?][^"]*)?"')
SRC = re.compile(r'src="([^"]+)"')

# 与 publications.html 中脚本保持一致：选中上级方向时，前端的筛选会把子方向一起并进来
PARENT_CHILDREN = {
    "humanoid-robotics": {"artificial-joints", "artificial-muscles", "joint-muscle-control"},
    "suction-adhesion": {"sliding-suction", "suction-grasping", "soft-robotics"},
}


def check_publication_filters():
    """论文与三个筛选下拉的一致性：确保每篇论文都能被它声称的方向/关键词筛出来。"""
    import json

    path = ROOT / "data" / "publications.json"
    if not path.exists():
        return [], []
    data = json.loads(path.read_text(encoding="utf-8"))
    research = [o["slug"] for o in data.get("research_options", [])]
    keywords = [o["slug"] for o in data.get("keyword_options", [])]
    errors, warnings = [], []
    used_r, used_k = set(), set()
    for n, it in enumerate(data.get("items", []), start=1):
        name = it.get("id") or f"第{n}篇"
        r = it.get("research")
        r = r.split() if isinstance(r, str) else list(r or [])
        kws = it.get("keywords", [])
        used_r.update(r)
        used_k.update(kws)
        for s in r:
            if s not in research:
                errors.append(f"{name}: 研究方向「{s}」不在筛选下拉里 → 任何研究方向筛选下都看不到这篇")
        for s in kws:
            if s not in keywords:
                errors.append(f"{name}: 关键词「{s}」不在筛选下拉里")
        # 方向级关键词必须同时体现在 research 上，否则按该方向筛会漏掉这篇
        for s in kws:
            if s in research and s not in r:
                # 例外：上级方向（超仿生人形机器人 / 机器人真空吸附）在前端会合并子方向
                if s in PARENT_CHILDREN and set(r) & PARENT_CHILDREN[s]:
                    continue
                errors.append(f"{name}: 关键词含「{s}」但 research 未包含它 → 选「{s}」方向时这篇论文不显示")
    for label, opts, used in (("研究方向", research, used_r), ("关键词", keywords, used_k)):
        # 上级方向（如 humanoid-robotics / suction-adhesion）本身不直接挂论文，靠子方向合并，不算空选项
        dead = [s for s in opts if s not in used and s not in PARENT_CHILDREN]
        if dead:
            warnings.append(f"{label}下拉的 {'/'.join(dead)} 没有任何论文使用（选中后列表为空）")
    return errors, warnings


def pages():
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        yield p, rel


def strip_noise(html):
    """去掉注释与 script/style 内容，避免其中出现的标签影响统计。"""
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
    html = re.sub(r"<style\b.*?</style>", "", html, flags=re.S)
    return html


def check_page(path, rel):
    raw = path.read_text(encoding="utf-8")
    html = strip_noise(raw)
    problems = []

    # 1) 内部链接
    for target in set(HREF.findall(html)):
        if target.startswith(("http://", "https://", "mailto:", "//")):
            continue
        resolved = (path.parent / target).resolve()
        if not resolved.exists():
            problems.append(f"链接失效: {target}")

    # 2) 图片
    for src in set(SRC.findall(html)):
        if src.startswith(("http://", "https://", "data:", "//")):
            continue
        resolved = (path.parent / src).resolve()
        if not resolved.exists():
            problems.append(f"图片缺失: {src}")

    # 3) 双语成对
    en = html.count('data-lang="en"')
    zh = html.count('data-lang="zh"')
    if en != zh:
        problems.append(f"双语不配对: en={en} zh={zh}")

    # 4) 标签配对（粗略）
    open_a = len(re.findall(r"<a[\s>]", html))
    close_a = html.count("</a>")
    if open_a != close_a:
        problems.append(f"<a> 标签不配对: 开={open_a} 闭={close_a}")
    open_div = len(re.findall(r"<div[\s>]", html))
    close_div = html.count("</div>")
    if open_div != close_div:
        problems.append(f"<div> 标签不配对: 开={open_div} 闭={close_div}")

    # 5) 生成区块锚点（注释形式，用未剥离的原文统计）
    for start, end in (("MEMBER_GRID:START", "MEMBER_GRID:END"), ("PUBLICATIONS:START", "PUBLICATIONS:END")):
        if start in raw or end in raw:
            if raw.count(start) != raw.count(end):
                problems.append(f"生成锚点不配对: {start}/{end}")

    return problems


def main():
    show_all = "--all" in sys.argv
    total = 0
    bad = 0
    for path, rel in pages():
        total += 1
        problems = check_page(path, rel)
        if problems:
            bad += 1
            print(f"\n[{rel}]")
            for p in problems:
                print("   ✗", p)
        elif show_all:
            print(f"[{rel}] ✓")

    # 6) 论文筛选覆盖（数据源 vs 三个下拉，规则与 publications.html 的脚本一致）
    filter_errors, filter_warnings = check_publication_filters()
    if filter_errors:
        print("\n[data/publications.json 筛选]")
        for e in filter_errors:
            print("   ✗", e)
    if filter_warnings:
        print("\n[data/publications.json 筛选 · 提示]")
        for w in filter_warnings:
            print("   ·", w)

    print(f"\n检查 {total} 个页面，{bad} 个页面有问题" if bad else f"\n检查 {total} 个页面，全部通过 ✓")
    return 1 if (bad or filter_errors) else 0


if __name__ == "__main__":
    sys.exit(main())
