---
name: brand-daily-card
description: 企业品牌日签图生成器 — 每日朋友圈日签（1080×1080）。当用户说「生成今天的日签」「每日一签」「朋友圈日签图」「做一个日签海报」时触发。支持任意行业与品牌：自定义 logo（无 logo 时自动生成首字徽章）、二维码、署名、宣传语、行业标签池、4 套结构模板（Dune 景深压图 / Claude 画框纸面 / Notion 浮层页面块 / HBR 刊头线规）。内置查重、背景图自动测光、景深虚化。
agent_created: false
---

# 企业品牌日签 · 生成器

生成 1080×1080（1:1）朋友圈日签图。**品牌中立**——所有品牌信息来自配置，不写死在模板里。

## 快速开始

```bash
python3 scripts/init.py                  # 首次配置（5 个问题）
python3 scripts/generate.py --check-only # 校验
python3 scripts/generate.py              # 渲染（默认模板）
python3 scripts/generate.py --list       # 看可用行业 / 模板
```

## 目录

| 路径 | 用途 |
|---|---|
| `config/brand.example.json` | 品牌配置模板（logo / 二维码 / 署名 / 宣传语 / 模板） |
| `config/templates.json` | 四套结构模板的元数据 + 图片处理策略 |
| `config/industries/*.json` | 行业包：标签池 / 场景词 / 抽象元素 / 节气映射 / 样例文案 |
| `content/samples.json` | 内容存档（11 期新能源范例） |
| `content/bg-pool.json` | 已验证背景图池（带实测亮度） |
| `assets/templates/*.html` | 四套结构模板（不手改） |
| `scripts/generate.py` | 校验 + 测光 + 渲染 |
| `scripts/measure_bg.py` | 背景图测光（支持 `--template`） |
| `scripts/init.py` | 首次配置引导 |
| `references/` | 工作流 / 选图规范 / 宣传语范例 |
| `config/themes/` | **已废弃**，配色已绑定到模板，保留仅供历史参考 |

## 四套结构模板

配色与结构**绑定**——每套模板的配色写在它的 CSS 变量里，不接受外部主题覆盖。
原因：纸面感、页面块、刊头线规各自依赖特定明度关系，交叉换色会破坏结构成立的前提。

| 模板 | 结构 | 文字落点 | 图片处理 |
|---|---|---|---|
| **dune**（默认） | 满版图 + 三层景深虚化 | 压图 | 遮罩 + scrim + 虚化 |
| **claude** | 图片裱进圆角画框 | **全落纸面** | **无**（不吃图片亮度） |
| **notion** | 满版出血 + 底部白色浮层卡片 | 卡片内 | 仅顶部窄遮罩 |
| **hbr** | 满版图 + 刊头线规 + 重衬线压图 | 压图 | 遮罩 + scrim，无虚化 |

### 选型

| 情况 | 用哪套 |
|---|---|
| 图片干净暗调（std 低），要氛围感 | **dune** |
| 图片偏亮 / 杂乱 / 高饱和 | **claude** — 文字不压图，任何亮度都能用 |
| 工具感 / 清单感内容，图片主体在下半部不想被压 | **notion** |
| 深度长文 / 观点型内容，要刊物权威感 | **hbr** |
| 图片主体正好在底部 40% | 避开 **notion**（会被白色卡片盖掉） |
| 图片上半部杂乱 | 避开 **hbr**（刊头线规需要干净顶部） |

指定方式：命令行 `--template claude`，或单条 sample 里写 `"template": "claude"`。
全局默认在 `config/templates.json` 的 `default` 字段。

## 配置查找顺序

1. 环境变量 `BRAND_CONFIG`
2. `~/.workbuddy/brand-cards/brand.json` ← **与 brand-recruit-poster 共用**
3. `<skill>/config/brand.json`
4. `<skill>/config/brand.example.json`（兜底）

## 首次使用：主动引导，不要让用户碰 JSON

检测到没有 `brand.json` 时，**主动问 5 个问题**：

1. **机构名称** — 中文名 / 英文名 / 一行副标
2. **logo** — 有图片 / 没有（用首字徽章）/ 不要徽章
3. **联系方式** — 二维码图片 / 纯文本（微信、电话、邮箱）
4. **行业** — **念每个行业的 3 条样例文案**，让用户听味道后选（0 渲染成本）
5. **模板** — 展示四联对比图（4 次渲染，永久缓存）

答完自动写配置，**立刻出第一张图**。

### 展示原则

| 选项类型 | 展示形态 | 成本 |
|---|---|---|
| 行业 | 念 3 条样例文案 | 0 次渲染 |
| 模板 | 四联对比图，缓存 | 4 次，永久复用 |
| 行业 × 模板组合 | 现场渲染 1 张 | 按需 |

**不预生成 16 种组合。**

### 日常切换

