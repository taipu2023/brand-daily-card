# 企业品牌日签 · brand-daily-card

把一句品牌主张做成 1080×1080 的朋友圈日签图。**品牌中立**——logo、二维码、署名、宣传语、行业全部可配，模板里没有任何写死的品牌信息。

**4 套结构模板**（Dune 景深压图 / Claude 画框纸面 / Notion 浮层页面块 / HBR 刊头线规），
开箱带 11 期新能源行业文案范例 + 11 张已测光背景图，clone 下来就能跑通。

![同一期内容 · 四套结构模板](docs/screenshots/hero-templates.jpg)

| | |
|---|---|
| ![Dune](docs/screenshots/card-dune.jpg) | ![Claude](docs/screenshots/card-claude.jpg) |
| ![Notion](docs/screenshots/card-notion.jpg) | ![HBR](docs/screenshots/card-hbr.jpg) |

---

## 快速开始

```bash
git clone https://github.com/taipu2023/brand-daily-card.git
cd brand-daily-card

pip install pillow numpy        # 测光用

python3 scripts/generate.py --check-only   # 校验示例内容
python3 scripts/generate.py                # 渲染 11 期示例
```

需要 Google Chrome 或 Chromium（跨平台自动探测，找不到时设 `CHROME_PATH`）。
输出在 `output/`。

---

## 5 问配置你的品牌

```bash
python3 scripts/init.py
```

| 问题 | 选项 |
|---|---|
| 1 机构名称 | 中文名 / 英文名 / 一行副标 |
| 2 logo | 图片 / **首字徽章**（无 logo 时自动生成）/ 纯文字 |
| 3 联系方式 | 二维码图片 / 纯文本（微信、电话、邮箱…） |
| 4 行业 | 新能源 / 通用 / 高端制造 / 医疗医药 |
| 5 结构模板 | Dune / Claude / Notion / HBR |

