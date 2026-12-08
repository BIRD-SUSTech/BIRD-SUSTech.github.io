# BIRD Lab 网站维护说明（助手必读）

> 本文件面向 AI 助手。开始任何任务前先读本文件，按此处的约定与工作流执行，不要重新探查项目结构。

## 1. 项目概况

- BIRD Lab（南方科技大学仿生智能机器人设计实验室）官网，**纯静态站点**：HTML + CSS + JS，无框架、无构建步骤、无 npm 依赖
- 托管：GitHub Pages，仓库 `BIRD-SUSTech/BIRD-SUSTech.github.io`
- 双语：默认英文，`.i18n` + `data-lang` 切换（`localStorage` 记忆）
- 页面：`index.html`、`people.html`、`research.html`、`publications.html`、`news.html`、`join.html` + `members/*.html`（成员个人页）
- 工作区：`D:\BIRD Lab - Tianqi Yue\working path\DeepSeek Harness\BIRD Lab Web`

## 2. 硬性约束（不可违反）

- **不修改** `.git/`、`CNAME`、`.nojekyll`
- **不执行 git 写操作**（add/commit/push/checkout/分支）：由用户本人在 Git Bash 完成；用户会自己提交（**唯一例外**：任务开始时的安全自动同步，见第 9 节，用户已授权）
- 用户是仓库协作者、**非 owner**：发布流程是「用户推送 `update-tianqi` 分支 → 通知管理员合并到 `main`」
- **换行统一 LF**（`.gitattributes` 已强制）；写文件时用 LF，不要写 CRLF
- **`.ps1` 脚本必须存为 UTF-8 with BOM**：Windows PowerShell 5.1 会按 GBK 解析无 BOM 的中文，导致脚本语法报错
- 所有面向访客的文案**必须中英成对**：
  `<span class="i18n"><span data-lang="en">…</span><span data-lang="zh">…</span></span>`
- 代码风格、缩进、结构一律**照抄现有文件**（成员页基准模板：`members/dong-ruilin.html`）
- **公共区块**（导航栏 / 页脚 / 二维码弹窗）只改 `tools/chrome.py`，再跑 `build_chrome.py` + `build_members.py`，不要逐页手改

## 3. 目录结构

| 路径 | 说明 |
|---|---|
| `data/members.json` | **成员唯一数据源**（见第 4 节） |
| `data/publications.json` | **论文唯一数据源**（见第 4 节） |
| `data/news.json` | **新闻唯一数据源**（news.html 列表 + 首页 Latest News） |
| `data/collaborators.json` | **合作网络唯一数据源**（首页 `#collaboration` 地图上的合作者） |
| `tools/build_members.py` | 由数据源生成成员页与成员卡片区（`--check` 预演不写入） |
| `tools/audit_members.py` | 核对数据源字段完整性（照片/双语/教育缺失） |
| `tools/build_publications.py` | 生成 `publications.html` 的论文列表与三个筛选下拉（`--check` 预演） |
| `tools/extract_publications.py` | 由 `publications.html` 反向提取论文数据（`--from-git` 从 HEAD 读） |
| `tools/check_site.py` | 全站自检：链接 / 图片 / 双语配对 / 标签配对 / 生成锚点 / 论文筛选覆盖 |
| `tools/chrome.py` | **导航栏 / 页脚 / 二维码弹窗的唯一模板**（全站共用） |
| `tools/build_chrome.py` | 把公共区块同步到 6 个主页面 |
| `tools/build_news.py`、`tools/extract_news.py` | 新闻列表与首页卡片的生成 / 反向提取 |
| `tools/build_collab.py` | 由 `data/collaborators.json` 生成首页「合作网络」地图区块（`--check` 预演） |
| `tools/make_world_dots.py` | 生成合作地图**矢量**底图 `images/map/world-dots.svg`（**只在换底图时手动跑**，需联网或 `--input` 本地 geojson） |
| `tools/inbox_ingest.py` | 解析 `inbox/` 里的成员 Word、归档并生成数据草稿（`--dry-run` 预演） |
| `tools/publish.ps1` | **由用户本人运行**的一键发布脚本（规范化换行 + 提交 + 推送 + 管理员话术） |
| `tools/sync.ps1` | 同步 main（PowerShell 版，转调 `sync.sh`）；`sync.sh --auto` 为助手在任务开始时调用的安全自动模式 |
| `tools/normalize_eol.py` | 把文本文件换行统一为 LF（`--check` 只列出） |
| `tools/extract_members_from_html.py` | 由现有 HTML 反向提取数据（一次性迁移用） |
| `members/<slug>.html` | 成员个人页（**由生成器产出，不要手工改**） |
| `people.html` | 成员列表页；其中 `member-grid` 区块**由生成器产出，不要手工改** |
| `images/people/<slug>.jpeg` | 成员头像 |
| `images/logos/`、`images/news/`、`images/papers/`、`images/join/`、`images/social/` | 其他素材 |
| `member materials/BIRD Lab个人简介-<中文名>.docx` | 成员提交的原始简介（归档位置） |
| `inbox/` | **材料暂存区**：用户把杂乱材料丢这里 |
| `HOWTO.md` | 面向用户的维护手册（默认规则 / 指令模板 / 成本说明）；用户说「按 HOWTO.md 操作」时先读它 |

