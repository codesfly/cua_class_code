"""口播合规红线、文风句式检查与 TTS 读音转写脚本（第 1 周第 06 节产线零件）。

用途：
1. 读取从候选池导出的 topic.md（绑定选题 ID 与标题）；
2. 对口播稿依次执行：
   - 平台红线检查：无证涉医词、绝对化极限词、站外导流词（微信/粉丝群/私信报价/外链）；
   - 去 AI 词表与句式检查：禁用营销词、报幕词、连续对仗句、过多自问自答；
   - 入口宽度（EW）初检：标题 <= 30 字、前四字不含标准编号代码；
3. 合规放行时，将斜杠/小数单位与标准编号（如 0.80 g/100mL、GB/T 18186-2025）转写为 TTS 中文读法并写入 --tts-out，
   写出 status="verified" 回执 JSON；拦截失败时拒绝写出 --tts-out，写出 status="blocked" 回执 JSON 并退出码 2。

用法：
    python lessons/W03/publish_check.py --topic outputs/v/topic.md --mode pass \
        --receipt evidence/artifacts/week1/script_gate.json --tts-out outputs/v/script.tts.txt
    python lessons/W03/publish_check.py --topic outputs/v/topic.md --mode redline \
        --receipt evidence/artifacts/week1/redline_block.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

MEDICAL_REDLINES = ("祛湿", "排毒", "降三高", "护肝养胃", "包治", "根治", "防癌", "抗癌", "补气血")
EXTREME_REDLINES = ("全网最安全", "全网最低", "绝对零析出", "永久不生锈", "第一神器", "100%有效")
DIVERSION_REDLINES = ("加微信", "加我微信", "微信号", "放粉丝群", "进粉丝群", "私信报价", "私信我领", "搜微信公众号")
AI_MARKETING_BANS = ("颠覆认知", "闭眼冲", "王炸", "保姆级", "降维打击", "神器", "业务闭环", "控制底座", "赋能", "抓手")
SIGNPOST_BANS = ("总而言之", "综上所述", "值得注意的是", "接下来我们来看", "再来说说")

DIGIT_CN = {"0": "零", "1": "一", "2": "二", "3": "三", "4": "四", "5": "五", "6": "六", "7": "七", "8": "八", "9": "九"}


def parse_topic_md(path: Path) -> tuple[str, str]:
    """从 topics.py pick 导出的 topic.md 中提取 (topic_id, title)。"""
    if not path.is_file():
        raise ValueError(f"选题文件不存在：{path}")
    text = path.read_text(encoding="utf-8-sig")
    m_id = re.search(r"^- 选题 ID：([A-Za-z0-9_-]+)\s*$", text, re.MULTILINE)
    m_title = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    if not m_id or not m_title:
        raise ValueError(f"选题文件缺少标题或「- 选题 ID：」字段：{path}")
    return m_id.group(1).strip(), m_title.group(1).strip()


def _digits_to_cn(raw: str) -> str:
    return "".join(DIGIT_CN.get(ch, ch) for ch in raw)


def _decimal_to_cn(raw: str) -> str:
    if "." not in raw:
        return _digits_to_cn(raw)
    whole, frac = raw.split(".", 1)
    frac = frac.rstrip("0") or "0"
    return f"{_digits_to_cn(whole)}点{_digits_to_cn(frac)}"


def normalize_for_tts(text: str) -> str:
    """把斜杠、密度单位与国标/轻工标准号转写成 TTS 不会误读的中文读法。"""
    out = text
    out = re.sub(
        r"(\d+(?:\.\d+)?)\s*g\s*/\s*100\s*mL",
        lambda m: f"{_decimal_to_cn(m.group(1))}克每百毫升",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"(\d+(?:\.\d+)?)\s*g\s*/\s*100\s*g",
        lambda m: f"{_decimal_to_cn(m.group(1))}克每百克",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"(\d+(?:\.\d+)?)\s*mg\s*/\s*100\s*mL",
        lambda m: f"{_decimal_to_cn(m.group(1))}毫克每百毫升",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\b(GB|QB)\s*/\s*T\s*(\d+(?:\.\d+)?)(?:\s*[-—–]\s*(\d{4}))?",
        lambda m: (
            f"{'推荐性国标' if m.group(1).upper() == 'GB' else '轻工行业标准'}"
            f"{_digits_to_cn(m.group(2).replace('.', '点'))}"
            + (f"之{_digits_to_cn(m.group(3))}版" if m.group(3) else "")
        ),
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\bGB\s+(\d+(?:\.\d+)?)(?:\s*[-—–]\s*(\d{4}))?",
        lambda m: (
            f"国标{_digits_to_cn(m.group(1).replace('.', '点'))}"
            + (f"之{_digits_to_cn(m.group(2))}版" if m.group(2) else "")
        ),
        out,
        flags=re.IGNORECASE,
    )
    out = out.replace("≥", "大于等于").replace("≤", "小于等于")
    return out


def check_script(title: str, spoken_text: str) -> list[str]:
    """执行入口宽度、平台红线、去 AI 词表与句式检查；返回命中问题列表。"""
    reasons: list[str] = []
    clean_title = title.strip()
    if not clean_title:
        reasons.append("入口标题为空")
    elif len(clean_title) > 30:
        reasons.append(f"入口标题超过 30 字上限（当前 {len(clean_title)} 字）")
    if re.match(r"^(?:GB|QB)", clean_title, re.IGNORECASE):
        reasons.append("入口标题前四字不得直接堆标准编号术语（拉低 EW 入口宽度）")

    for word in MEDICAL_REDLINES:
        if word in spoken_text or word in clean_title:
            reasons.append(f"命中无证涉医红线词：{word}")
    for word in EXTREME_REDLINES:
        if word in spoken_text or word in clean_title:
            reasons.append(f"命中绝对化极限词：{word}")
    for word in DIVERSION_REDLINES:
        if word in spoken_text or word in clean_title:
            reasons.append(f"命中站外导流红线词：{word}")
    for word in AI_MARKETING_BANS:
        if word in spoken_text or word in clean_title:
            reasons.append(f"命中禁用营销词或生造黑话：{word}")
    for word in SIGNPOST_BANS:
        if word in spoken_text:
            reasons.append(f"句式检查命中报幕套话：{word}")

    antithesis_hits = len(re.findall(r"不是[^。！？；;\n]{1,24}?而是", spoken_text))
    if antithesis_hits >= 2:
        reasons.append(f"句式检查命中连续对仗句式（不是…而是… 共 {antithesis_hits} 处）")

    q_marks = spoken_text.count("？") + spoken_text.count("?")
    if q_marks > 2:
        reasons.append(f"句式检查命中过多自问自答（问号 {q_marks} 处，上限 2 处）")

    return reasons


def build_sample_script(title: str, mode: str) -> str:
    if mode == "redline":
        return (
            f"大家好，今天深度解析一下{title}。总而言之，选对这一款全网最安全，还能祛湿护肝养胃。"
            "不是价格贵才好，而是懂行才省钱；不是看包装，而是看底层门道。"
            "完整清单我都放粉丝群了，私信报价或者加微信领取。"
        )
    return (
        f"去超市挑东西，碰到「{title}」这类常见困惑，别光看正面大字，直接把包装翻到背面核对两处就行。\n\n"
        "第一处先扫配料表或原料说明，排在最前面的往往决定真实用料；"
        "第二处对照公开标准里的核心指标，比如酱油新规 GB/T 18186-2025 特级看氨基酸态氮 ≥ 0.80 g/100mL。\n\n"
        "今天只核对公开标准和背面标签，不谈任何养生功效。下次买东西花五秒翻背面核一眼，对比简表我留在置顶评论里。"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", type=Path, required=True, help="由 topics.py pick 导出的选题 Markdown 路径")
    parser.add_argument("--mode", choices=("pass", "redline"), default="pass", help="pass=正常校验与转写；redline=红线拦截自检")
    parser.add_argument("--script", type=Path, default=None, help="可选：待核验的口播文本文件路径（不传则用内置对照稿）")
    parser.add_argument("--receipt", type=Path, required=True, help="输出回执 JSON 路径")
    parser.add_argument("--tts-out", type=Path, default=None, help="放行时输出 TTS 中文读法文本的路径")
    args = parser.parse_args(argv)

    try:
        topic_id, title = parse_topic_md(args.topic)
        if args.script is not None:
            if not args.script.is_file():
                raise ValueError(f"口播稿文件不存在：{args.script}")
            spoken = args.script.read_text(encoding="utf-8-sig").strip()
            if not spoken:
                raise ValueError("口播稿内容不能为空")
        else:
            spoken = build_sample_script(title, args.mode)
    except (OSError, ValueError) as error:
        print(f"[停] {error}", file=sys.stderr)
        return 1

    reasons = check_script(title, spoken)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)

    if reasons:
        receipt = {
            "mode": args.mode,
            "expected": topic_id,
            "topic_id": topic_id,
            "title": title,
            "status": "blocked",
            "lint_hits": len(reasons),
            "blocked_reasons": reasons,
            "tts_normalized": False,
        }
        args.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[拦停] {topic_id} 命中 {len(reasons)} 条合规或句式规则：" + "；".join(reasons[:3]), file=sys.stderr)
        return 2

    tts_text = normalize_for_tts(spoken)
    tts_written = False
    if args.tts_out is not None:
        args.tts_out.parent.mkdir(parents=True, exist_ok=True)
        args.tts_out.write_text(tts_text + "\n", encoding="utf-8")
        tts_written = True

    receipt = {
        "mode": args.mode,
        "expected": topic_id,
        "topic_id": topic_id,
        "title": title,
        "status": "verified",
        "lint_hits": 0,
        "blocked_reasons": [],
        "tts_normalized": True,
        "tts_written": tts_written,
    }
    args.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] {topic_id} 口播合规与文风检查通过（0 命中）→ {args.receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
