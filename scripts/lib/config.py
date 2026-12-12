"""配置加载与 HTML 区块构建。

配置查找顺序（brand.json）：
  1. 环境变量 BRAND_CONFIG
  2. ~/.workbuddy/brand-cards/brand.json   ← 与 brand-recruit-poster 共用
  3. <skill>/config/brand.json
  4. <skill>/config/brand.example.json     ← 兜底示例

结构模板固定在 skill 内：config/templates.json + assets/templates/*.html
行业包固定在 skill 内：config/industries/*.json

【已废弃】config/themes/*.json —— 配色已绑定到各结构模板的 CSS 变量里，
渲染不再读取主题文件。目录保留仅供历史参考。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = ROOT / "config"
SHARED_BRAND_PATH = Path.home() / ".workbuddy" / "brand-cards" / "brand.json"
TEMPLATES_CONFIG = CONFIG_DIR / "templates.json"


# ---------------------------------------------------------------- 读取

def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def find_brand_config() -> Path | None:
    """按优先级查找品牌配置文件。"""
    env = os.environ.get("BRAND_CONFIG")
    if env and Path(env).exists():
        return Path(env)
    for p in (SHARED_BRAND_PATH, CONFIG_DIR / "brand.json", CONFIG_DIR / "brand.example.json"):
        if p.exists():
            return p
    return None


def load_brand() -> tuple[dict, Path | None]:
    """返回 (brand 配置的 brand 段, 实际使用的配置文件路径)。"""
    path = find_brand_config()
    if not path:
        return {}, None
    data = _read_json(path)
    return data.get("brand", {}), path


def load_tagline() -> dict:
    """返回 tagline 段（含 current / style_rules / history）。"""
    path = find_brand_config()
    if not path:
        return {}
    return _read_json(path).get("tagline", {})


def list_industries() -> list[str]:
    return sorted(p.stem for p in (CONFIG_DIR / "industries").glob("*.json"))


# ---------------------------------------------------------------- 结构模板

def load_templates_config() -> dict:
    """读取 config/templates.json 全文。"""
    return _read_json(TEMPLATES_CONFIG)


def list_templates() -> list[str]:
    return sorted(load_templates_config().get("templates", {}))


def load_template(template_id: str) -> dict:
    """返回单套模板的元数据（含 image_strategy）。"""
    cfg = load_templates_config()
    templates = cfg.get("templates", {})
    if template_id not in templates:
        raise FileNotFoundError(
            f"模板不存在: {template_id}\n可用: {', '.join(sorted(templates))}"
        )
    meta = dict(templates[template_id])
    meta["id"] = template_id
    return meta


def template_path(template_id: str) -> Path:
    """返回模板 HTML 的绝对路径。"""
    return ROOT / load_template(template_id)["file"]


def default_template_id() -> str:
    return load_templates_config().get("default", "dune")


def resolve_template(sample: dict, override: str | None = None) -> str:
    """模板优先级：命令行 --template > 单条 sample 的 template 字段 > 全局默认。

    不再从 brand.json / 行业包读取——配色与结构绑定后，模板选择是内容决策
    而不是品牌配置，用户在对话里指定即可。
    """
    for candidate in (override, sample.get("template")):
        if not candidate:
            continue
        if candidate not in load_templates_config().get("templates", {}):
            raise FileNotFoundError(
                f"模板不存在: {candidate}\n可用: {', '.join(list_templates())}"
            )
        if not template_path(candidate).exists():
            raise FileNotFoundError(f"模板文件缺失: {template_path(candidate)}")
        return candidate
    return default_template_id()


# ---------------------------------------------------------------- 【已废弃】主题

def list_themes() -> list[str]:
    """【已废弃】配色主题已绑定到结构模板，保留仅供历史参考。"""
    return sorted(p.stem for p in (CONFIG_DIR / "themes").glob("*.json"))


def load_theme(theme_id: str) -> dict:
    """【已废弃】渲染不再读取主题文件。"""
    p = CONFIG_DIR / "themes" / f"{theme_id}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"主题不存在: {theme_id}\n可用: {', '.join(list_themes())}"
        )
    return _read_json(p)


def resolve_theme(brand: dict, industry: dict, sample: dict) -> str:
    """【已废弃】见 resolve_template()。"""
    for candidate in (
        sample.get("theme"),
        brand.get("theme"),
        industry.get("default_theme"),
        "dune",
    ):
        if candidate and (CONFIG_DIR / "themes" / f"{candidate}.json").exists():
            return candidate
    return "dune"


def load_industry(industry_id: str) -> dict:
    p = CONFIG_DIR / "industries" / f"{industry_id}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"行业包不存在: {industry_id}\n可用: {', '.join(list_industries())}"
        )
    return _read_json(p)


# ---------------------------------------------------------------- 转换

def hex_to_rgb(hex_color: str) -> str:
    """#1f1a14 -> '31,26,20'"""
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"