用户说「换成医疗行业」「用 Claude 那套」「看看当前配置」→ 直接改配置或用表格展示，**不要让用户打开 JSON**。

## 单日流程（7 步）

1. **查重** — `python3 scripts/generate.py --check-only`
2. **时令切入** — 日期 + 星期 + 节气；节日当天必须点题
3. **内容生成** — prefix + accent + suffix 结构；accent 2-3 字不重复
4. **选模板** — 按图片质量与内容调性选（见上表）
5. **背景图** — 先查 `content/bg-pool.json`；未命中走「抽象化 → AI 风格化 → 测光」
6. **写入存档** — 追加到 `content/samples.json`（**品牌信息不写这里**）
7. **渲染 + 汇报** — `python3 scripts/generate.py daily-YYYY-MM-DD --template X`

## 硬性规则

### 查重（error 级，阻断渲染）

- `headline_accent` 不可重复
- `body_zh` 不可重复
- `title` 不可重复
- `category` **相邻两期**不可相同（非相邻重复只提示——只有 10 个分类，日更必然用完）

### 文案

- 正文 20-40 字，**禁 em-dash（—）**，用中文冒号或句号
- 禁说教句式（「你也要」「你应该」「必须」）
- 禁假大空（「努力就会成功」）
- 行业关联是暗线，不生硬植入设备参数

### 背景图

**测光必须跑**（`scripts/measure_bg.py`），输出分档：

| 档 | 判据 | 处理（dune / hbr） |
|---|---|---|
| **A** | std < 50 且各区未超阈值 | 模板默认遮罩，scrim 通常算出 0 |
| **B** | std 50-80，或某区超阈值 ≤30 | 虚化 ×1.2 + 文字块 scrim |
| **C** | mean > 130，或 std ≥ 80，或某区超阈值 >30 | 虚化 ×1.45 + 强 scrim + 顶底遮罩放宽到 0.70 |

- 分档不是「能不能用」，而是「要花多少代价」。**A 档是常态路径**
- **C 档且 scrim 顶到上限 → 换图，或改用 claude 模板**（文字不压图，不吃亮度）
- `notion` 只有顶部品牌行压图，测光只看 top 区
- 拒绝：近景人物、鲜艳反光服、高饱和暖色、强金属反光

### 可读性设计的三条硬结论（2026-12-11 实测）

1. **虚化和遮罩/scrim 不可互相替代**。虚化管构图与氛围（引导视线、让图片退后），
   scrim 管可读性。虚化只削高频噪点，吃掉对比度的是亮度。
2. **不要用毛玻璃底板**。实测 `backdrop-filter` 底板无论 alpha/blur 怎么调，都会糊掉
   图片主体并产生「框死」感。已从模板移除，改用强 scrim。
3. **测光要测文字实际占位的条带**（p80 分位），不是区域平均。区域平均会低估文字
   真正压到的亮度——bg-023 草地 mid 均值仅 123，正文压处 >180，导致小字不可读。

### 模板绑定的三条硬结论（2026-12-11 实测）

1. **文字条带必须按模板量**。四套模板文字压图区完全不同：claude 文字全在纸面（0 条带）、
   notion 只有顶部 0.044-0.083、hbr 集中在 0.048-0.120 + 0.525-0.957、dune 分散全图。
   共用一套条带会算错 scrim。条带量自 Chrome `getBoundingClientRect`，写在
   `config/templates.json` 的 `text_bands`。
2. **claude 是图片质量的兜底解**。实测同一张亮图（mean=137 C 档）：dune 需 scrim 0.56
   把图压灰、hbr 需 0.53，而 claude 零处理且完全清晰。选图成本最低。
3. **hbr 不加虚化**。刊头线规需要清晰边缘，虚化会让线规发虚。

## 校验强度分级

| 规则来源 | 超限行为 |
|---|---|
| 结构问题（缺字段、图不存在、模板未知） | **error**，阻断 |
| 三项查重 + 分类相邻重复 | **error**，阻断 |
| 默认文案规则（字数、em-dash、禁用词） | **warning**，只提示 |
| 用户已确认规则（`tagline.style_rules`） | **error**，阻断 |

默认规则是建议，用户确认过的风格才是法律。

## 宣传语风格学习

用户对宣传语提修改意见时：

1. **追问**「确认把这个风格记下来吗？」
2. 确认后**追加**到 `brand.json` 的 `tagline.style_rules`（永不覆盖）
3. 旧宣传语进 `tagline.history`（永不删除）

详见 `references/tagline-examples.md`。

## 依赖

- Python 3.10+
- Google Chrome / Chromium（跨平台自动探测，或设 `CHROME_PATH`）
- Pillow + numpy（测光用，缺失时降级为模板默认遮罩）

```bash
pip install pillow numpy
```

## 配套 skill

`brand-recruit-poster` — 招聘海报生成器。两个 skill **共用同一份 `brand.json`**，品牌只配一次。