## 4. 核心工作流：单一数据源 + 生成器

```
用户收集的杂乱材料（inbox/ 或 member materials/）
   ↓  助手：解析（python-docx）、补全中英双语、提取照片、归档
data/members.json
   ↓  python tools/build_members.py
members/*.html  +  people.html 的成员卡片区
```

**规则**
- 成员信息（简介、研究方向、年级、邮箱、教育经历、论文、照片、排序）**只改 `data/members.json`**
- 改完必须运行生成器：`python tools/build_members.py`
- **不要手工编辑** `members/*.html` 和 `people.html` 的 `member-grid` 区块（会被下次生成覆盖）
- 生成器锚点：`people.html` 中的 `<div class="member-grid">…</div>` 区块（整个区块由生成器替换，勿手工编辑）
- `publications.html` 的**论文列表与筛选下拉**由 `data/publications.json` 生成（锚点 `<!-- PUBLICATIONS:START --> … <!-- PUBLICATIONS:END -->`），页面其余部分手工维护
- `news.html` 的新闻列表与 `index.html` 首页 Latest News 由 `data/news.json` 生成（改新闻只改数据源）
- `index.html` 的「合作网络」地图区块由 `data/collaborators.json` 生成（锚点 `<!-- COLLAB:START --> … <!-- COLLAB:END -->`），
  区块内的卡片/圆点/弧线/移动端列表**全部由生成器产出，勿手工编辑**；区块外壳（标题、CSS、JS）手工维护
- 导航栏 / 页脚 / 二维码弹窗由 `tools/chrome.py` 统一提供（改一处 → 全站同步）
- 其余部分（index 的 About/论文轮播、research、join）目前仍是手工维护

## 5. 常见任务

### A. 新增成员
1. 定位材料（`inbox/` 或用户指定）；用 python-docx 读文本，`word/media/` 里取照片
2. 照片存 `images/people/<slug>.jpeg`；Word 归档为 `member materials/BIRD Lab个人简介-<中文名>.docx`
3. 在 `data/members.json` 增加一条记录（字段见第 6 节，中英双语都要填）
4. 运行 `python tools/build_members.py`
5. 汇报改动清单，请用户刷新 `people.html` 验证

### B. 更新成员信息（简介 / 研究方向 / 年级 / 邮箱 / 论文）
同 A 的 3–5 步，只改数据源里对应字段。

注意两种常见情况：
- **材料没写专业/院系**：改用材料里能确定的信息（如「所属院校」），或把 `meta_label_en/zh` 与 `meta_value_en/zh` 都留空 → 该行不显示
- **材料只给了 Google Scholar（或其他主页）链接**：写入 `scholar_url`，论文区会显示一行「Google Scholar: 链接」