def theme_placeholders(theme: dict) -> dict:
    """把主题 JSON 转成模板占位符。"""
    c = theme["colors"]
    return {
        "THEME_ID": theme["id"],
        "THEME_ACCENT": c["accent"],
        "THEME_ACCENT_SOFT": c["accent_soft"],
        "THEME_PAPER": c["paper"],
        "THEME_PAPER_2": c["paper_2"],
        "THEME_INK": c["ink"],
        "THEME_INK_RGB": hex_to_rgb(c["ink"]),
        "THEME_MUTED": c["muted"],
        "THEME_OVERLAY_RGB": c["overlay_rgb"],
        "THEME_TEXT_ON_IMAGE": c["text_on_image"],
        "THEME_TEXT_ON_IMAGE_SOFT": c["text_on_image_soft"],
        "THEME_TEXT_ON_IMAGE_FAINT": c["text_on_image_faint"],
    }


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _resolve_asset(path: str) -> str:
    """把配置里的相对路径转成绝对路径，模板渲染时需要。

    共享配置意味着同一份 brand.json 被两个 skill 读，所以按顺序尝试：
      1. 绝对路径
      2. <skill>/<path>
      3. ~/.workbuddy/brand-cards/<path>   ← 共享目录，适合放 logo / 二维码
    都不存在时返回 <skill>/<path>，让浏览器报出可读的错误。
    """
    if not path:
        return ""
    p = Path(path)
    if p.is_absolute():
        return str(p)
    for base in (ROOT, SHARED_BRAND_PATH.parent):
        cand = (base / p).resolve()
        if cand.exists():
            return str(cand)
    return str((ROOT / p).resolve())


# ---------------------------------------------------------------- logo
#
# 最简实现：模板给 logo 留一个固定槽位，CSS 只管三件事——
#   1. 最大尺寸（max-width / max-height），不放大
#   2. 不拉伸、不裁切：width/height 留 auto，由浏览器按原图比例算
#   3. 与文字对齐：.brand 用 flex + align-items:center，logo 与文字块垂直居中
#
# 不读图片尺寸、不判断形状、不加圆角、不做 object-fit:cover。
# 任何比例的 logo（方 / 圆 / 横版 / 竖版）都原样等比缩放显示。

LOGO_DEFAULT_MAX_WIDTH = 200   # 横版 logo 的默认限宽（px）


def build_logo_block(brand: dict) -> str:
    """三种模式：image / monogram / text。

    image 模式只输出一个 <img class="brand-logo">，尺寸与对齐全部交给模板 CSS。
    需要突破模板默认槽位时，用 logo.max_width / logo.max_height 覆盖。
    """
    logo = brand.get("logo", {}) or {}
    mode = logo.get("mode", "monogram")
    alt = _esc(brand.get("name_zh", ""))

    if mode == "image":
        path = logo.get("path", "")
        if not path:
            raise ValueError("logo.mode=image 时必须填写 logo.path")
        decls = []
        if logo.get("max_width"):
            decls.append(f"max-width:{int(logo['max_width'])}px")
        if logo.get("max_height"):
            decls.append(f"max-height:{int(logo['max_height'])}px")
        style = f' style="{";".join(decls)}"' if decls else ""
        return f'<img class="brand-logo" src="{_esc(_resolve_asset(path))}" alt="{alt}"{style}>'

    if mode == "monogram":
        ch = _esc(logo.get("monogram") or (brand.get("name_zh", "") or "·")[:1])
        return f'<span class="brand-monogram">{ch}</span>'

    return ""


def logo_report(brand: dict) -> list[str]:
    """给 CLI 打印的人话说明（init.py --show / 渲染前提示用）。"""
    logo = brand.get("logo", {}) or {}
    mode = logo.get("mode", "monogram")

    if mode == "text":
        return ["logo  纯文字，不显示徽章"]
    if mode == "monogram":
        ch = logo.get("monogram") or (brand.get("name_zh", "") or "·")[:1]
        return [f"logo  首字徽章「{ch}」"]

    path = logo.get("path", "")
    if not path:
        return ["⚠ logo  mode=image 但未填 path"]
    resolved = _resolve_asset(path)
    if not Path(resolved).exists():
        return [f"⚠ logo  文件不存在: {resolved}",
                "        检查 logo.path，或把图片放到 ~/.workbuddy/brand-cards/"]
    return [f"logo  图片 {Path(resolved).name}（等比缩放，不裁切）"]


def build_contact_block(brand: dict) -> str:
    """二维码可选；无二维码时降级为纯文本联系方式。"""
    contact = brand.get("contact", {}) or {}
    qr = contact.get("qr", {}) or {}
    items = contact.get("items", []) or []
    caption = contact.get("caption", "")

    parts = ['<div class="foot-right">']

    if qr.get("enabled"):
        path = qr.get("path", "")
        if not path:
            raise ValueError("contact.qr.enabled=true 时必须填写 contact.qr.path")
        parts.append(f'<img class="foot-qr" src="{_esc(_resolve_asset(path))}" alt="二维码">')

    parts.append('<div class="foot-contact">')
    if caption:
        parts.append(f"<div>{_esc(caption)}</div>")
    for item in items:
        label = (item.get("label") or "").strip()
        value = (item.get("value") or "").strip()
        if not value:
            continue
        text = f"{label} {value}" if label else value
        parts.append(f'<div class="value">{_esc(text)}</div>')
    parts.append("</div>")
    parts.append("</div>")

    return "".join(parts)
