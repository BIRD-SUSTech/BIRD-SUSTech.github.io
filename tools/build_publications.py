#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
由 data/publications.json 生成 publications.html 中的：
  1) 论文列表区块（锚点 <!-- PUBLICATIONS:START --> ... <!-- PUBLICATIONS:END -->）
  2) 三个筛选下拉的选项（yearFilter / researchFilter / keywordFilter）

用法：
    python tools/build_publications.py            # 生成并写入
    python tools/build_publications.py --check    # 只比较，不写文件

页面其余部分（标题区、页脚、脚本）仍按现状手工维护。
"""
import json
import re
import sys
from pathlib import Path

import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "publications.json"
PAGE = ROOT / "publications.html"

LABELS = {
    "year": ("All Years", "全部年份"),
    "research": ("All Research", "全部研究方向"),
    "keyword": ("All Keywords", "全部关键词"),
}

# 上级方向（选中时前端会合并子方向，本身不直接挂论文）
PARENT_KEYS = {"humanoid-robotics", "suction-adhesion"}

# main() 里按数据源填充：用于区分「关键词标签」与「研究方向标签」
RESEARCH_SLUGS = set()
KEYWORD_SLUGS = set()


def write_lf(path, text):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def i18n(en, zh):
    return f'<span class="i18n"><span data-lang="en">{en}</span><span data-lang="zh">{zh}</span></span>'


def norm_research(it):
    """research 允许单个 slug 或 slug 列表；统一成空格分隔的字符串（页面筛选按空格切分）。"""
    r = it.get("research")
    if isinstance(r, list):
        r = " ".join(r)
    return (r or "").strip()


def validate(data):
    """筛选相关字段的硬性校验：任何一项不合格都直接报错，避免论文在页面上被“筛不出来”。"""
    problems = []
    warnings = []
    research_slugs = [o["slug"] for o in data["research_options"]]
    keyword_slugs = [o["slug"] for o in data["keyword_options"]]
    seen_ids = set()
    for n, it in enumerate(data["items"], start=1):
        label = it.get("id") or f"第{n}篇（{it.get('title_en', '')[:40]}）"
        if not it.get("id"):
            warnings.append(f"{label}: 没有 id（不影响列表，但新闻/外链无法用 #锚点 直达）")
        elif it["id"] in seen_ids:
            problems.append(f"{label}: id 重复")
        else:
            seen_ids.add(it["id"])
        rlist = it["research"].split()
        if not rlist:
            problems.append(f"{label}: research 为空")
        for s in rlist:
            if s not in research_slugs:
                problems.append(f"{label}: 研究方向「{s}」不在 research_options 里，筛选下拉永远选不到它")
        for s in it.get("keywords", []):
            if s not in keyword_slugs:
                problems.append(f"{label}: 关键词「{s}」不在 keyword_options 里")
        tag_slugs = [t.get("slug") for t in it.get("tags", [])]
        dir_slugs = [s for s in tag_slugs if s in research_slugs and s not in keyword_slugs]
        kw_tag_slugs = [s for s in tag_slugs if s in keyword_slugs]
        unknown = [s for s in tag_slugs if s not in keyword_slugs and s not in research_slugs]
        if unknown:
            problems.append(f"{label}: 标签「{'/'.join(unknown)}」既不是关键词也不是研究方向")
        if kw_tag_slugs != it.get("keywords", []):
            problems.append(
                f"{label}: 关键词标签与 keywords 不一致"
                f"（{'/'.join(kw_tag_slugs)} vs {'/'.join(it.get('keywords', []))}）"
            )
        for s in dir_slugs:
            if s not in rlist:
                problems.append(f"{label}: 标签里挂的研究方向「{s}」没有写进 research，点它会筛出别的东西")
    if problems:
        raise SystemExit("publications.json 数据有问题：\n  - " + "\n  - ".join(problems))

    for w in warnings:
        print(f"[提示] {w}")

    # 无人使用的筛选项：不报错，但提示（选中后列表为空，容易让读者误以为内容缺失）
    used_r = {s for it in data["items"] for s in it["research"].split()}
    used_k = {s for it in data["items"] for s in it.get("keywords", [])}
    for title, slugs, used in (
        ("研究方向", research_slugs, used_r),
        ("关键词", keyword_slugs, used_k),
    ):
        # 上级方向不直接挂论文（前端会合并子方向），不计入「空选项」
        dead = [s for s in slugs if s not in used and s not in PARENT_KEYS]
        if dead:
            print(f"[提示] {title}下拉里这些项没有任何论文使用：{', '.join(dead)}")


def build_items(items, empty_note):
    blocks = []
    for n, it in enumerate(items, start=1):
        attrs = f'class="publication-item reveal reveal-delay-{it["reveal_delay"] or n}"'
        if it.get("id"):
            attrs += f' id="{it["id"]}"'
        attrs += f' data-year="{it["year"]}" data-research="{it["research"]}"'
        attrs += f' data-keywords="{",".join(it["keywords"])}"'

        def tag_link(t):
            # 标签若本身就是研究方向名（且不是关键词），直接指向研究方向筛选
            if t["slug"] in RESEARCH_SLUGS and t["slug"] not in KEYWORD_SLUGS:
                return f'publications.html?research={t["slug"]}'
            return f'publications.html?keyword={t["slug"]}'

        tags = "\n".join(
            f'                    <a href="{tag_link(t)}">{i18n(t["en"], t["zh"])}</a>'
            for t in it["tags"]
        )
        blocks.append(f"""            <!-- ====== 论文 {n} ====== -->
            <div {attrs}>
                <div class="title">
                    <a href="{it['url']}" target="_blank" rel="noopener">
                        {i18n(it['title_en'], it['title_zh'])}
                    </a>
                </div>
                <div class="authors">{it['authors_html']}</div>
                <div class="venue">{it['venue']}</div>
                <div class="tags">
{tags}
                </div>
            </div>""")
    body = "\n\n".join(blocks)
    note_en = (empty_note or {}).get("en") or "No publications match the selected filters."
    note_zh = (empty_note or {}).get("zh") or "没有符合筛选条件的论文。"
    return (
        "            <!-- PUBLICATIONS:START （由 tools/build_publications.py 生成，勿手工编辑） -->\n"
        f"{body}\n"
        '            <p class="pub-empty" id="noResults" style="display:none;">\n'
        f"                {i18n(note_en, note_zh)}\n"
        "            </p>\n"
        "            <!-- PUBLICATIONS:END -->"
    )


def build_options(kind, options):
    en_all, zh_all = LABELS[kind]
    lines = [f'                <option value="all" data-en="{en_all}" data-zh="{zh_all}">{en_all}</option>']
    for o in options:
        if kind == "year":
            lines.append(f'                <option value="{o["slug"]}">{o["slug"]}</option>')
            continue
        lines.append(
            f'                <option value="{o["slug"]}" data-en="{o["en"]}" data-zh="{o["zh"]}">{o["en"]}</option>'
        )
    return "\n".join(lines)


def update_block(html, start_marker, end_marker, new_block, anchor_re=None):
    """用锚点替换区块；首次运行时用 anchor_re（第 2 组为旧内容）替换旧区块。"""
    pattern = re.compile(r"[ \t]*" + start_marker + r".*?" + end_marker)
    if pattern.search(html):
        return pattern.sub(lambda _: new_block, html, count=1), "替换"
    m = re.search(anchor_re, html, re.S)
    if not m:
        raise SystemExit("找不到插入位置")
    return html[:m.start(2)] + "\n" + new_block + html[m.end(2):], "替换旧列表"


def main():
    global RESEARCH_SLUGS, KEYWORD_SLUGS
    check = "--check" in sys.argv
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items = data["items"]
    RESEARCH_SLUGS = {o["slug"] for o in data["research_options"]}
    KEYWORD_SLUGS = {o["slug"] for o in data["keyword_options"]}
    for it in items:
        it["research"] = norm_research(it)
    validate(data)
    if "--from-git" in sys.argv:
        import subprocess
        out = subprocess.run(["git", "show", "HEAD:publications.html"], cwd=ROOT, capture_output=True)
        html = out.stdout.decode("utf-8") if out.returncode == 0 else PAGE.read_text(encoding="utf-8")
        print("[from-git] 以 git HEAD 版本为基础")
    else:
        html = PAGE.read_text(encoding="utf-8")
    original = html

    # 1) 论文列表
    html, action_items = update_block(
        html,
        "<!-- PUBLICATIONS:START",
        "<!-- PUBLICATIONS:END -->",
        build_items(items, data.get("empty_note", {})),
        r'(<section class="publications-section" id="publications">\s*<div class="container">)(.*?)(\s*</div>\s*</section>)',
    )

    # 2) 三个下拉
    years = sorted({i["year"] for i in items if i["year"]}, reverse=True)
    selects = [
        ("yearFilter", "year", [{"slug": y, "en": y, "zh": y} for y in years]),
        ("researchFilter", "research", data["research_options"]),
        ("keywordFilter", "keyword", data["keyword_options"]),
    ]
    actions = []
    for select_id, kind, options in selects:
        body = build_options(kind, options)
        new_select = f'<select id="{select_id}" class="year-select">\n{body}\n            </select>'
        pat = re.compile(r'<select id="%s".*?</select>' % select_id, re.S)
        if not pat.search(html):
            raise SystemExit(f"找不到 {select_id}")
        html = pat.sub(lambda _: new_select, html, count=1)
        actions.append(f"{select_id}: {len(options)} 项")

    changed = html != original
    print(f"论文列表：{action_items}；" + "；".join(actions))
    if not changed:
        print("publications.html 未变")
        return
    if check:
        print("publications.html 将会更新")
        return
    write_lf(PAGE, html)
    print("publications.html 已更新")


if __name__ == "__main__":
    main()