### C. 新增/更新论文（publications.html + 相关成员页）

**输入**：用户通常只给一个论文网址（DOI、期刊页或 Google Scholar 主页）。

1. **识别论文信息**
   - 网址或文本里含 DOI（形如 `10.xxxx/xxxxx`）时，抓 CrossRef 元数据：
     `web_fetch https://api.crossref.org/works/<DOI>`，读取 `title[0]`、`author[]` 的 given/family、
     `container-title`、`published`/`issued` 的年份、`volume`/`issue`/`article-number`、`DOI`
   - 非 DOI 网址：用 `web_fetch` 抓页面提取；仍缺字段 → **一次性集中问用户**
     （标题中英 / 作者 / 期刊 / 年份 / DOI），不要猜
   - **链接必须实测可打开**：写入前访问一次 `https://doi.org/<DOI>`；若 404（DOI 未激活，
     新刊常见，CrossRef 也可能查不到）→ 改用出版社文章页网址，并在汇报里说明
2. **鉴别实验室成员（关键，不要擅自加链接）**
   - 用 `data/members.json` 的 `name_en`（全名，忽略大小写）与 `name_zh` 逐位比对作者；
     兼容 "First Last"、"Last, First"、姓+名首字母缩写等写法
   - 匹配到 → 该作者名加链接 `members/<slug>.html`；**未匹配 → 保持纯文本**
   - 有重名 / 缩写歧义 → 集中问用户一次
3. **写入 `data/publications.json`**
   - 在 `items` 中新增一条：`id`（唯一，如 `paper-<首作者姓>-<year>`）、`year`、
     `research`（取 `research_options` 里的 slug）、`keywords`（取 `keyword_options` 里的 slug）、
     `title_en`（元数据原文）、`title_zh`（助手翻译）、`url`（DOI 链接）、
     `authors_html`（按原顺序拼接，成员姓名加 `<a href="members/<slug>.html">`）、
     `venue`（期刊 + 卷期页码）、`reveal_delay`、`tags`（keyword → 标签，取自 `keyword_options`）
   - **年份取「在线发表日期」（published / online first）所在年份**，不采用卷期标注年份；`venue` 末尾年份须与 `year` 一致
     （例：SMD 卷期写作 2027;3:202653、online 发表 2026-11-09 → `year: "2026"`，venue `… 3, 202653, 2026.`）
   - 出现新关键词：同时补进 `keyword_options`（筛选下拉与标签共用）
   - `research` **可多值**：空格分隔的多个 slug 或 JSON 数组（生成器统一转成空格串），
     如 `"humanoid-robotics artificial-joints"`；关键词里出现方向级 slug（如 `humanoid-robotics`）时**必须**同时写进
     `research`，否则该方向筛选会漏掉这篇（`check_site.py` 会报错）。「超仿生人形机器人」筛选在前端自动合并
     `artificial-joints` / `artificial-muscles` / `joint-muscle-control` 三个子方向
   - **研究方向词表**（顺序与命名已定稿，改之前先问用户）：`humanoid-robotics` 超仿生人形机器人（上级）·
     `artificial-joints` 仿生关节 · `artificial-muscles` 人工肌肉 · `joint-muscle-control` 关节肌肉复合体的控制 ·
     `suction-adhesion` 机器人真空吸附（上级）· `sliding-suction` 滑动真空吸附 · `suction-grasping` 真空吸附抓取 ·
     `soft-robotics` 软体机器人 · `general` 其他
   - **两个上级方向**（前端会合并各自子方向，本身不直接挂论文，`check_site.py` / `build_publications.py` 的空选项提示已排除）：
     超仿生人形机器人 → 仿生关节 / 人工肌肉 / 关节肌肉复合体的控制；机器人真空吸附 → 滑动真空吸附 / 真空吸附抓取 / 软体机器人。
     改动合并关系要同时改三处：`publications.html` 的 `researchParents`、`check_site.py` 的 `PARENT_CHILDREN`、
     `build_publications.py` 的 `PARENT_KEYS`
   - **标签可以是关键词，也可以是研究方向**：`tags` 里放研究方向 slug 时，生成器自动链到 `?research=`，
     该 slug 不写进 `keywords`（研究方向名不再重复做成关键词）；此时必须保证它出现在该篇的 `research` 里
   - **关键词优先用研究方向的词**：能落到某个方向的说法就用方向名，不要另造近义词（这条已写进 HOWTO 2.7）