配置写到 `~/.workbuddy/brand-cards/brand.json`，
**与 [`brand-recruit-poster`](https://github.com/taipu2023/brand-recruit-poster) 共用**，品牌只配一次。

随时查看当前配置：

```bash
python3 scripts/init.py --show
```

---

## 自定义你的品牌

所有品牌信息都在 `brand.json`，内容文件里一行都不写。
完整字段说明见 `config/brand.example.json` 的 `_schema`。

```jsonc
{
  "brand": {
    "name_zh": "示例机构",
    "name_en": "EXAMPLE",
    "display": "示例机构 · EXAMPLE",   // 机构名最终显示的字符串
    "sub": "Your Positioning Line",     // 机构名下方的一行副标
    "logo": { "mode": "monogram", "monogram": "示" },
    "contact": {
      "caption": "扫码 · 每日一签",
      "qr": { "enabled": false, "path": "" },
      "items": [{ "type": "wechat", "label": "微信", "value": "your-wechat-id" }]
    },
    "signature": ""                     // 署名，留空不渲染
  },
  "tagline": { "current": "在这里，写下你的机构主张" }
}
```

### logo：三种模式

| 模式 | 配置 | 效果 |
|---|---|---|
| `image` | `"logo": {"mode":"image","path":"logo.png"}` | 用你的 logo 图片 |
| `monogram` | `"logo": {"mode":"monogram","monogram":"示"}` | 没有 logo？自动生成首字徽章 |
| `text` | `"logo": {"mode":"text"}` | 不显示徽章，只显示机构名 |

#### logo 槽位：等比缩放，不拉伸不裁切

模板只给 logo 留一个**固定槽位**，CSS 只做三件事：

1. 约束最大尺寸（`max-width: 200px`，`max-height` 随模板 42–48px）
2. `width/height: auto` → 浏览器按原图比例算，**不拉伸、不裁切、不加圆角**
3. `.brand` 用 flex + `align-items: center` → logo 与右侧机构名**垂直居中对齐**

![logo 槽位 · dune 模板](docs/screenshots/logo-slot-dune.jpg)

![logo 槽位 · claude 模板](docs/screenshots/logo-slot-claude.jpg)

方形、圆形、横版、竖版 logo 都原样等比缩放：

| 原图 | 渲染结果 |
|---|---|
| 方形 400×400 | 48×48 |
| 横版 900×240 | 180×48 |
| 竖版 240×420 | 27×48 |

需要突破默认槽位时，用 `logo.max_width` / `logo.max_height` 覆盖，一般不用填。

#### logo 可以用什么格式

浏览器原生支持的都能直接放进去用：

| 格式 | 透明底 | 说明 |
|---|---|---|
| **PNG** | ✅ | **首选**。透明底能适配任何底色 |
| **SVG** | ✅ | 矢量，任意缩放都清晰。需内嵌字体或转曲，否则字会回退 |
| **WebP** | ✅ | 体积小，透明底支持好 |
| **JPG / JPEG** | ❌ | 不支持透明，会带一块白底。方形 logo 尚可，圆形 logo 会露出白角 |

**两个坑**：

1. **横版 logo 自带文字** → 会和右侧机构名重复（见上图第 4 行）。
   这种情况把 `brand.display` 留空，或改用不带字的图形标。
2. **浅色 logo 配浅底模板** → claude / notion 是浅纸面，白色或浅色 logo 会看不见。
   准备深色版 logo，或改用 dune / hbr（深色压图）。

### 宣传语（slogan）

宣传语是 `tagline.current`，显示在日签底部左栏：

```jsonc
"tagline": {
  "current": "在这里，写下你的机构主张",   // 当前宣传语，10-16 字最佳，硬上限 18
  "style_rules": [],                      // 你确认过的风格规则（只追加）
  "history": []                           // 被替换掉的旧宣传语（只追加）
}
```

单期内容可以用 `foot_tagline` 字段覆盖当期的宣传语。

**宣传语会学习**：对宣传语提修改意见并确认后，风格规则会**追加**到 `brand.json`（永不覆盖），
旧宣传语进 `history`（永不删除）。下次生成自动按你的风格来。
规则带 `constraints` 字段时会被程序化校验，不带则只是给 AI 读的软规则。
机制见 `references/tagline-examples.md`。

### 二维码与联系方式

```jsonc
"contact": {
  "caption": "扫码 · 每日一签",           // 联系方式上方的小字，留空不渲染
  "qr": { "enabled": true, "path": "assets/qr.png" },
  "items": [{ "type": "wechat", "label": "微信", "value": "your-wechat-id" }]
}
```

没有二维码时（`enabled: false`）自动降级为纯文本联系方式，不会留一块空白。

---

## 4 套结构模板

配色与结构**绑定**——每套模板的配色写在它的 CSS 变量里。
原因：纸面感、页面块、刊头线规各自依赖特定明度关系，交叉换色会破坏结构成立的前提。

| 模板 | 结构 | 文字落点 | 强调色 | 图片处理 |
|---|---|---|---|---|
| **dune**（默认） | 满版图 + 三层景深虚化 | 压图 | 暖金 `#d4a04a` | 遮罩 + scrim + 虚化 |
| **claude** | 图片裱进圆角画框 | **全落纸面** | 陶土橙 `#C6613F` | **无** |
| **notion** | 满版出血 + 底部白色浮层卡片 | 卡片内 | 墨绿 `#0F7B6C` | 仅顶部窄遮罩 |
| **hbr** | 满版图 + 刊头线规 + 重衬线压图 | 压图 | 哈佛红 `#A6192E` | 遮罩 + scrim |

### 怎么选

| 情况 | 用哪套 |
|---|---|
| 图片干净暗调，要氛围感 | **dune** |
| 图片偏亮 / 杂乱 / 高饱和 | **claude** — 文字不压图，任何亮度都能用 |
| 工具感 / 清单感内容 | **notion** |
| 深度长文 / 观点型内容，要刊物权威感 | **hbr** |

指定方式：`--template claude`，或单条 sample 里写 `"template": "claude"`。

### 亮图兜底：claude 零处理

同一张亮图（mean=132），dune 需要遮罩 + scrim 把图压灰，claude 文字全在纸面，图片原样清晰：

![同一张亮图 · 两种模板](docs/screenshots/bright-fallback.jpg)

图池里标为 C 档的图不必换——改用 claude 即可。

---

## 背景图处理

### 自动分档

测光后自动分 A / B / C 三档，决定虚化强度与 scrim 强度：

| 档 | 判据 | 处理 | 代价 |
|---|---|---|---|
| **A** | std < 50 且各区未超阈值 | 默认遮罩，scrim 通常算出 0 | 几乎零处理 |
| **B** | std 50-80，或某区超阈值 ≤30 | 虚化 ×1.2 + 文字块 scrim | 图片略压暗 |
| **C** | mean > 130，或 std ≥ 80，或超阈值 >30 | 虚化 ×1.45 + 强 scrim | 图片让位给文字 |

**A 档是常态路径**。C 档且 scrim 顶到上限 → 换图，或改用 claude。

同一张图强制三档对比（`--tier A/B/C`，仅用于对比测试）：

![三档处理强度](docs/screenshots/bg-tiers.jpg)

### 景深虚化（仅 dune）

3 层渐进模糊 + 6 段 S-curve 缓动遮罩，模拟真实镜头景深。
即使原图没有景深，CSS 也能模拟出上下虚化、中部聚焦的效果：

![景深虚化开/关](docs/screenshots/depth-of-field.jpg)

单条内容可用 `depth_of_field` 字段调参，或设 `enabled: false` 关闭。

其余三套不加虚化：claude 图片在画框里不需要；notion 靠页面块；
hbr 的刊头线规需要清晰边缘，虚化会让线规发虚。

### 背景图四级策略

```
1 查已验证图池 ──命中──→ 直接用（0 次生成）
   ↓ 未命中
2 抽象化（提取关键元素，不画具体设备）
   ↓
3 AI 风格化生成（关键元素 + 模板风格锚点）
   ↓
4 测光验证（规则不变）
   ├─ 通过 → 用
   └─ 不通过 → 重新生成 1 次 → 仍不通过 → 回落 Unsplash
```

抽象化这一步是关键：AI 画光伏板阵列、风机塔筒容易出结构错误，
品牌可信度的损失比省下的选图时间贵得多。只画氛围，不画设备。

测光工具：

```bash
python3 scripts/measure_bg.py output/bg-*.jpg
python3 scripts/measure_bg.py --json output/bg-027.jpg
python3 scripts/measure_bg.py --template claude output/bg-020.jpg   # 按模板策略测
```

---

## 查重与校验

| 项目 | 强度 |
|---|---|
| 强调词 / 正文 / 页面标题 | **error**，不可重复 |
| 主题分类 | **error**，相邻两期不可相同 |
| 行业标签 | warning，相邻两期建议轮换 |

> 分类只有 10 个，日更 10 天必然用完——所以约束是「不相邻」而非「永不重复」。

校验强度分级：

| 规则来源 | 超限行为 |
|---|---|
| 结构问题、三项查重 | **error**，阻断渲染 |
| 默认文案规则（字数、em-dash、禁用词） | **warning**，只提示 |
| 你确认过的风格规则 | **error**，阻断渲染 |

默认规则是建议，你确认过的风格才是法律。

### 行业包

每个行业包定义：标签池、场景词、抽象元素、背景图关键词池、节气映射、禁用词、3 条样例文案。

加自己的行业：在 `config/industries/` 下新建一个 JSON，参考现有格式。

---

## 内容存档格式

`content/samples.json`：

```json
{
  "_meta": { "industry": "new-energy" },
  "samples": [
    {
      "id": "daily-2026-07-27",
      "date": "2026-07-27",
      "title": "中伏淬炼",
      "date_meta": "2026.07.27 · 星期一 · 中伏",
      "category": "坚持",
      "kicker": "DAILY 027",
      "headline_prefix": "中伏开场，",
      "headline_accent": "淬炼",
      "headline_suffix": "才见真章",
      "subtitle_en": "The forge burns hottest now.",
      "body_zh": "板面发到上限，电流拉满。最热的天，出最猛的活。",
      "industry_tag": "PHOTOVOLTAIC · 光伏",
      "bg_image": "bg-027.jpg",
      "status": "ready"
    }
  ]
}
```

**品牌信息不写在这里**——机构名、logo、二维码、宣传语、署名都在 `brand.json`。

空模板见 `content/samples.template.json`。

---

## 命令速查

```bash
python3 scripts/generate.py                      # 渲染全部
python3 scripts/generate.py daily-2026-07-27     # 指定 ID
python3 scripts/generate.py --check-only         # 仅校验
python3 scripts/generate.py --industry medical   # 临时切行业
python3 scripts/generate.py --output /some/dir   # 指定输出目录
python3 scripts/generate.py --template claude    # 指定结构模板
python3 scripts/generate.py --tier B             # 强制档位（对比测试）
python3 scripts/generate.py --list               # 列出行业 / 模板
python3 scripts/measure_bg.py <图片>              # 测光
python3 scripts/init.py                          # 配置
python3 scripts/init.py --show                   # 看配置
```

退出码：`0` 成功；`1` 有 error 级问题（未渲染）。

---

## 目录结构

```
brand-daily-card/
├── config/
│   ├── brand.example.json       品牌配置模板（含全部字段说明）
│   ├── templates.json           4 套模板元数据 + 图片处理策略
│   ├── industries/*.json        4 个行业包
│   └── themes/*.json            【已废弃】配色已绑定到模板
├── assets/
│   ├── templates/*.html         4 套结构模板（不手改）
│   └── bg/                      示例背景图
├── content/
│   ├── samples.json             11 期范例
│   ├── samples.template.json    空模板
│   └── bg-pool.json             已验证图池（带实测数据）
├── docs/screenshots/            本文档配图
├── references/
│   ├── daily-card-workflow.md   完整工作流
│   ├── bg-image-selector.md     选图四级策略
│   └── tagline-examples.md      宣传语范例 + 风格学习
├── scripts/
│   ├── generate.py              校验 + 测光 + 渲染
│   ├── measure_bg.py            测光工具
│   ├── init.py                  配置引导
│   └── lib/                     chrome / config / validate
├── SKILL.md                     AI 指令
└── LICENSE                      MIT
```

---

## 已知问题

`content/bg-pool.json` 里有 3 张图被测光判定为「❌ 换图」：

| 文件 | 问题 |
|---|---|
| `bg-016.jpg` | mean=138 > 130，top=217 > 150 |
| `bg-017.jpg` | mean=132 > 130，top=179 > 150 |
| `bg-020.jpg` | mean=137 > 130，且是近景人物 |

这三张是**反面案例**，保留是为了展示测光规则如何工作。

**但不必替换**——用 `--template claude` 渲染，文字全在纸面，这三张图都能正常用。
详见 `content/bg-pool.json` 的 `known_issues`。

---

## 依赖

- Python 3.10+
- Google Chrome / Chromium
- Pillow + numpy（测光用，缺失时降级为模板默认遮罩）

---

## 许可

MIT
