#!/usr/bin/env python3
"""首次使用引导：5 个问题生成品牌配置。

写入 ~/.workbuddy/brand-cards/brand.json
（brand-daily-card 与 brand-recruit-poster 共用，配一次两边生效）

用法:
  python3 scripts/init.py              # 交互式
  python3 scripts/init.py --show       # 只看当前配置
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import config as cfg  # noqa: E402

OUT = cfg.SHARED_BRAND_PATH


def ask(prompt: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    try:
        v = input(f"{prompt}{hint}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。")
        sys.exit(130)
    return v or default


def choose(prompt: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{prompt}")
    for i, (key, desc) in enumerate(options, 1):
        mark = " (默认)" if i - 1 == default_idx else ""
        print(f"  {i}. {key} — {desc}{mark}")
    while True:
        raw = ask("选择序号", str(default_idx + 1))
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print("  请输入有效序号")


def show() -> int:
    brand, path = cfg.load_brand()
    if not path:
        print("尚未配置。运行 python3 scripts/init.py 开始。")
        return 0
    print(f"配置文件: {path}\n")
    print(f"机构名   {brand.get('display', '(未设置)')}")
    print(f"副标     {brand.get('sub', '(未设置)')}")
    for line in cfg.logo_report(brand):
        print(line)
    contact = brand.get("contact", {})
    qr = contact.get("qr", {})
    print(f"二维码   {'启用 ' + qr.get('path', '') if qr.get('enabled') else '未启用（文本联系方式）'}")
    for item in contact.get("items", []):
        print(f"         {item.get('label', '')} {item.get('value', '')}")
    print(f"署名     {brand.get('signature', '(无)')}")
    print(f"模板     {brand.get('template', '(未设置，用全局默认 ' + cfg.default_template_id() + ')')}")
    tag = cfg.load_tagline()
    print(f"宣传语   {tag.get('current', '(未设置)')}")
    rules = tag.get("style_rules", []) or []
    print(f"已确认风格规则 {len(rules)} 条")
    for r in rules:
        print(f"         {r.get('date', '')} {r.get('rule', '')}")
    return 0


def main() -> int:
    if "--show" in sys.argv:
        return show()

    print("=" * 52)
    print("  企业品牌日签 · 首次配置（5 个问题）")
    print("=" * 52)

    if OUT.exists():
        print(f"\n⚠ 已存在配置: {OUT}")
        if ask("覆盖？输入 y 继续，其他键取消", "n").lower() != "y":
            print("已取消。")
            return 0

    # 1 机构名
    print("\n【1/5】机构名称")
    name_zh = ask("中文名", "示例机构")
    name_en = ask("英文名（可留空）", "")
    display = f"{name_zh} · {name_en}" if name_en else name_zh
    sub = ask("副标（一行定位，英文或中文，可留空）", "")

    # 2 logo
    mode = choose("【2/5】logo", [
        ("monogram", "没有 logo，用机构名首字生成徽章"),
        ("image", "我有 logo 图片"),
        ("text", "不要徽章，只显示机构名"),
    ])
    logo = {"mode": mode, "path": "", "monogram": ""}
    if mode == "image":
        logo["path"] = ask("logo 图片路径（PNG / SVG / JPG / WebP，透明底 PNG 最佳）",
                           "assets/logo.png")
        print("  提示：logo 会等比缩放进模板槽位，不裁切、不拉伸、不加圆角。")
        print("       方形、圆形、横版、竖版 logo 都可以直接用。")
    elif mode == "monogram":
        logo["monogram"] = ask("徽章上显示的单字", name_zh[:1])

    # 3 二维码 / 联系方式
    qr_mode = choose("【3/5】联系方式", [
        ("text", "不放二维码，只显示文本联系方式"),
        ("qr", "我有二维码图片"),
    ])
    caption = ask("联系方式上方的小字（可留空）", "扫码 · 每日一签")
    qr = {"enabled": qr_mode == "qr", "path": ""}
    if qr["enabled"]:
        qr["path"] = ask("二维码图片路径（相对 skill 根目录）", "assets/qr.png")

    items = []
    print("\n  文本联系方式（留空结束）")
    while True:
        value = ask("  联系方式内容（如微信号 / 电话 / 邮箱）", "")
        if not value:
            break
        label = ask("  标签（可留空，如 微信 / 电话）", "")
        items.append({"type": "other", "label": label, "value": value})
    if not items:
        items = [{"type": "other", "label": "", "value": "your-contact"}]

    # 4 行业
    industries = cfg.list_industries()
    ind_options = []
    for i in industries:
        ind = cfg.load_industry(i)
        ind_options.append((i, f"{ind.get('name', i)} — {ind.get('description', '')}"))
    industry_id = choose("【4/5】所属行业（决定标签池、场景词、背景图风格）", ind_options)

    # 5 结构模板
    templates = cfg.list_templates()
    tpl_options = []
    for t in templates:
        meta = cfg.load_template(t)
        tpl_options.append((t, f"{meta.get('name', t)} — {meta.get('description', '')}"))
    template_id = choose("【5/5】结构模板（决定版式，配色随模板绑定）", tpl_options,
                         default_idx=templates.index(cfg.default_template_id())
                         if cfg.default_template_id() in templates else 0)

    tagline = ask("\n宣传语（10-16 字最佳，硬上限 18）", "")

    signature = ask("署名（可留空）", "")

    data = {
        "_meta": {
            "description": "品牌配置（由 scripts/init.py 生成）",
            "created": date.today().isoformat(),
            "shared_with": ["brand-daily-card", "brand-recruit-poster"],
        },
        "brand": {
            "name_zh": name_zh,
            "name_en": name_en,
            "display": display,
            "sub": sub,
            "logo": logo,
            "contact": {"caption": caption, "qr": qr, "items": items},
            "signature": signature,
            "template": template_id,
        },
        "industry": industry_id,
        "tagline": {"current": tagline, "style_rules": [], "history": []},
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n✔ 配置已写入: {OUT}")
    print("\n下一步：")
    print("  1. 把行业写进内容存档的 _meta.industry（或渲染时加 --industry）")
    print("  2. 运行 python3 scripts/generate.py --check-only 校验")
    print("  3. 运行 python3 scripts/generate.py 出图")
    return 0


if __name__ == "__main__":
    sys.exit(main())