4. **同步成员个人页**
   - 对每位匹配到的成员，在 `data/members.json` 的 `publications` 数组追加：
     `{"title_en": …, "title_zh": …, "authors_html": …, "venue": …, "badge_en": "", "badge_zh": ""}`
   - `authors_html` 必填：**与 publications.html 同一份作者串**（按原文顺序，成员姓名加链接），
     但去掉 `*` / `†` 等脚注标记（成员页无脚注图例）。历史条目缺该字段时顺手补上
   - **PI（`group: "pi"`，岳天奇）不写 `publications`，其页面不显示论文区**：数据保持空数组，
     `build_members.py` 已硬性跳过 PI 的 Publications 区块；实验室论文统一在 `publications.html` 展示
5. **生成与自检**
   - `python tools/build_publications.py` → `python tools/build_members.py` → `python tools/check_site.py`
6. **汇报**：改了哪些文件、哪几位成员的页面新增了这篇论文、请用户刷新验证

> 说明：`publications.html` 里旧论文的成员链接写成 `people.html#tianqi-yue`（历史写法）；
> **新论文统一用 `members/<slug>.html`**，旧条目可择机统一，不必在本次改动。

### D. 更新新闻（news.html + 首页 Latest News）
1. 在 `data/news.json` 的 `items` 中增改条目：`in_news` 控制是否出现在新闻页，`on_home` 控制是否出现在首页；首页可用 `home_title_*` / `home_body_*` / `home_link` 覆盖文案
2. 配图放 `images/news/`，在条目 `image` 写明路径
3. 运行 `python tools/build_news.py`，再跑 `python tools/check_site.py`
4. **论文发表类新闻的写法（硬性）**
   - 正文只写**第一作者**（有共同第一作者则一并写），姓名加链接 `<a href="members/<slug>.html">`；不要罗列全部作者
   - 中文动词用「**主导**」，**不要用「主笔」**
   - 中文姓名一律取自 `data/members.json` 的 `name_zh`，**禁止自行音译**（例：莫菲 / 有擎翰 / 董瑞麟）
   - 链接改动后必须重跑 `build_news.py` + `check_site.py`（自检会验链接有效性）

### E. 改导航栏 / 页脚（全站）
1. 编辑 `tools/chrome.py`（导航项、页脚链接、页脚文案）
2. 运行 `python tools/build_chrome.py`（6 个主页面）与 `python tools/build_members.py`（18 个成员页）

### F. 接收成员材料（inbox）
1. 运行 `python tools/inbox_ingest.py`：解析 inbox 里的 Word、提取照片、归档、生成 `data/_pending_members.json`
2. 补全草稿（slug / 英文名 / 中英翻译 / 角色与分组）并合并进 `data/members.json`
3. 运行 `python tools/build_members.py` 与 `python tools/check_site.py`

### G. 其他页面改动（research、join 等手工页面）
直接编辑对应文件；全站性改动注意逐页同步（或用脚本批量处理）。

### H. 更新合作网络地图（首页 `#collaboration`）
1. 只改 `data/collaborators.json`：`people` 数组里每人一条（`id` / `name_*` / `title_*` / `org_*` / `city_*` /
   `lat` / `lon` / `tags`），留 `"lab": true` 的那条是本部点（必须有且只有一条）。
   卡片上只显示 **姓名 / 职称 / 单位 / 方向标签**；`city_*` 只进无障碍标签，弹窗里不显示城市，也没有备注行
