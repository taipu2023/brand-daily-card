"""校验层。

强度分级（关键设计）：
  - 结构性问题（缺字段、图不存在、主题未知）      → error，始终阻断
  - 查重冲突（强调词/正文/标题/分类）              → error，始终阻断
  - 默认文案规则（字数、em-dash、禁用词）          → warning，只提示不阻断
  - 用户已确认的规则（brand.json tagline.style_rules）→ error，阻断

默认规则是建议，用户确认过的风格才是法律。
"""
from __future__ import annotations

from dataclasses import dataclass

# ------------------------------------------------------------ 默认规则表
# (字段, 建议下限, 建议上限, 硬上限, 说明)
LENGTH_RULES = [
    ("headline", 8, 12, 14, "大标题 120px 字号，920px 可用宽，约 7.6 字/行，两行设计"),
    ("headline_accent", 2, 3, 3, "金色高亮，超 3 字失去冲击力"),
    ("subtitle_en", 0, 70, 80, "32px 斜体，800px 宽，两行内"),
    ("body_zh", 20, 40, 40, "1-2 句，有画面感"),
    ("industry_tag", 0, 24, 28, "等宽 14px + 字距"),
    ("foot_tagline", 10, 16, 18, "底部左栏 560px / 20px，底部条只宜单行"),
]

REQUIRED_FIELDS = [
    "id", "date", "title", "date_meta", "category", "kicker",
    "headline_accent", "subtitle_en", "body_zh", "industry_tag", "bg_image",
]

# headline_prefix / headline_suffix 允许为空（标题可以只有强调词），
# 但 prefix+accent+suffix 拼起来不能为空

# 正文/标题里一律不用的字符
FORBIDDEN_CHARS = {"—": "em-dash（—），用中文冒号或句号代替"}

# 说教句式（默认规则，warning 级）
PREACHY_PATTERNS = ["你也要", "你应该", "你必须", "必须", "一定要"]


@dataclass
class Issue:
    level: str      # error | warning
    field: str
    message: str

    def __str__(self) -> str:
        mark = "✖" if self.level == "error" else "⚠"
        return f"  {mark} [{self.field}] {self.message}"


def _visible_len(text: str) -> int:
    """字数 = 去掉空白后的字符数"""
    return len("".join(str(text).split()))


def _headline_text(sample: dict) -> str:
    return (
        str(sample.get("headline_prefix", ""))
        + str(sample.get("headline_accent", ""))
        + str(sample.get("headline_suffix", ""))
    )


# ------------------------------------------------------------ 各项检查

def check_structure(sample: dict, bg_exists: bool) -> list[Issue]:
    issues = []
    for f in REQUIRED_FIELDS:
        if not str(sample.get(f, "")).strip():
            issues.append(Issue("error", f, "必填字段缺失"))
    if not _headline_text(sample).strip():
        issues.append(Issue("error", "headline", "大标题为空（prefix + accent + suffix 拼接后为空）"))
    if not bg_exists:
        issues.append(Issue("error", "bg_image", f"背景图文件不存在: {sample.get('bg_image', '(空)')}"))
    return issues


def check_lengths(sample: dict, tagline: str) -> list[Issue]:
    """默认字数规则 → warning"""
    issues = []
    values = dict(sample)
    values["headline"] = _headline_text(sample)
    values["foot_tagline"] = tagline

    for field, lo, hi, hard, why in LENGTH_RULES:
        text = values.get(field, "")
        if not str(text).strip():
            continue
        n = _visible_len(text)
        if n > hard:
            issues.append(Issue("warning", field, f"{n} 字，超硬上限 {hard}（{why}）"))
        elif n > hi:
            issues.append(Issue("warning", field, f"{n} 字，超建议上限 {hi}（{why}）"))
        elif n < lo:
            issues.append(Issue("warning", field, f"{n} 字，低于建议下限 {lo}（{why}）"))
    return issues


def check_content_rules(sample: dict, industry: dict) -> list[Issue]:
    """禁用字符、说教句式 → warning"""
    issues = []
    for field in ("body_zh", "headline_prefix", "headline_accent",
                  "headline_suffix", "subtitle_en", "title"):
        text = str(sample.get(field, ""))
        for ch, why in FORBIDDEN_CHARS.items():
            if ch in text:
                issues.append(Issue("warning", field, f"含禁用字符 {ch}：{why}"))

    body = str(sample.get("body_zh", ""))
    for p in PREACHY_PATTERNS:
        if p in body:
            issues.append(Issue("warning", "body_zh", f"说教句式「{p}」，改用陈述句"))

    for word in industry.get("forbidden", []):
        # 行业禁用词表里是描述性条目，只做提示，不做字面匹配
        if word and word in body:
            issues.append(Issue("warning", "body_zh", f"命中行业禁用项「{word}」"))
    return issues


