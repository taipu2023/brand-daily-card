#!/usr/bin/env python3
"""企业品牌日签 · 渲染脚本

读取 content/samples.json + config/ + assets/templates/{id}.html，
生成 HTML + PNG。

用法:
  python3 scripts/generate.py                      # 渲染全部（默认模板）
  python3 scripts/generate.py daily-2026-07-27     # 渲染指定 ID
  python3 scripts/generate.py --check-only         # 仅校验不渲染
  python3 scripts/generate.py --industry medical   # 临时切行业
  python3 scripts/generate.py --output /some/dir   # 指定输出目录
  python3 scripts/generate.py --list               # 列出可用行业 / 模板
  python3 scripts/generate.py --template claude    # 指定结构模板
  python3 scripts/generate.py --tier B             # 强制档位（A/B/C），用于对比测试
  python3 scripts/generate.py --suffix _v2         # 输出文件名后缀，避免覆盖

退出码: 0 = 成功；1 = 有 error 级问题（未渲染）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import chrome as chrome_lib
from lib import config as cfg
from lib import validate as val

ROOT = cfg.ROOT
SAMPLES = ROOT / "content" / "samples.json"
DEFAULT_OUTPUT = ROOT / "output"
BG_DIRS = [ROOT / "output", ROOT / "assets" / "bg"]

# 亮度阈值 (0-255): 文字区域平均亮度超过此值则加强遮罩
BRIGHTNESS_THRESHOLD_MID = 130   # 大标题 / 正文区域
BRIGHTNESS_THRESHOLD_TOP = 150   # 品牌 / kicker 区域
TARGET_LUM = 110                 # 遮罩后目标亮度（白字对比度 ≥ 3:1）
OVERLAY_MAX = 0.88               # 遮罩上限；被推到上限说明图本身不行，应换图

# ---------------------------------------------------------------- 分档
#
# 核心思路：虚化(DOF) 管构图与氛围，遮罩/scrim 管可读性，两者不可互相替代。
# 真正吃掉对比度的是亮度，不是清晰度——虚化对可读性帮助很有限。
# 因此按测光结果分三档，决定「虚化强度 / scrim 上限」：
#
#   A 档  干净暗调   → 三层虚化 + 模板默认遮罩，scrim 通常算出 0（观感最好）
#   B 档  局部偏亮   → 虚化加强 + 文字块局部渐变压暗(scrim)
#   C 档  过亮/杂乱  → 虚化最强 + 强 scrim；顶/底窄条遮罩放宽到 0.70
#
# 实测修正（2026-12-11）：
#   1. 原方案 C 档用毛玻璃底板(backdrop-filter)——实测会糊掉图片主体
#      并产生"框死"感，无论 alpha/blur 怎么调都不行，已否决，改为强 scrim。
#   2. 原方案按「区域平均亮度」算 scrim——实测低估了文字真正压到的亮度
#      （bg-023 草地 mid 均值 123，正文压处 >180，导致 kicker/正文不可读）。
#      改为按「文字实际占位条带的 p80 亮度」计算。
#   3. 四套模板的文字占位完全不同（claude 文字全在纸面、notion 只有顶部品牌行
#      压图、hbr 集中在下半部），所以条带必须按模板从 config/templates.json 读，
#      不能共用一套。

TIER_A_STD = 50             # std < 50 → 画面干净
TIER_C_STD = 80             # std ≥ 80 → 高反差（云/光斑），C 档
TIER_C_MEAN = 130           # 整图 mean > 130 → C 档
TIER_B_MARGIN = 30          # 文字区超过阈值 ≤30 → B 档；>30 → C 档

OVERLAY_CAP_B = 0.50        # B 档遮罩上限
OVERLAY_CAP_C_EDGE = 0.70   # C 档 top/bottom 窄条上限
OVERLAY_C_MID = 0.12        # C 档中部遮罩固定值（可读性交给 scrim）

DOF_SCALE = {"A": 1.0, "B": 1.2, "C": 1.45}   # 各档虚化强度倍率

# 文字块局部压暗 (scrim)
# 实测结论：毛玻璃底板会糊掉图片主体并产生"框死"感，已否决。
# C 档改用强 scrim —— 文字可读，图片主体仍可见。
SCRIM_TRIGGER = 125        # 文字条带 p80 亮度超过此值才启用 scrim
SCRIM_CAP = {"A": 0.30, "B": 0.60, "C": 0.72}

REGION_THRESHOLDS = {
    "top": BRIGHTNESS_THRESHOLD_TOP,
    "mid": BRIGHTNESS_THRESHOLD_MID,
    "lower": BRIGHTNESS_THRESHOLD_MID,
    "bottom": BRIGHTNESS_THRESHOLD_MID,
}

TEXT_BAND_PCTL = 80          # 取条带内亮度分位数，近似"文字真正压到的最亮处"


def classify_tier(brightness: dict) -> tuple[str, list[str]]:
    """按测光结果分档。返回 (档位, 判据列表)。无测光数据时按 A 档处理。"""
    if not brightness:
        return "A", ["无测光数据，按 A 档处理"]

    c_reasons = []
    if brightness["mean"] > TIER_C_MEAN:
        c_reasons.append(f"整图过亮 mean={brightness['mean']:.0f} > {TIER_C_MEAN}")
    if brightness["std"] >= TIER_C_STD:
        c_reasons.append(f"高反差 std={brightness['std']:.0f} ≥ {TIER_C_STD}")
    for region, th in REGION_THRESHOLDS.items():
        if brightness[region] > th + TIER_B_MARGIN:
            c_reasons.append(
                f"{region} 区过亮 {brightness[region]:.0f} > {th + TIER_B_MARGIN}"
            )
    if c_reasons:
        return "C", c_reasons

    b_reasons = []
    if brightness["std"] >= TIER_A_STD:
        b_reasons.append(f"纹理偏杂 std={brightness['std']:.0f} ≥ {TIER_A_STD}")
    for region, th in REGION_THRESHOLDS.items():
        if brightness[region] > th:
            b_reasons.append(f"{region} 区偏亮 {brightness[region]:.0f} > {th}")
    if b_reasons:
        return "B", b_reasons

    return "A", []


# ---------------------------------------------------------------- 测光

def measure_brightness(image_path: Path, text_bands: dict | None = None) -> dict:
    """测量背景图各文字区域的亮度。无 PIL/numpy 时返回空 dict。

    返回两组数据：
      - top/mid/lower/bottom/mean/std：整图粗分区，用于选图判读与分档
      - band_*：各文字条带的 p80 亮度，用于精确计算 scrim

    text_bands 来自 config/templates.json 的 image_strategy.text_bands，
    是该模板文字实际压在图片上的纵向区间（相对高度 0-1）。
    传 None 时只做粗分区测光，不算 band（用于不压图的模板）。
    """
    try:
        from PIL import Image
        import numpy as np
    except ImportError:
        return {}
    if not image_path.exists() or not image_path.is_file():
        return {}
    try:
        img = Image.open(image_path).convert("RGB")
    except Exception:
        return {}
    arr = np.array(img)
    h, w = arr.shape[:2]
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    result = {
        "top":    float(lum[0:int(h * 0.30), :].mean()),
        "mid":    float(lum[int(h * 0.30):int(h * 0.60), :].mean()),
        "lower":  float(lum[int(h * 0.60):int(h * 0.85), :].mean()),
        "bottom": float(lum[int(h * 0.85):h, :].mean()),
        "mean":   float(lum.mean()),
        "std":    float(lum.std()),
    }
    if text_bands:
        for name, (y0, y1) in text_bands.items():
            band = lum[int(h * y0):int(h * y1), :]
            if band.size:
                result[f"band_{name}"] = float(np.percentile(band, TEXT_BAND_PCTL))
        band_keys = [k for k in result if k.startswith("band_")]
        result["band_max"] = max(result[k] for k in band_keys) if band_keys else 0.0
    return result


def compute_overlay(brightness: dict, defaults: dict, tier: str = "A") -> dict:
    """按背景图亮度 + 档位计算遮罩强度。

    公式: alpha = (bg_lum - target) / (bg_lum - overlay_lum)

    分档差异:
      A 档 — 超阈值才加强，上限 OVERLAY_MAX（但 A 档图通常不会触发）
      B 档 — 上限 OVERLAY_CAP_B (0.50)，避免把图压死
      C 档 — top/bottom 窄条上限 0.70；mid/lower 固定 OVERLAY_C_MID，
             中部可读性交给 scrim，图片中段保持可见
    """
    overlay = dict(defaults)
    if not brightness:
        return overlay
    overlay_lum = 31  # 遮罩底色的近似亮度

    for region, threshold in REGION_THRESHOLDS.items():
        if tier == "C" and region in ("mid", "lower"):
            overlay[region] = OVERLAY_C_MID
            continue
        bg_lum = brightness.get(region, 100)
        if bg_lum > threshold:
            cap = {
                "A": OVERLAY_MAX,
                "B": OVERLAY_CAP_B,
                "C": OVERLAY_CAP_C_EDGE,
            }[tier]
            needed = (bg_lum - TARGET_LUM) / (bg_lum - overlay_lum) if bg_lum > overlay_lum else 0.9
            overlay[region] = round(min(max(needed, overlay[region]), cap), 3)
    return overlay


def compute_scrim(brightness: dict, tier: str) -> float:
    """文字块局部渐变压暗强度 (0 = 不启用)。

    按「文字条带 p80 亮度」而非区域平均亮度计算——区域平均会低估
    文字真正压到的最亮处（实测 bg-023 草地 mid 均值 123，但正文压的地方 >180）。

    各档只决定上限，强度本身由实测决定：好图算出 0 就真的是 0。
    """
    if not brightness or "band_max" not in brightness:
        return 0.0
    band_max = brightness["band_max"]
    overlay_lum = 31
    if band_max <= SCRIM_TRIGGER:
        return 0.0
    needed = (band_max - TARGET_LUM) / (band_max - overlay_lum)
    cap = SCRIM_CAP[tier]
    return round(min(max(needed, 0.0), cap), 3)


# ---------------------------------------------------------------- 景深

def build_dof_gradients(dof: dict, tier: str = "A") -> dict:
    """构建 3 层渐进模糊参数，模拟真实镜头景深。

    每层 mask 使用 6 段 S-curve 缓动渐变，而非线性 2 段切换，
    使清晰→模糊的过渡如镜头般平滑。
    模糊层叠加 brightness(↓) + saturate(↑)，模拟 out-of-focus 区域的色彩渲染。

    tier 决定虚化强度倍率 (DOF_SCALE)：A=1.0 / B=1.2 / C=1.45。
    """
    invisible = "linear-gradient(180deg,transparent,transparent)"

    if not dof.get("enabled", True):
        result = {}
        for i in range(1, 4):
            result[f"DOF{i}_BLUR"] = "0"
            result[f"DOF{i}_SCALE"] = "1"
            result[f"DOF{i}_BRIGHT"] = "1"
            result[f"DOF{i}_SAT"] = "1"
            result[f"DOF{i}_MASK"] = invisible
        return result

    scale = DOF_SCALE.get(tier, 1.0)
    b = dof.get("blur_radius", 14) * scale
    te = dof.get("top_end", 18)
    tf = dof.get("top_fade", 28)
    bf = dof.get("bot_fade", 72)
    bs = dof.get("bot_start", 82)

    def _mask(top_s, top_e, bot_s, bot_e):
        tr = top_e - top_s
        br_ = bot_e - bot_s
        return (
            f"linear-gradient(180deg,"
            f"#000 0%,#000 {top_s}%,"
            f"rgba(0,0,0,.85) {round(top_s + tr * 0.15)}%,"
            f"rgba(0,0,0,.5) {round(top_s + tr * 0.35)}%,"
            f"rgba(0,0,0,.18) {round(top_s + tr * 0.6)}%,"
            f"rgba(0,0,0,.04) {round(top_s + tr * 0.82)}%,"
            f"transparent {top_e}%,"
            f"transparent {bot_s}%,"
            f"rgba(0,0,0,.04) {round(bot_s + br_ * 0.18)}%,"
            f"rgba(0,0,0,.18) {round(bot_s + br_ * 0.4)}%,"
            f"rgba(0,0,0,.5) {round(bot_s + br_ * 0.65)}%,"
            f"rgba(0,0,0,.85) {round(bot_s + br_ * 0.85)}%,"
            f"#000 {bot_e}%,#000 100%)"
        )

    return {
        "DOF1_BLUR":   str(round(b * 0.4)),
        "DOF1_SCALE":  "1.03",
        "DOF1_BRIGHT": "0.97",
        "DOF1_SAT":    "1.05",
        "DOF1_MASK":   _mask(max(te - 6, 2), min(tf + 4, 35),
                             max(bf - 4, 65), min(bs + 6, 98)),
        "DOF2_BLUR":   str(round(b * 0.7)),
        "DOF2_SCALE":  "1.045",
        "DOF2_BRIGHT": "0.94",
        "DOF2_SAT":    "1.08",
        "DOF2_MASK":   _mask(max(te - 10, 1), min(tf, 31),
                             max(bf, 69), min(bs + 10, 99)),
        "DOF3_BLUR":   str(round(b * 1.1)),
        "DOF3_SCALE":  "1.06",
        "DOF3_BRIGHT": "0.91",
        "DOF3_SAT":    "1.12",
        "DOF3_MASK":   _mask(max(te - 14, 0), max(tf - 5, 22),
                             min(bf + 5, 78), min(bs + 14, 100)),
    }


# ---------------------------------------------------------------- 渲染

def find_bg(filename: str) -> Path | None:
    if not filename:
        return None
    for d in BG_DIRS:
        p = d / filename
        if p.exists():
            return p
    return None


def render_card(template: str, data: dict) -> str:
    """只替换显式的大写占位符键。

    注意：不能拿 sample 的小写键（如 bg_image）去匹配 {{BG_IMAGE}}，
    否则会和 enrich() 显式设置的 BG_IMAGE 撞车——dict 迭代顺序会让
    小写键先替换，把绝对路径覆盖成相对文件名，导致背景图加载失败。
    """
    html = template
    for key, value in data.items():
        if key.isupper() and isinstance(value, str):
            html = html.replace("{{" + key + "}}", value)
    return html


def enrich(sample: dict, brand: dict, template_meta: dict,
           tagline: str, output_dir: Path, force_tier: str | None = None) -> dict:
    """给 sample 注入模板变量、品牌区块、遮罩与景深参数。

    图片处理完全由 template_meta["image_strategy"] 决定：
      claude  → 文字不压图，不测光、不遮罩、不 scrim、不虚化
      notion  → 只有顶部品牌行压图，只算顶部遮罩
      hbr     → 四段遮罩 + 下半部 scrim，无虚化
      dune    → 四段遮罩 + 全幅 scrim + 三层虚化
    """
    e = dict(sample)

    e["TITLE"] = sample.get("title", "")
    e["DATE_META"] = sample.get("date_meta", "")
    e["KICKER"] = sample.get("kicker", "")
    e["CATEGORY"] = sample.get("category", "")
    e["HEADLINE_PREFIX"] = sample.get("headline_prefix", "")
    e["HEADLINE_ACCENT"] = sample.get("headline_accent", "")
    e["HEADLINE_SUFFIX"] = sample.get("headline_suffix", "")
    e["SUBTITLE_EN"] = sample.get("subtitle_en", "")
    e["BODY_ZH"] = sample.get("body_zh", "")
    e["INDUSTRY_TAG"] = sample.get("industry_tag", "")
    e["FOOT_TAGLINE"] = sample.get("foot_tagline") or tagline
    e["TEMPLATE_ID"] = template_meta["id"]

    # 品牌
    e["BRAND_NAME"] = brand.get("display") or brand.get("name_zh", "")
    e["BRAND_SUB"] = brand.get("sub", "")
    e["SIGNATURE"] = brand.get("signature", "")
    e["LOGO_BLOCK"] = cfg.build_logo_block(brand)
    e["CONTACT_BLOCK"] = cfg.build_contact_block(brand)

    # 背景图
    bg = find_bg(sample.get("bg_image", ""))
    e["BG_IMAGE"] = str(bg.resolve()) if bg else ""
    e["OBJECT_POSITION"] = sample.get("object_position", "center 50%")

    # 图片处理策略（按模板）
    strategy = template_meta.get("image_strategy", {})
    needs_overlay = strategy.get("needs_overlay", False)
    needs_scrim = strategy.get("needs_scrim", False)
    needs_dof = strategy.get("needs_depth_of_field", False)
    tier_scaling = strategy.get("tier_scaling", False)
    text_bands = strategy.get("text_bands") or {}
    scrim_range = strategy.get("scrim_range") or [0, 0, 0, 0]
    defaults = strategy.get("overlay_default",
                            {"top": .22, "mid": .08, "lower": .12, "bottom": .38})

    # 测光：文字不压图的模板也测，只是不用于任何处理（便于报告与选图参考）
    measured = measure_brightness(bg, text_bands) if bg else {}

    if needs_overlay or needs_scrim or needs_dof:
        forced_tier = force_tier or sample.get("tier")
        if forced_tier in ("A", "B", "C"):
            tier, tier_reasons = forced_tier, [f"手动指定 {forced_tier} 档"]
        else:
            tier, tier_reasons = classify_tier(measured)
        # 不随档位缩放的模板固定按 A 档处理（避免 notion/hbr 被无谓地加重）
        if not tier_scaling:
            tier_for_params = "A"
        else:
            tier_for_params = tier
    else:
        tier, tier_reasons = "—", ["该模板文字不压图，无需分档"]
        tier_for_params = "A"
    e["TIER"] = tier

    # 遮罩：显式声明 > 自动测光（按档位封顶）
    if needs_overlay:
        explicit = sample.get("overlay_explicit")
        if explicit and isinstance(explicit, dict):
            overlay = {k: float(explicit.get(k, defaults[k])) for k in defaults}
        else:
            overlay = compute_overlay(measured, defaults, tier_for_params)
    else:
        overlay = {k: 0.0 for k in defaults}

    e["OVERLAY_TOP"] = f"{overlay['top']:.3f}"
    e["OVERLAY_MID"] = f"{overlay['mid']:.3f}"
    e["OVERLAY_LOWER"] = f"{overlay['lower']:.3f}"
    e["OVERLAY_BOTTOM"] = f"{overlay['bottom']:.3f}"

    # 景深（仅 dune；强度随档位递增）
    e.update(build_dof_gradients(
        sample.get("depth_of_field", {}) if needs_dof else {"enabled": False},
        tier_for_params,
    ))

    # 文字块局部渐变压暗（强度按文字条带实测，三档只决定上限）
    scrim = compute_scrim(measured, tier_for_params) if needs_scrim else 0.0
    e["SCRIM_ALPHA"] = f"{scrim:.3f}"
    e["SCRIM_R1"] = f"{scrim_range[0] * 100:.1f}"
    e["SCRIM_R2"] = f"{scrim_range[1] * 100:.1f}"
    e["SCRIM_R3"] = f"{scrim_range[2] * 100:.1f}"
    e["SCRIM_R4"] = f"{scrim_range[3] * 100:.1f}"

    e["_measured"] = measured
    e["_overlay"] = overlay
    e["_tier"] = tier
    e["_tier_reasons"] = tier_reasons
    e["_scrim"] = scrim
    e["_template_id"] = template_meta["id"]
    return e


# ---------------------------------------------------------------- 主流程

def _arg(args: list, name: str, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return default


def main() -> int:
    args = sys.argv[1:]

    if "--list" in args:
        print("可用行业包:")
        for i in cfg.list_industries():
            ind = cfg.load_industry(i)
            print(f"  {i:16} {ind.get('name', '')} — {ind.get('description', '')}")
        print("\n可用结构模板:")
        for t in cfg.list_templates():
            meta = cfg.load_template(t)
            strategy = meta.get("image_strategy", {})
            mark = " (默认)" if t == cfg.default_template_id() else ""
            needs = []
            if strategy.get("needs_overlay"):
                needs.append("遮罩")
            if strategy.get("needs_scrim"):
                needs.append("scrim")
            if strategy.get("needs_depth_of_field"):
                needs.append("虚化")
            need_txt = "+".join(needs) if needs else "无（文字不压图）"
            print(f"  {t:10} {meta.get('name', t)}{mark}")
            print(f"             图片处理: {need_txt}")
            print(f"             {meta.get('description', '')}")
            print(f"             适合: {meta.get('best_for', '')}")
        return 0

    if not SAMPLES.exists():
        print(f"✖ 内容存档不存在: {SAMPLES}")
        print("  可复制 content/samples.example.json 为 content/samples.json 后编辑")
        return 1

    # 配置
    brand, brand_path = cfg.load_brand()
    tagline_cfg = cfg.load_tagline()
    tagline = tagline_cfg.get("current", "")
    style_rules = tagline_cfg.get("style_rules", []) or []

    samples_data = json.loads(SAMPLES.read_text(encoding="utf-8"))
    samples = samples_data.get("samples", [])

    industry_id = _arg(args, "--industry") or samples_data.get("_meta", {}).get("industry", "new-energy")
    try:
        industry = cfg.load_industry(industry_id)
    except FileNotFoundError as ex:
        print(f"✖ {ex}")
        return 1

    output_dir = Path(_arg(args, "--output") or DEFAULT_OUTPUT)
    template_override = _arg(args, "--template")

    print("配置:")
    print(f"  品牌   {brand.get('display', '(未设置)')}  ← {brand_path}")
    print(f"  行业   {industry.get('name', industry_id)}")
    print(f"  宣传语 {tagline or '(未设置)'}")
    print(f"  模板   {template_override or f'(默认 {cfg.default_template_id()})'}")
    for line in cfg.logo_report(brand):
        print(f"  {line}")
    print(f"  输出   {output_dir}")
    print()

    # 校验
    bg_exists = {s.get("id"): find_bg(s.get("bg_image", "")) is not None for s in samples}
    issues = val.validate_all(samples, industry, tagline, style_rules, bg_exists)
    errors, warnings = val.split(issues)

    print("校验:")
    if errors:
        for i in errors:
            print(i)
    if warnings:
        for i in warnings:
            print(i)
    if not issues:
        print("  无问题 ✓")
    print(f"  → {len(errors)} 个阻断项，{len(warnings)} 个提示项")
    print()

    if "--check-only" in args:
        return 1 if errors else 0
    if errors:
        print("✖ 存在阻断项，未渲染。修复后重试。")
        return 1

    # 渲染
    output_dir.mkdir(parents=True, exist_ok=True)

    target_ids = [a for a in args if not a.startswith("-")]
    # 过滤掉 --xxx 后面的值
    for flag in ("--industry", "--output", "--tier", "--suffix", "--template"):
        if flag in args:
            i = args.index(flag)
            if i + 1 < len(args) and args[i + 1] in target_ids:
                target_ids.remove(args[i + 1])
    target_ids = target_ids or [s["id"] for s in samples]

    force_tier = _arg(args, "--tier")
    if force_tier and force_tier not in ("A", "B", "C"):
        print(f"✖ --tier 只接受 A / B / C，收到: {force_tier}")
        return 1
    suffix = _arg(args, "--suffix", "")

    # 模板解析与缓存
    template_cache: dict[str, tuple[str, dict]] = {}
    try:
        for sample in samples:
            if sample.get("id") in target_ids:
                tid = cfg.resolve_template(sample, template_override)
                if tid not in template_cache:
                    template_cache[tid] = (
                        cfg.template_path(tid).read_text(encoding="utf-8"),
                        cfg.load_template(tid),
                    )
    except FileNotFoundError as ex:
        print(f"✖ {ex}")
        return 1

    rendered = 0
    for sample in samples:
        sid = sample.get("id")
        if sid not in target_ids:
            continue

        template_id = cfg.resolve_template(sample, template_override)
        template, template_meta = template_cache[template_id]

        e = enrich(sample, brand, template_meta, tagline, output_dir, force_tier)
        m = e.get("_measured")
        strategy = template_meta.get("image_strategy", {})
        if m:
            print(f"  · {sid} 模板={template_id} 测光 top={m['top']:.0f} mid={m['mid']:.0f} "
                  f"lower={m['lower']:.0f} bottom={m['bottom']:.0f} "
                  f"(mean={m['mean']:.0f} std={m['std']:.0f})")
            if not strategy.get("needs_overlay"):
                print("    → 文字不压图，无需遮罩/scrim/虚化")
            else:
                band_txt = f"  文字条带 p80={m.get('band_max', 0):.0f}" if "band_max" in m else ""
                print(f"    → {e['_tier']} 档  遮罩 top={e['_overlay']['top']:.2f} "
                      f"mid={e['_overlay']['mid']:.2f} lower={e['_overlay']['lower']:.2f} "
                      f"bottom={e['_overlay']['bottom']:.2f}  scrim={e['_scrim']:.2f}{band_txt}")
                for r in e["_tier_reasons"]:
                    print(f"      · {r}")
                if max(e["_overlay"].values()) >= OVERLAY_MAX:
                    print(f"    ⚠ 遮罩已推到上限 {OVERLAY_MAX}，这张图本身偏亮，建议换图")

        html = render_card(template, e)
        leftover = sorted(set(re.findall(r"\{\{[A-Z0-9_]+\}\}", html)))
        if leftover:
            print(f"    ⚠ 残留占位符: {leftover}")
        stem = f"{sid}{suffix}"
        html_path = output_dir / f"{stem}.html"
        png_path = output_dir / f"{stem}.png"
        html_path.write_text(html, encoding="utf-8")
        print(f"  ✔ HTML {html_path.name}")

        try:
            if chrome_lib.screenshot(html_path, png_path):
                print(f"  ✔ PNG  {png_path.name} ({png_path.stat().st_size // 1024}KB)")
            else:
                print(f"  ⚠ PNG 截图失败: {png_path.name}")
        except RuntimeError as ex:
            print(f"  ⚠ {ex}")
        rendered += 1

    print(f"\n完成，共渲染 {rendered} 张。输出目录: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