2. 坐标填**真实经纬度**，不要填像素；落点由等距圆柱投影算出。裁切范围是纬度 78°~-55°，超出会报错
3. **合并只看 region**：只有 `region` 相同（如都在 `UK`）且落点距离 < 12 个单位（≈4.3°）才合并成一个点；
   **不同 region 永不合并**（香港 `HK` 与大陆 `CN` 在这个比例尺下重合，也必须是两个点）
4. 不同 region 但落点确实重合时，只把非本部的一方在**屏幕上**挪几个像素（`--dx/--dy`，恒定像素、不随缩放放大），
   经纬度不动——属于「挪到相邻像素」的容差，不是改地理
5. **本部只做一个标记**：生成的是 `<div class="collab-dot is-lab is-static">`（**深色小方块 + 📍 标签**，与合作者的橙色圆点区分开，
   没有任何脉冲或悬停反馈），不弹窗、不响应鼠标、不进 Tab 顺序
6. **名字**：中文姓名填 `name_zh`；非中文姓名加 `"name_latin": true` 且**不填 `name_zh`**，
   中英文模式都显示英文名，不要音译
7. `tags` 是对外展示的合作方向（中英成对，如 `{"en": "Soft Robotics", "zh": "软体机器人"}`）
8. 运行 `python tools/build_collab.py`（`--check` 只预演），再跑 `python tools/check_site.py`
9. 底图 `images/map/world-dots.svg`（矢量，虚线压缩）平时不用动；要换风格/密度才跑 `tools/make_world_dots.py`
   （`--step` 控制网格度数、`--ratio` 控制点的相对大小；需联网下载 Natural Earth 数据，
   网络不稳时先 `--input <本地 geojson>`）

> 交互说明：地图支持拖拽平移、滚轮缩放（`index.html` 里 `WHEEL_ALWAYS` 控制是否需按 Ctrl/⌘）、
> 悬停出卡片并绘出「深圳 → 该点」的弧线；≤767px 时卡片改成地图下方的常驻列表。
>
> **缩放实现（别改回 transform）**：底图与弧线层是「改 width/height/left/top」来缩放，圆点按比例换算成像素定位；
> 不要用 CSS `transform: scale()`——那会让浏览器先把图层按 1 倍栅格化再拉伸，连矢量底图也会变糊。

## 6. `data/members.json` 字段

```jsonc
{
  "members": [
    {
      "slug": "peiran-song",              // 文件名与链接用；拼音小写连字符
      "name_en": "Peiran Song",           // 名前姓后
      "name_zh": "宋沛燃",
      "role_en": "Undergraduate Student", // 角色（见下方角色用语表）
      "role_zh": "本科生",
      "group": "undergraduate",           // 排序分组，见第 7 节
      "photo": "peiran-song.jpeg",        // images/people/ 下文件名
      "email": "3338218287@qq.com",       // 可空字符串
      "meta_label_en": "Major:",          // 第二行信息标签：无专业时可写「Home Institution: / 所属院校：」；
      "meta_label_zh": "专业：",          //   整行信息都没有时留空字符串（生成器会省略该行，不会留空行）
      "meta_value_en": "Robotics Engineering, SUSTech",
      "meta_value_zh": "南方科技大学，机器人工程",
      "bio_en": "…",                       // 个人简介（纯文本）
      "bio_zh": "…",
      "research_en": "Artificial muscles; bioinspired robotics.",
      "research_zh": "人工肌肉；仿生机器人。",
      "education": [                       // 教育经历列表
        { "en": "2023 – 2027 · …", "zh": "2023~2027 · …" }
      ],
      "publications": [                    // 可空数组；PI 页面不显示论文区（保持空数组）
        { "title_en": "…", "title_zh": "…", "authors_html": "…", "venue": "…", "badge_en": "…", "badge_zh": "…" }
      ],
      "scholar_url": "https://scholar.google.com/citations?user=…"  // 可选；无论文或想给主页时，论文区会显示「Google Scholar: 链接」
    }
  ]
}
```

