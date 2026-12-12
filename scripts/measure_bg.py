#!/usr/bin/env python3
"""背景图测光工具。

选图时用：下载候选图后跑一遍，看是否满足选图规范。
（references/bg-image-selector.md 引用本脚本）

用法:
  python3 scripts/measure_bg.py path/to/image.jpg
  python3 scripts/measure_bg.py output/bg-*.jpg
  python3 scripts/measure_bg.py --json path/to/image.jpg
  python3 scripts/measure_bg.py --template claude img.jpg   # 按模板策略测

判读标准:
  整图 mean 50-110（优先 60-95），std ≤ 60（优先 ≤ 40）
  top < 150，mid/lower/bottom < 130  → 粗分区合格
  文字条带 p80 ≤ 125                 → 不需要 scrim

分档（不是"能不能用"，而是"要花多少代价"）:
  A 档  干净暗调   → 三层虚化 + 模板默认遮罩
  B 档  局部偏亮   → 虚化加强 + 文字块局部渐变压暗 (scrim)
  C 档  过亮/杂乱  → 虚化最强 + 强 scrim + 顶底窄条遮罩放宽

  C 档且 scrim 顶到 0.70 上限 → 换图，或改用 claude 模板（文字不压图，不吃亮度）。

注意：claude 模板文字全部落在纸面，任何亮度的图片都能用——
      测光对它是参考信息，不构成约束。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate import (  # noqa: E402
    BRIGHTNESS_THRESHOLD_MID,
    BRIGHTNESS_THRESHOLD_TOP,
    OVERLAY_MAX,
    SCRIM_TRIGGER,
    classify_tier,
    compute_overlay,
    compute_scrim,
    measure_brightness,
)
from lib import config as cfg  # noqa: E402

DEFAULT_OVERLAY = {"top": 0.22, "mid": 0.08, "lower": 0.12, "bottom": 0.38}

THRESHOLDS = {
    "top": BRIGHTNESS_THRESHOLD_TOP,
    "mid": BRIGHTNESS_THRESHOLD_MID,
    "lower": BRIGHTNESS_THRESHOLD_MID,
    "bottom": BRIGHTNESS_THRESHOLD_MID,
}


def judge(m: dict, overlay: dict, tier: str, scrim: float,
          strategy: dict | None = None) -> tuple[str, list[str]]:
    """返回 (结论, 原因列表)

    分档不是"能不能用"，而是"要花多少代价"：
      A 档 = 几乎不用处理；B 档 = 要叠 scrim；C 档 = 要强 scrim + 顶底压暗
    """
    strategy = strategy or {}
    if not strategy.get("needs_overlay", True):
        return "✅ 任意亮度可用", ["该模板文字不压图，测光不构成约束"]

    reasons = []
    if m["mean"] > 130:
        reasons.append(f"整图过亮 mean={m['mean']:.0f} > 130")
    elif m["mean"] < 30:
        reasons.append(f"整图过暗 mean={m['mean']:.0f} < 30")

    for region, th in THRESHOLDS.items():
        if m[region] > th:
            reasons.append(f"{region} 区亮度 {m[region]:.0f} > {th}")

    if m.get("band_max", 0) > SCRIM_TRIGGER:
        reasons.append(f"文字条带 p80 亮度 {m['band_max']:.0f} > {SCRIM_TRIGGER}（需 scrim）")

    if tier == "C" and scrim >= 0.7:
        return "❌ 换图或改用 claude", reasons + [
            f"C 档且 scrim 已达上限 {scrim:.2f}，图本身不行"
        ]
    if tier == "A":
        return "✅ 直接用", reasons
    if tier == "B":
        return "⚠ 靠 scrim 可用", reasons
    return "⚠ C 档 · 强处理", reasons


def main() -> int:
    argv = sys.argv[1:]
    template_id = None
    if "--template" in argv:
        i = argv.index("--template")
        template_id = argv[i + 1] if i + 1 < len(argv) else None
        del argv[i:i + 2]

    args = [a for a in argv if not a.startswith("-")]
    as_json = "--json" in argv

    if not args:
        print(__doc__)
        return 1

    try:
        import PIL  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        print("✖ 需要 Pillow 与 numpy：")
        print("  pip install pillow numpy")
        return 1

    try:
        meta = cfg.load_template(template_id or cfg.default_template_id())
    except FileNotFoundError as ex:
        print(f"✖ {ex}")
        return 1
    strategy = meta.get("image_strategy", {})
    text_bands = strategy.get("text_bands") or None
    defaults = strategy.get("overlay_default", DEFAULT_OVERLAY)

    results = []
    for arg in args:
        p = Path(arg)
        if not p.exists():
            print(f"✖ 文件不存在: {p}")
            continue
        m = measure_brightness(p, text_bands)
        if not m:
            print(f"✖ 无法读取: {p}")
            continue
        tier, tier_reasons = classify_tier(m)
        overlay = compute_overlay(m, defaults, tier) if strategy.get("needs_overlay") else dict(defaults)
        scrim = compute_scrim(m, tier) if strategy.get("needs_scrim") else 0.0
        verdict, reasons = judge(m, overlay, tier, scrim, strategy)
        results.append({"file": str(p), "template": meta["id"], "brightness": m,
                        "tier": tier, "tier_reasons": tier_reasons, "overlay": overlay,
                        "scrim": scrim, "verdict": verdict, "reasons": reasons})

        if not as_json:
            print(f"\n{p.name}   [模板 {meta['id']}]")
            print(f"  mean={m['mean']:.0f}  std={m['std']:.0f}"
                  + (f"  文字条带 p80={m['band_max']:.0f}" if "band_max" in m else ""))
            print(f"  top={m['top']:.0f}  mid={m['mid']:.0f}  "
                  f"lower={m['lower']:.0f}  bottom={m['bottom']:.0f}")
            if strategy.get("needs_overlay"):
                print(f"  → {tier} 档   scrim={scrim:.2f}")
                for r in tier_reasons:
                    print(f"    · {r}")
                print(f"  遮罩 top={overlay['top']:.2f} mid={overlay['mid']:.2f} "
                      f"lower={overlay['lower']:.2f} bottom={overlay['bottom']:.2f}")
            print(f"  {verdict}")
            for r in reasons:
                print(f"    - {r}")

    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
