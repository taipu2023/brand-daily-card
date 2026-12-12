# 朋友圈日签图 · 工作流

## 触发条件

用户说「生成今天的日签」/「每日一签」/「朋友圈日签图」/「做一个日签海报」。

## 首次使用：5 问引导

检测到没有 `brand.json` 时，**主动问用户 5 个问题**，不要让用户碰 JSON：

1. **机构名称**（中文名 + 英文名 + 一行副标）
2. **logo** — 有图片 / 没有（用首字徽章）/ 不要徽章
3. **联系方式** — 二维码图片 / 纯文本（微信、电话、邮箱…）
4. **行业** — 念每个行业的 3 条样例文案，让用户听味道后选
5. **结构模板** — 展示 `preview/templates.png` 四联对比图

答完自动写配置，**立刻出第一张图**给用户看效果。

也可以让用户直接运行：

```bash
python3 scripts/init.py
```

### 展示原则

| 选项类型 | 展示形态 | 渲染成本 |
|---|---|---|
| 行业 | 念 3 条样例文案（`industry.sample_copies`） | **0 次** |
| 结构模板 | 1 张四联对比图，缓存到 `preview/templates.png` | 4 次，**永久复用** |
| 行业 × 模板组合 | 现场渲染 1 张 | 按需 1 次 |

**不预生成 16 种组合**——那是纯浪费。

### 日常切换（全自然语言）

| 用户说 | 动作 |
|---|---|
| 「换成医疗行业」 | 改配置 |
| 「用 Claude 那套」 | `--template claude` |
| 「图片太亮了」 | 换 claude 模板（文字不压图，不吃亮度） |
| 「看看有哪些模板」 | 展示缓存对比图 |
| 「看看当前配置」 | 用表格展示，不打开 JSON |

---

## 单日生成流程

### Step 1 — 查重

```bash
python3 scripts/generate.py --check-only
```

三项硬查重（error 级）：`headline_accent` / `body_zh` / `title`。
分类要求**相邻两期不同**（error），非相邻重复只是提示。

> 分类只有 10 个，日更 10 天必然用完。所以约束是「不相邻」而非「永不重复」。

### Step 2 — 时令切入

确定今日日期 + 星期 + 节气/节日。**节日节气当天必须点题。**

参考 `config/industries/*.json` 的 `season_mapping`。

### Step 3 — 内容生成

结构：`headline_prefix` + `headline_accent`（金色）+ `headline_suffix`

- `headline_accent` 2-3 字，与已有全不重复
- `subtitle_en` 意译，非直译
- `body_zh` 20-40 字，禁 em-dash
- `industry_tag` 从行业包的 `industry_tags` 选

文案 7 项自检见下方。

### Step 4 — 背景图

按 `references/bg-image-selector.md` 的四级策略：

1. 先查 `content/bg-pool.json`
2. 未命中 → 抽象化 → AI 风格化生成 → 测光验证
3. 仍不通过 → 回落 Unsplash

**测光必须跑**：

```bash
python3 scripts/measure_bg.py output/bg-xxx.jpg
```

### Step 5 — 写入存档

编辑 `content/samples.json`，追加今日条目。
`status` 设为 `ready`（图已就位）或 `planned`（待下载）。

**品牌信息不要写在这里**——机构名、logo、二维码、宣传语、署名都在 `brand.json`。

### Step 6 — 渲染

```bash
python3 scripts/generate.py daily-YYYY-MM-DD
```

自动完成：校验 → 测光 → 填占位符 → 输出 HTML → Chrome 截图 PNG。

### Step 7 — 汇报

输出：大标题、强调词、查重结果、文件路径。

---

## 文案 7 项自检

每条文案生成后逐项检查：

1. **正文有画面感** — 读到能脑补出场景，不是抽象道理
2. **不说教** — 禁「你也要」「你应该」；用陈述句代替祈使句
3. **行业关联是暗线** — 不生硬植入设备型号/参数
4. **标题有韵味或态度** — 不是口号，不是广告语
5. **英文副标题自然** — 意译而非硬译
6. **读完后有共鸣感** — 「嗯，说得对」，不是「又在打广告」
7. **背景图与上一期视觉差异明显** — 色调/构图/亮度至少一项大改

### 反面与正面案例

> 反面：「光伏板扛得住正午高温，你也要扛住瓶颈期。」（说教 + 生硬）
>
> 正面：「光伏板60度还稳稳发电。外头越热，心里越要定。」（画面 + 温度）

---

## 主题分类

| 分类 | 适用场景 |
|---|---|
| 职业精神 | 坚持 / 韧性 / 专注 / 匠心 |
| 成长 | 学习 / 突破 / 短板 / 跳板 |
| 机遇 | 运气 / 准备 / 窗口 / 时机 |
| 选择 | 方向 / 决策 / 转折 / 放弃 |
| 行动 | 执行 / 试错 / 落地 |
| 坚持 | 长期主义 / 复利 / 沉淀 |
| 突破 | 舒适区 / 天花板 / 破局 |
| 沉淀 | 积累 / 厚度 / 根基 |
| 自省 | 复盘 / 认知 / 盲区 |
| 出发 | 新起点 / 勇气 / 归零 |

---

## 批量生成（一周/一月）

### Step 1 — 设计内容日历

- **时令节奏**：节日/节气点题；工作日偏行动/突破，周末偏自省/沉淀
- **行业轮换**：本周内行业标签轮换
- **主题分布**：从 10 个分类中分散选取，相邻不重复
- **强调词互斥**：全周期内不重复

### Step 2 — 查重预演

把候选内容写进 `samples.json`（`status="planned"`），跑 `--check-only` 验证。

### Step 3 — 逐日落地

每天：下载背景图 → 更新 `bg_image` + `status="ready"` → 渲染。

---

## 渲染命令速查

```bash
python3 scripts/generate.py                      # 渲染全部
python3 scripts/generate.py daily-2026-07-27     # 指定 ID
python3 scripts/generate.py --check-only         # 仅校验
python3 scripts/generate.py --industry medical   # 临时切行业
python3 scripts/generate.py --output /some/dir   # 指定输出目录
python3 scripts/generate.py --list               # 列出行业 / 主题
python3 scripts/measure_bg.py output/bg-*.jpg    # 测光
python3 scripts/init.py                          # 首次配置
python3 scripts/init.py --show                   # 看当前配置
```

退出码：`0` 成功；`1` 有 error 级问题（未渲染）。