## 7. 命名与分组规范

- **slug**：`名-姓` 拼音，小写，连字符（如 `peiran-song`、`tianqi-yue`）
- **照片**：`images/people/<slug>.jpeg`，长边建议 ≥400px、文件 ≤300KB
- **分组成员顺序**（生成器按此排序，用户已确认，勿擅自调整）：
  `pi`（PI 不参与成员网格：people.html 单独区块 + 单独页面）→ `postdoc` → `phd` → `master` →
  `visiting` → `undergraduate` → `admin`（行政排最后）
- **组内顺序** = `data/members.json` 数组中的先后（新增成员插到数组对应位置即可控制其显示位置）
- `visiting` 组同时容纳**访问学者**（Visiting Scholar）与**访问学生**（Visiting Student），二者按数组顺序排列
- **角色用语**（沿用现有页面）：
  Postdoctoral Fellow / 博士后；PhD Student / 博士研究生；Master Student / 硕士研究生；
  Visiting Student / 访问学生；Visiting Scholar / 访问学者（访问类都归 `visiting` 组）；
  Undergraduate Student / 本科生；Lab Administrator / 行政人员

## 8. 运行环境与命令

- Python（含 python-docx、Pillow、lxml）：
  `C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`
- 生成成员页与卡片：`tools/build_members.py`（加 `--check` 只预演）
- 从 git 版本重建数据源：`tools/extract_members_from_html.py --from-git`
- 生成论文列表与筛选：`tools/build_publications.py`（加 `--check` 只预演）
- 核对数据完整性：`tools/audit_members.py`
- 全站自检：`tools/check_site.py`
- 同步公共区块：`tools/build_chrome.py`
- 生成新闻：`tools/build_news.py`
- 生成合作网络地图：`tools/build_collab.py`（加 `--check` 只预演）
- 重做地图底图：`tools/make_world_dots.py`（换风格时才跑，需联网）
- 解析 inbox 材料：`tools/inbox_ingest.py`（`--dry-run` 预演）
- 一键发布（**由用户运行**）：`tools/publish.ps1`
- 统一换行：`tools/normalize_eol.py`
- 无需安装任何依赖；不要引入 npm / 构建工具

## 9. 与用户协作的约定

- **需要用户拍板时，用选择对话框（ask_user_question）**，不要只用文字提问
- 用户验证页面靠**本地刷新浏览器**；不要尝试用浏览器截图自查（沙箱不可用，浪费 token）
- 用户会自己执行 git 提交；助手只在被要求时提供「变更清单 / commit 建议 / 给管理员的话术」
- **commit message 必须简短中文**（仓库公开、所有人可见）：如「增加了成员」「增加了新闻」「修改了信息」；**不要**建议 `feat:` / `chore:` 前缀，也不要罗列文件或改动细节
- 改动完成后：给**简略变更清单** + 建议的验证点
- **任务开始时自动同步（用户已授权）**：开始动手前先执行 `bash tools/sync.sh --auto`（只做 fetch + merge，绝不 reset/rebase；工作区不干净或 fetch 失败会自动跳过）。若返回非 0（merge 冲突），把输出告知用户并停下等待指示
- **绝不自动执行其他 git 写操作**：`merge` / `rebase` / `reset` / `checkout` / `commit` / `push` 一律由用户本人运行脚本完成；助手只做只读检查与提醒
- **效率与准确性的边界**：为减少轮次可以合并命令、用脚本只提取所需字段；但**不得**因此省略自检（`check_site.py`）、关键字段核对（姓名/邮箱/日期/URL）、双语补齐、材料归档与变更清单。不确定的信息集中问一次，不要猜
- 用户对布局与文案细节要求严格：涉及文案措辞或布局调整时，**先给方案让用户过目**，再动手
- 报告用中文