def check_user_rules(sample: dict, tagline: str, style_rules: list) -> list[Issue]:
    """用户已确认的规则 → error。

    style_rules 里只有带 constraints 的条目能做程序化校验；
    纯文字规则由 AI 在生成时遵守。
    """
    issues = []
    values = dict(sample)
    values["headline"] = _headline_text(sample)
    values["foot_tagline"] = tagline
    # 别名：style_rules 里习惯写 tagline_max / tagline_min，
    # 不加这个别名的话用户确认过的宣传语约束会被静默跳过。
    values["tagline"] = tagline

    for rule in style_rules or []:
        constraints = rule.get("constraints") or {}
        for key, limit in constraints.items():
            # 形如 tagline_max / body_zh_min
            if "_" not in key:
                continue
            field, kind = key.rsplit("_", 1)
            text = values.get(field, "")
            if not str(text).strip():
                continue
            n = _visible_len(text)
            if kind == "max" and n > limit:
                issues.append(Issue("error", field,
                                    f"{n} 字，超出你确认过的上限 {limit}（{rule.get('rule', '')}）"))
            elif kind == "min" and n < limit:
                issues.append(Issue("error", field,
                                    f"{n} 字，低于你确认过的下限 {limit}（{rule.get('rule', '')}）"))
    return issues


def check_duplicates(samples: list) -> list[Issue]:
    """三项查重（强调词 / 正文 / 标题）→ error。

    category 不在此列：只有 10 个分类，日更 10 天必然用完，
    正确约束是「不相邻重复」，见 check_category_rotation。
    """
    issues = []
    seen = {"headline_accent": {}, "body_zh": {}, "title": {}}
    labels = {
        "headline_accent": "强调词",
        "body_zh": "正文",
        "title": "页面标题",
    }
    for s in samples:
        sid = s.get("id", "?")
        for field, table in seen.items():
            val = str(s.get(field, "")).strip()
            if not val:
                continue
            if val in table:
                issues.append(Issue("error", field,
                                    f"{labels[field]}「{val}」重复：{table[val]} 与 {sid}"))
            else:
                table[val] = sid
    return issues


def check_category_rotation(samples: list) -> list[Issue]:
    """分类：相邻两期相同 → error；非相邻重复 → warning（提示而已）"""
    issues = []
    ordered = sorted(
        (s for s in samples if s.get("date") and s.get("category")),
        key=lambda s: s["date"],
    )
    for prev, cur in zip(ordered, ordered[1:]):
        if prev["category"] == cur["category"]:
            issues.append(Issue(
                "error", "category",
                f"与前一期（{prev['id']}）分类相同「{cur['category']}」，需换分类",
            ))
    return issues


def check_tag_rotation(samples: list) -> list[Issue]:
    """行业标签不应连续两天相同 → warning"""
    issues = []
    ordered = sorted(
        (s for s in samples if s.get("date") and s.get("industry_tag")),
        key=lambda s: s["date"],
    )
    for prev, cur in zip(ordered, ordered[1:]):
        if prev["industry_tag"] == cur["industry_tag"]:
            issues.append(Issue(
                "warning", "industry_tag",
                f"与前一期（{prev['id']}）标签相同，建议轮换",
            ))
    return issues


# ------------------------------------------------------------ 汇总

def validate_all(samples: list, industry: dict, tagline: str,
                 style_rules: list, bg_exists_map: dict) -> list[Issue]:
    issues: list[Issue] = []
    issues += check_duplicates(samples)
    issues += check_category_rotation(samples)
    issues += check_tag_rotation(samples)
    for s in samples:
        issues += check_structure(s, bg_exists_map.get(s.get("id"), False))
        issues += check_lengths(s, tagline)
        issues += check_content_rules(s, industry)
        issues += check_user_rules(s, tagline, style_rules)
    return issues


def split(issues: list[Issue]) -> tuple[list[Issue], list[Issue]]:
    errors = [i for i in issues if i.level == "error"]
    warnings = [i for i in issues if i.level == "warning"]
    return errors, warnings
